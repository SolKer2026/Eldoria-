"""Fenetre du jeu dans X-Plane (widgets XPLM via XPPython3).

La fenetre a 4 onglets : Missions, Vol en cours, Carriere, Journal.
Elle n'affiche que ce que Game.view() lui donne et renvoie les clics a
`on_action(nom, argument)`.
"""
import unicodedata

W = 780
H = 620
LINE = 18
N_OFFERS = 6
N_FLIGHT_LINES = 22
N_CAREER_LINES = 7
N_LICENCES = 8
N_JOURNAL_LINES = 17

_REPLACE = {"€": "EUR", "–": "-", "—": "-", "→": "->", "·": "|", "’": "'",
            "œ": "oe", "Œ": "OE", "°": " deg", "…": "..."}


def ascii_text(s):
    for a, b in _REPLACE.items():
        s = s.replace(a, b)
    s = unicodedata.normalize("NFKD", s)
    return s.encode("ascii", "ignore").decode("ascii")


class CareerWindow(object):
    TABS = [("missions", "Missions"), ("flight", "Vol en cours"),
            ("career", "Carrière"), ("journal", "Journal")]

    def __init__(self, xp, on_action, accents=False):
        self.xp = xp
        self.on_action = on_action
        self.accents = accents
        self.window = None
        self.tab = "missions"
        self.panels = {}
        self._texts = {}
        self._visible = {}
        self._buttons = {}       # widget -> (action, argument)
        self._tab_buttons = {}

    # --- utilitaires ------------------------------------------------------
    def _c(self, name, default):
        return getattr(self.xp, name, default)

    def txt(self, s):
        return s if self.accents else ascii_text(s)

    def _caption(self, l, t, r, panel=None, text=""):
        w = self.xp.createWidget(l, t, r, t - LINE, 1, self.txt(text), 0, self.window,
                                 self._c("WidgetClass_Caption", 6))
        if panel is not None:
            self.panels.setdefault(panel, []).append(w)
        return w

    def _button(self, l, t, width, text, action, arg=None, panel=None):
        w = self.xp.createWidget(l, t, l + width, t - 22, 1, self.txt(text), 0, self.window,
                                 self._c("WidgetClass_Button", 3))
        self.xp.setWidgetProperty(w, self._c("Property_ButtonType", 1300),
                                  self._c("PushButton", 0))
        self.xp.setWidgetProperty(w, self._c("Property_ButtonBehavior", 1301),
                                  self._c("ButtonBehaviorPushButton", 0))
        self._buttons[w] = (action, arg)
        if panel is not None:
            self.panels.setdefault(panel, []).append(w)
        return w

    def _set_text(self, widget, text):
        text = self.txt(text)
        if self._texts.get(widget) != text:
            self._texts[widget] = text
            self.xp.setWidgetDescriptor(widget, text)

    def _set_shown(self, widget, shown):
        if self._visible.get(widget) != shown:
            self._visible[widget] = shown
            if shown:
                self.xp.showWidget(widget)
            else:
                self.xp.hideWidget(widget)

    # --- creation ---------------------------------------------------------
    def create(self, title):
        xp = self.xp
        try:
            sw, sh = xp.getScreenSize()
        except Exception:
            sw, sh = 1920, 1080
        left = max(20, (sw - W) // 2)
        top = min(sh - 40, (sh + H) // 2)
        right = left + W
        bottom = top - H
        self.window = xp.createWidget(left, top, right, bottom, 0, self.txt(title), 1, 0,
                                      self._c("WidgetClass_MainWindow", 1))
        xp.setWidgetProperty(self.window, self._c("Property_MainWindowHasCloseBoxes", 1200), 1)
        xp.addWidgetCallback(self.window, self._callback)

        # onglets
        x = left + 12
        for key, label in self.TABS:
            b = self._button(x, top - 28, 130, label, "tab", key)
            self._tab_buttons[key] = b
            x += 138
        y0 = top - 62

        # --- Missions
        self.m_header = [self._caption(left + 14, y0 - i * LINE, right - 170, "missions")
                         for i in range(3)]
        self._button(right - 160, y0, 145, "Nouvelles offres", "refresh", None, "missions")
        self.m_info = self._caption(left + 14, y0 - 3 * LINE - 6, right - 14, "missions")
        self.m_offers = []
        oy = y0 - 4 * LINE - 22
        for i in range(N_OFFERS):
            y = oy - i * 64
            l1 = self._caption(left + 14, y, right - 120, "missions")
            l2 = self._caption(left + 30, y - LINE, right - 120, "missions")
            b = self._button(right - 110, y - 6, 95, "Accepter", "accept", i, "missions")
            self.m_offers.append((l1, l2, b))

        # --- Vol en cours
        self.f_lines = [self._caption(left + 14, y0 - i * LINE, right - 14, "flight")
                        for i in range(N_FLIGHT_LINES)]
        by = bottom + 64
        self.f_board = self._button(left + 14, by, 150, "Embarquer", "board", None, "flight")
        self.f_finish = self._button(left + 174, by, 150, "Terminer", "finish", None, "flight")
        self.f_cancel = self._button(right - 214, by, 200, "Annuler la mission", "cancel", None,
                                     "flight")

        # --- Carriere
        self.c_lines = [self._caption(left + 14, y0 - i * LINE, right - 14, "career")
                        for i in range(N_CAREER_LINES)]
        self.c_title = self._caption(left + 14, y0 - N_CAREER_LINES * LINE - 10, right - 14,
                                     "career", "Licences et qualifications :")
        self.c_lics = []
        ly = y0 - (N_CAREER_LINES + 1) * LINE - 18
        for i in range(N_LICENCES):
            y = ly - i * 30
            cap = self._caption(left + 14, y, right - 140, "career")
            b = self._button(right - 130, y + 2, 115, "Passer l'examen", "licence", i, "career")
            self.c_lics.append((cap, b))
        self.c_lic_ids = [None] * N_LICENCES

        # --- Journal
        self.j_lines = [self._caption(left + 14, y0 - i * LINE, right - 14, "journal")
                        for i in range(N_JOURNAL_LINES)]

        # barre d'etat
        self.status = self._caption(left + 14, bottom + 30, right - 14)
        self.select_tab(self.tab)

    # --- affichage --------------------------------------------------------
    def is_visible(self):
        return self.window is not None and bool(self.xp.isWidgetVisible(self.window))

    def show(self):
        if self.window is not None:
            self.xp.showWidget(self.window)
            try:
                self.xp.bringRootWidgetToFront(self.window)
            except Exception:
                pass

    def hide(self):
        if self.window is not None:
            self.xp.hideWidget(self.window)

    def toggle(self):
        if self.is_visible():
            self.hide()
        else:
            self.show()

    def destroy(self):
        if self.window is not None:
            self.xp.destroyWidget(self.window, 1)
            self.window = None

    def select_tab(self, key):
        self.tab = key
        for name, widgets in self.panels.items():
            for w in widgets:
                self._set_shown(w, name == key)

    def refresh(self, view):
        if self.window is None:
            return
        self._set_text(self.window, view["title"])
        self._set_text(self.status, view["status"])
        tab = self.tab
        if tab == "missions":
            self._refresh_missions(view["missions"])
        elif tab == "flight":
            self._refresh_flight(view["flight"])
        elif tab == "career":
            self._refresh_career(view["career"])
        elif tab == "journal":
            self._fill(self.j_lines, view["journal"]["lines"])

    def _fill(self, widgets, lines):
        for i, w in enumerate(widgets):
            self._set_text(w, lines[i] if i < len(lines) else "")

    def _refresh_missions(self, v):
        self._fill(self.m_header, v["header"])
        self._set_text(self.m_info, v["info"])
        for i, (l1, l2, b) in enumerate(self.m_offers):
            if i < len(v["offers"]):
                o = v["offers"][i]
                self._set_text(l1, "%d. %s" % (i + 1, o["lines"][0]))
                self._set_text(l2, o["lines"][1])
                self._set_shown(b, o["can_accept"])
            else:
                self._set_text(l1, "")
                self._set_text(l2, "")
                self._set_shown(b, False)

    def _refresh_flight(self, v):
        self._fill(self.f_lines, v["lines"])
        self._set_shown(self.f_board, v["buttons"]["board"])
        self._set_shown(self.f_finish, v["buttons"]["finish"])
        self._set_shown(self.f_cancel, v["buttons"]["cancel"])

    def _refresh_career(self, v):
        self._fill(self.c_lines, v["lines"])
        lics = v["licences"]
        for i, (cap, b) in enumerate(self.c_lics):
            if i < len(lics):
                self.c_lic_ids[i] = lics[i]["id"]
                self._set_text(cap, lics[i]["line"])
                self._set_shown(b, lics[i]["can_buy"])
            else:
                self.c_lic_ids[i] = None
                self._set_text(cap, "")
                self._set_shown(b, False)

    # --- clics --------------------------------------------------------------
    def _callback(self, message, widget, param1, param2):
        if message == self._c("Message_CloseButtonPushed", 1200):
            self.hide()
            return 1
        if message == self._c("Msg_PushButtonPressed", 1300):
            # comparaison avec == (et non une recherche par cle) : selon la
            # version de XPPython3, l'identifiant recu n'est pas forcement le
            # meme objet que celui renvoye par createWidget.
            action = None
            for w, act in self._buttons.items():
                if w == param1:
                    action = act
                    break
            if action is None:
                return 0
            name, arg = action
            if name == "tab":
                self.select_tab(arg)
                self.on_action("refresh_view", None)
            elif name == "licence":
                lic_id = self.c_lic_ids[arg] if arg < len(self.c_lic_ids) else None
                if lic_id:
                    self.on_action("licence", lic_id)
            else:
                self.on_action(name, arg)
            return 1
        return 0
