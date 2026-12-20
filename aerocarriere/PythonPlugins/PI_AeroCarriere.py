"""AeroCarriere - mode carriere pour X-Plane 11 (plugin XPPython3).

Installation : copier ce fichier et le dossier `aerocarriere` dans
    X-Plane 11/Resources/plugins/PythonPlugins/
Menu : Plugins > AeroCarriere > Ouvrir / fermer la fenetre
Commande assignable a une touche : aerocarriere/fenetre
"""
import os
import shutil
import threading
import traceback

from XPPython3 import xp

from aerocarriere import VERSION
from aerocarriere import airports as airports_mod
from aerocarriere.career import Career
from aerocarriere.config import make_config, CLES_REGLAGES_UTILISATEUR, DEFAULTS
from aerocarriere.game import Game
from aerocarriere.storage import load_json, save_json
from aerocarriere.ui import CareerWindow, ascii_text
from aerocarriere.xp_bridge import XPlaneBridge

UI_REFRESH_S = 0.5
AIRCRAFT_RELOAD_DELAY_S = 2.0
MAX_ERRORS_LOGGED = 20


class _Host(object):
    """Ce que le jeu peut demander a X-Plane."""

    def __init__(self, plugin):
        self.plugin = plugin

    def notify(self, text, speak):
        self.plugin.log(text)
        if speak:
            self.plugin.bridge.speak(self.plugin.screen_text(text))

    def get_payload(self):
        return self.plugin.bridge.get_payload()

    def set_payload(self, kg):
        self.plugin.bridge.set_payload(kg)


class PythonInterface(object):
    def __init__(self):
        self.Name = "AeroCarriere"
        self.Sig = "aerocarriere.career.mode"
        self.Desc = "Mode carriere : missions, argent, licences (v%s)" % VERSION
        self.game = None
        self.window = None
        self.bridge = None
        self.cfg = None
        self.menu_id = None
        self.menu_idx = None
        self.cmd = None
        self._errors = 0
        self._ui_timer = 0.0
        self._aircraft_timer = None
        self._airports_result = None
        self._airport_logs = []
        self._loop_registered = False

    # ------------------------------------------------------------------
    # fichiers
    # ------------------------------------------------------------------
    def _paths(self):
        root = xp.getSystemPath()
        self.xp_root = root
        self.data_dir = os.path.join(root, "Output", "AeroCarriere")
        if not os.path.isdir(self.data_dir):
            os.makedirs(self.data_dir)
        self.save_path = os.path.join(self.data_dir, "carriere.json")
        self.settings_path = os.path.join(self.data_dir, "reglages.json")
        self.cache_path = os.path.join(self.data_dir, "aeroports_cache.json")
        self.log_path = os.path.join(self.data_dir, "journal.txt")

    def log(self, text):
        line = "[AeroCarriere] " + text
        print(line)
        try:
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass

    def screen_text(self, text):
        if self.cfg is not None and self.cfg.get("accents"):
            return text
        return ascii_text(text)

    def _load_settings(self):
        user = None
        try:
            user = load_json(self.settings_path)
        except Exception as e:
            self.log("reglages.json illisible (%s) : réglages par défaut." % e)
        if user is None:
            user = {"_aide": "Modifiez les valeurs puis relancez X-Plane. "
                             "Voir le README pour la liste complète des réglages."}
            for k in CLES_REGLAGES_UTILISATEUR:
                user[k] = DEFAULTS[k]
            try:
                save_json(self.settings_path, user, indent=2)
            except Exception:
                pass
        return make_config(user)

    def _load_game(self):
        host = _Host(self)
        data = None
        if os.path.isfile(self.save_path):
            try:
                data = load_json(self.save_path)
                shutil.copyfile(self.save_path, self.save_path + ".bak")
            except Exception as e:
                self.log("Sauvegarde illisible (%s). Une copie est gardée." % e)
                try:
                    shutil.copyfile(self.save_path, self.save_path + ".illisible")
                except Exception:
                    pass
                data = None
        if data:
            game = Game.from_save(self.cfg, data, host)
        else:
            game = Game(self.cfg, Career(self.cfg), host)
        game.career.pilot_name = self.cfg["nom_pilote"]
        return game

    def _save(self):
        if self.game is None:
            return
        try:
            save_json(self.save_path, self.game.to_save(), indent=1)
        except Exception as e:
            self.log("Erreur de sauvegarde : %s" % e)

    # ------------------------------------------------------------------
    # aeroports (lus dans un thread : aucun appel X-Plane dedans)
    # ------------------------------------------------------------------
    def _start_airports(self):
        root, cache = self.xp_root, self.cache_path
        logs = self._airport_logs

        def work():
            try:
                db = airports_mod.load_or_build(root, cache, logs.append)
                self._airports_result = ("ok", db)
            except Exception:
                logs.append(traceback.format_exc())
                self._airports_result = ("erreur", None)

        th = threading.Thread(target=work, name="AeroCarriere-aeroports")
        th.daemon = True
        th.start()

    def _poll_airports(self):
        while self._airport_logs:
            self.log(self._airport_logs.pop(0))
        if self._airports_result is None:
            return
        status, db = self._airports_result
        self._airports_result = None
        if db is None:
            self.game.set_airports(None, "Base des aéroports introuvable : voir journal.txt")
        else:
            self.game.set_airports(db)
            self.log("%d aéroports prêts." % len(db))

    # ------------------------------------------------------------------
    # cycle de vie XPPython3
    # ------------------------------------------------------------------
    def XPluginStart(self):
        self._paths()
        self.cfg = self._load_settings()
        self.bridge = XPlaneBridge(xp)
        self.game = self._load_game()
        self.window = CareerWindow(xp, self.on_action, accents=self.cfg.get("accents", False))
        self.window.create(self.game.view()["title"])

        plugins_menu = xp.findPluginsMenu()
        self.menu_idx = xp.appendMenuItem(plugins_menu, "AeroCarriere", 0)
        self.menu_id = xp.createMenu("AeroCarriere", plugins_menu, self.menu_idx,
                                     self.menu_handler, None)
        xp.appendMenuItem(self.menu_id, "Ouvrir / fermer la fenetre", "fenetre")

        self.cmd = xp.createCommand("aerocarriere/fenetre",
                                    "AeroCarriere : ouvrir/fermer la fenetre")
        xp.registerCommandHandler(self.cmd, self.command_handler, 1, None)
        self.log("Démarrage v%s – données dans %s" % (VERSION, self.data_dir))
        return self.Name, self.Sig, self.Desc

    def XPluginEnable(self):
        self._start_airports()
        self._aircraft_timer = AIRCRAFT_RELOAD_DELAY_S
        xp.registerFlightLoopCallback(self.flight_loop, -1.0, None)
        self._loop_registered = True
        return 1

    def XPluginDisable(self):
        if self._loop_registered:
            xp.unregisterFlightLoopCallback(self.flight_loop, None)
            self._loop_registered = False
        self._save()

    def XPluginStop(self):
        self._save()
        if self.cmd is not None:
            xp.unregisterCommandHandler(self.cmd, self.command_handler, 1, None)
        if self.menu_id is not None:
            xp.destroyMenu(self.menu_id)
        if self.menu_idx is not None:
            try:
                xp.removeMenuItem(xp.findPluginsMenu(), self.menu_idx)
            except Exception:
                pass
        if self.window is not None:
            self.window.destroy()

    def XPluginReceiveMessage(self, inFromWho, inMessage, inParam):
        plane_loaded = getattr(xp, "MSG_PLANE_LOADED", 102)
        airport_loaded = getattr(xp, "MSG_AIRPORT_LOADED", 103)
        if inMessage == plane_loaded and not inParam:
            self._aircraft_timer = AIRCRAFT_RELOAD_DELAY_S
        elif inMessage == airport_loaded and self.game is not None:
            self.game.offers_origin = None

    # ------------------------------------------------------------------
    # menu, commande, fenetre
    # ------------------------------------------------------------------
    def menu_handler(self, menuRef, itemRef):
        if itemRef == "fenetre":
            self.toggle_window()

    def command_handler(self, commandRef, phase, refCon):
        if phase == getattr(xp, "CommandBegin", 0):
            self.toggle_window()
        return 1

    def toggle_window(self):
        self.window.toggle()
        if self.window.is_visible():
            self.window.refresh(self.game.view())

    def on_action(self, name, arg):
        g = self.game
        try:
            if name == "accept":
                g.accept(arg)
                if g.mission is not None:
                    self.window.select_tab("flight")
            elif name == "refresh":
                g.refresh_offers()
                if not g.offers:
                    g.say("Aucune offre : êtes-vous au sol sur un aéroport ?")
            elif name == "board":
                g.board()
            elif name == "finish":
                g.finish()
            elif name == "cancel":
                g.cancel()
            elif name == "licence":
                g.buy_licence(arg)
        except Exception:
            self._report_error()
        self.window.refresh(g.view())
        if g.wants_save():
            self._save()

    # ------------------------------------------------------------------
    # boucle de vol (appelee a chaque image)
    # ------------------------------------------------------------------
    def flight_loop(self, sinceLast, elapsedTime, counter, refCon):
        try:
            self._poll_airports()
            if self._aircraft_timer is not None:
                self._aircraft_timer -= sinceLast
                if self._aircraft_timer <= 0:
                    self._aircraft_timer = None
                    info = self.bridge.read_aircraft()
                    self.log("Avion chargé : %s (%s kg max)" % (info.label, int(info.mtow_kg)))
                    self.game.set_aircraft(info)
            if self.game.aircraft is not None:
                t = self.bridge.read_telemetry()
                self.game.update(t, sinceLast)
            if self.game.wants_save():
                self._save()
            self._ui_timer -= sinceLast
            if self._ui_timer <= 0:
                self._ui_timer = UI_REFRESH_S
                if self.window.is_visible():
                    self.window.refresh(self.game.view())
        except Exception:
            self._report_error()
        return -1.0

    def _report_error(self):
        self._errors += 1
        if self._errors <= MAX_ERRORS_LOGGED:
            self.log("ERREUR :\n" + traceback.format_exc())
            if self._errors == MAX_ERRORS_LOGGED:
                self.log("Trop d'erreurs, les suivantes ne sont plus affichées.")
