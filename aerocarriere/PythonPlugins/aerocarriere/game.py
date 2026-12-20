"""Le jeu : relie la carriere, les missions et le suivi du vol.

Ce module ne parle pas a X-Plane directement. Il passe par un objet `host`
qui fournit :
    host.notify(texte, parler)   -> message a l'ecran (et a voix haute)
    host.get_payload()           -> charge utile actuelle de l'avion (kg)
    host.set_payload(kg)         -> modifie la charge utile
"""
import random

from . import geo, missions as M
from .aircraft import classify
from .career import Career, fmt_money, fmt_duration
from .config import licence_by_id
from .tracker import FlightTracker

TELEPORT_NM = 5.0
AIRPORT_CHECK_S = 2.0
AUTO_FINISH_S = 3.0
CANCEL_CONFIRM_S = 10.0
AUTOSAVE_S = 60.0

ACTIVE_STATES = (M.BOARDED, M.IN_FLIGHT, M.ARRIVED)


class Game(object):
    def __init__(self, cfg, career=None, host=None, rng=None):
        self.cfg = cfg
        self.career = career or Career(cfg)
        self.host = host
        self.rng = rng or random.Random()
        self.airports = None
        self.airports_status = "Chargement de la base des aéroports…"
        self.aircraft = None
        self.cat = None
        self.tracker = FlightTracker()
        self.mission = None
        self.offers = []
        self.offers_origin = None
        self.current_ap = None
        self.current_ap_dist = None
        self.last_t = None
        self.last_pos = None
        self.last_result = None
        self.last_landing = None
        self.messages = []
        self.clock = 0.0
        self._next_ap_check = 0.0
        self._stopped_t = 0.0
        self._cancel_until = None
        self._dirty = False
        self._next_save = AUTOSAVE_S

    # ------------------------------------------------------------------
    # messages et sauvegarde
    # ------------------------------------------------------------------
    def say(self, text, speak=False):
        self.messages.append(text)
        del self.messages[:-30]
        if self.host is not None:
            self.host.notify(text, speak and self.cfg.get("voix", True))

    def mark_dirty(self):
        self._dirty = True

    def wants_save(self):
        """Vrai s'il faut sauvegarder maintenant (apres un evenement ou toutes
        les minutes). Remet le drapeau a zero."""
        if self._dirty or self.clock >= self._next_save:
            self._dirty = False
            self._next_save = self.clock + AUTOSAVE_S
            return True
        return False

    def to_save(self):
        return {"career": self.career.to_dict(),
                "mission": self.mission.to_dict() if self.mission else None,
                "last_pos": self.last_pos}

    @classmethod
    def from_save(cls, cfg, data, host=None, rng=None):
        data = data or {}
        career = Career.from_dict(cfg, data.get("career") or {})
        g = cls(cfg, career, host, rng)
        if data.get("mission"):
            g.mission = M.Mission.from_dict(data["mission"])
        g.last_pos = data.get("last_pos")
        return g

    # ------------------------------------------------------------------
    # environnement : aeroports et avion
    # ------------------------------------------------------------------
    def set_airports(self, db, status=None):
        self.airports = db
        if db is None:
            self.airports_status = status or "Base des aéroports indisponible."
        else:
            self.airports_status = status or ("%d aéroports" % len(db))
        self.offers_origin = None   # force la regeneration

    def set_aircraft(self, info):
        """Appele au chargement d'un avion (et au demarrage)."""
        self.aircraft = info
        self.cat = classify(info)
        self.offers_origin = None
        m = self.mission
        if m is None:
            return
        if m.aircraft_key and m.aircraft_key != info.key:
            if m.status in ACTIVE_STATES:
                self._abort_mission("Changement d'avion en cours de mission : mission annulée.",
                                    penalty=True)
                return
            if self.cat != m.cat:
                self._abort_mission("Nouvel avion d'une autre catégorie : mission annulée.",
                                    penalty=False)
                return
            m.aircraft_key = info.key
        if m.status in ACTIVE_STATES and self.cfg["appliquer_poids"]:
            prev = m.payload_prev_kg or 0.0
            self._set_payload(prev + m.payload_kg(self.cfg))

    def _set_payload(self, kg):
        if self.host is not None:
            try:
                self.host.set_payload(max(0.0, kg))
            except Exception:   # l'avion refuse : on continue sans
                pass

    def _get_payload(self):
        if self.host is None:
            return 0.0
        try:
            return float(self.host.get_payload())
        except Exception:
            return 0.0

    # ------------------------------------------------------------------
    # boucle principale
    # ------------------------------------------------------------------
    def update(self, t, real_dt):
        self.clock += max(0.0, real_dt)
        if self.last_t is None:
            sim_dt = 0.0
        else:
            sim_dt = t.sim_time - self.last_t.sim_time
            if sim_dt < 0 or sim_dt > 5.0:
                sim_dt = 0.0
        if t.paused:
            sim_dt = 0.0
        self.last_t = t

        self._check_teleport(t)
        self.last_pos = [t.lat, t.lon]

        m = self.mission
        airborne_before = self.tracker.airborne
        events = self.tracker.update(t, sim_dt)
        if m is not None and m.status in ACTIVE_STATES:
            m.timer_s += sim_dt
            if airborne_before or self.tracker.airborne:
                m.air_s += sim_dt
                self.career.add_flight_time(sim_dt, m.cat)
                self.career.distance_nm += t.gs_ms * sim_dt / geo.M_PER_NM
                m.max_g = max(m.max_g, t.g)
                m.min_g = min(m.min_g, t.g)
                m.max_bank = max(m.max_bank, abs(t.bank_deg))

        for name, data in events:
            if name == "decollage":
                self._on_takeoff(t, data)
            elif name == "atterrissage":
                self._on_landing(t, data)
            elif name == "crash":
                self._on_crash(t)

        if self.clock >= self._next_ap_check:
            self._next_ap_check = self.clock + AIRPORT_CHECK_S
            self._check_airport(t)

        self._check_auto_finish(t, real_dt)

    def _check_teleport(self, t):
        if self.last_pos is None:
            return
        jump = geo.distance_nm(self.last_pos[0], self.last_pos[1], t.lat, t.lon)
        if jump < TELEPORT_NM:
            return
        self.tracker = FlightTracker()
        m = self.mission
        if m is not None and m.status in (M.BOARDED, M.IN_FLIGHT):
            self._abort_mission(
                "Déplacement instantané détecté (%.0f nm) : mission annulée." % jump,
                penalty=True)
        self.offers_origin = None

    def _check_airport(self, t):
        if self.airports is None:
            return
        if not t.on_ground:
            self.current_ap = None
            return
        ap, d = self.airports.nearest(t.lat, t.lon, self.cfg["rayon_aeroport_nm"])
        self.current_ap = ap
        self.current_ap_dist = d
        if self.mission is None and ap is not None and t.gs_ms < 3.0:
            if self.offers_origin != ap.ident:
                self.refresh_offers()

    def _check_auto_finish(self, t, real_dt):
        m = self.mission
        if m is None or m.status != M.ARRIVED or not self.cfg["terminer_auto"]:
            self._stopped_t = 0.0
            return
        if t.on_ground and t.gs_ms < 0.5 and not t.engines_running:
            self._stopped_t += real_dt
            if self._stopped_t >= AUTO_FINISH_S:
                self._stopped_t = 0.0
                self.finish()
        else:
            self._stopped_t = 0.0

    # ------------------------------------------------------------------
    # evenements du vol
    # ------------------------------------------------------------------
    def _on_takeoff(self, t, data):
        m = self.mission
        if m is None:
            return
        if m.status == M.BOARDED:
            m.status = M.IN_FLIGHT
            self.say("Décollage ! Bon vol vers %s." % m.dest["ident"], True)
            self.mark_dirty()
        elif m.status == M.ACCEPTED:
            self.say("Attention : vous avez décollé sans embarquer le chargement !", True)
        elif m.status == M.ARRIVED:
            m.status = M.IN_FLIGHT
            self.say("Vous avez redécollé avant de débarquer.")

    def _on_landing(self, t, data):
        label = M.rate_landing(self.cfg, data["fpm"])[0]
        self.last_landing = data
        txt = "Atterrissage : %d ft/min, %.2f G – %s" % (abs(data["fpm"]), data["g"], label)
        if data["bounces"]:
            txt += " (%d rebond%s)" % (data["bounces"], "s" if data["bounces"] > 1 else "")
        m = self.mission
        if m is None or m.status != M.IN_FLIGHT:
            self.say(txt, True)
            return
        self.career.landings += 1
        best = self.career.best_landing_fpm
        if best is None or abs(data["fpm"]) < abs(best):
            self.career.best_landing_fpm = abs(data["fpm"])
        d = M.distance_to(m.dest, t.lat, t.lon)
        if d > self.cfg["rayon_aeroport_nm"]:
            self.say(txt + ". Vous n'êtes pas à destination (%s à %.0f nm)." % (
                m.dest["ident"], d), True)
            self.mark_dirty()
            return
        if m.kind == M.KIND_SCENIC and m.air_s < m.min_air_s:
            self.say(txt + ". Vol trop court : %s sur %s demandés." % (
                fmt_duration(m.air_s), fmt_duration(m.min_air_s)), True)
            self.mark_dirty()
            return
        m.final_landing = data
        m.status = M.ARRIVED
        self.say(txt + ". Bienvenue à %s ! Roulez au parking pour débarquer." %
                 m.dest["ident"], True)
        self.mark_dirty()

    def _on_crash(self, t):
        m = self.mission
        if m is None or m.status not in ACTIVE_STATES:
            self.say("Accident !", True)
            return
        cat = self.cfg["categories"][m.cat]
        rental = cat["location_h"] * m.timer_s / 3600.0
        cost = cat["franchise"] + rental
        self.career.add_money(-cost)
        self.career.add_reputation(-20)
        self.career.missions_failed += 1
        self.career.add_history("ÉCHEC (accident) : " + m.title(), -cost)
        self.last_result = {
            "title": "Accident – " + m.title(),
            "lines": [("Franchise d'assurance", -cat["franchise"]),
                      ("Location de l'avion", -rental)],
            "net": -cost, "notes": ["Mission échouée, réputation -20"],
        }
        self._set_payload(m.payload_prev_kg or 0.0)
        self.mission = None
        self.offers_origin = None
        self.say("Accident ! Mission échouée. Franchise : %s." % fmt_money(cat["franchise"]), True)
        self.mark_dirty()

    # ------------------------------------------------------------------
    # actions du joueur
    # ------------------------------------------------------------------
    def refresh_offers(self):
        self.offers = []
        ap = self.current_ap
        if self.airports is None or ap is None or self.aircraft is None:
            self.offers_origin = None
            return
        self.offers_origin = ap.ident
        if self.cat is None:
            return
        self.offers = M.generate_offers(self.rng, self.cfg, self.career,
                                        self.aircraft, self.cat, ap, self.airports)

    def accept(self, index):
        if self.mission is not None:
            return self._fail("Vous avez déjà une mission en cours.")
        if index < 0 or index >= len(self.offers):
            return self._fail("Offre introuvable.")
        offer = self.offers[index]
        if not self.career.can_fly(offer.cat):
            return self._fail("Il vous manque la licence pour cet avion.")
        offer.status = M.ACCEPTED
        offer.aircraft_key = self.aircraft.key if self.aircraft else None
        self.mission = offer
        self.offers = []
        self.last_result = None
        self.say("Mission acceptée : %s. Cliquez sur Embarquer quand vous êtes prêt." %
                 offer.title())
        self.mark_dirty()
        return True

    def board(self):
        m = self.mission
        t = self.last_t
        if m is None or m.status != M.ACCEPTED:
            return self._fail("Aucune mission en attente d'embarquement.")
        if t is None or not t.on_ground or t.gs_ms > 1.0:
            return self._fail("Arrêtez l'avion au sol pour embarquer.")
        d = M.distance_to(m.origin, t.lat, t.lon)
        if d > self.cfg["rayon_aeroport_nm"]:
            return self._fail("Vous devez être à %s (vous êtes à %.1f nm)." % (
                m.origin["ident"], d))
        payload = m.payload_kg(self.cfg)
        prev = self._get_payload()
        ac = self.aircraft
        if ac is not None and ac.mtow_kg > 0 and ac.empty_kg > 0:
            total = ac.empty_kg + t.fuel_kg + prev + payload
            if total > ac.mtow_kg * 1.01:
                over = total - ac.mtow_kg
                return self._fail("Trop lourd de %d kg : retirez du carburant (min. %d kg conseillés)." % (
                    over, m.fuel_need_kg))
        if t.fuel_kg < m.fuel_need_kg * 0.8:
            self.say("Attention : carburant faible (%d kg à bord, %d kg conseillés)." % (
                t.fuel_kg, m.fuel_need_kg), True)
        m.payload_prev_kg = prev
        m.fuel_start_kg = t.fuel_kg
        m.timer_s = 0.0
        m.air_s = 0.0
        m.max_g = m.min_g = 1.0
        m.max_bank = 0.0
        if self.cfg["appliquer_poids"]:
            self._set_payload(prev + payload)
        m.status = M.BOARDED
        if m.kind == M.KIND_CARGO:
            self.say("Fret chargé (%d kg). Vous pouvez partir." % m.cargo_kg, True)
        else:
            self.say("Embarquement terminé (%d passager%s). Vous pouvez partir." % (
                m.pax, "s" if m.pax > 1 else ""), True)
        self.mark_dirty()
        return True

    def finish(self):
        m = self.mission
        t = self.last_t
        if m is None or m.status != M.ARRIVED:
            return self._fail("Posez-vous d'abord à destination.")
        if t is not None and (not t.on_ground or t.gs_ms > 1.0):
            return self._fail("Arrêtez l'avion pour débarquer.")
        dest_ap = self.airports.find(m.dest["ident"]) if self.airports else None
        res = M.evaluate(self.cfg, m, self.aircraft or _NoAircraft(), dest_ap,
                         t.fuel_kg if t is not None else None)
        self.career.add_money(res["net"])
        self.career.add_reputation(res["reputation"])
        self.career.xp += res["xp"]
        self.career.missions_ok += 1
        self.career.add_history(m.title(), res["net"])
        res["title"] = "Mission terminée – " + m.title()
        self.last_result = res
        self._set_payload(m.payload_prev_kg or 0.0)
        self.mission = None
        self.offers_origin = None
        self.say("Mission terminée ! Bénéfice : %s." % fmt_money(res["net"]), True)
        self.mark_dirty()
        return True

    def cancel(self):
        m = self.mission
        if m is None:
            return self._fail("Aucune mission à annuler.")
        if self._cancel_until is None or self.clock > self._cancel_until:
            self._cancel_until = self.clock + CANCEL_CONFIRM_S
            if m.status in ACTIVE_STATES:
                pen = m.pay * self.cfg["penalite_annulation"]
                self.say("Cliquez encore sur Annuler pour confirmer (pénalité %s + location)." %
                         fmt_money(pen))
            else:
                self.say("Cliquez encore sur Annuler pour confirmer (sans frais).")
            return False
        self._cancel_until = None
        self._abort_mission("Mission annulée.", penalty=m.status in ACTIVE_STATES)
        return True

    def _abort_mission(self, reason, penalty):
        m = self.mission
        if m is None:
            return
        cost = 0.0
        if penalty:
            cat = self.cfg["categories"][m.cat]
            cost = m.pay * self.cfg["penalite_annulation"] + cat["location_h"] * m.timer_s / 3600.0
            self.career.add_reputation(-5)
        else:
            self.career.add_reputation(-1)
        self.career.add_money(-cost)
        self.career.add_history("ANNULÉE : " + m.title(), -cost)
        if m.status in ACTIVE_STATES:
            self._set_payload(m.payload_prev_kg or 0.0)
        self.mission = None
        self.offers_origin = None
        msg = reason
        if cost:
            msg += " Frais : %s." % fmt_money(cost)
        self.say(msg, True)
        self.mark_dirty()

    def buy_licence(self, lic_id):
        ok, msg = self.career.buy_licence(lic_id)
        self.say(msg, ok)
        if ok:
            self.offers_origin = None
            self.mark_dirty()
        return ok

    def _fail(self, text):
        self.say(text)
        return False

    # ------------------------------------------------------------------
    # affichage
    # ------------------------------------------------------------------
    def view(self):
        return {
            "title": "AéroCarrière – %s" % self.career.pilot_name,
            "status": self.messages[-1] if self.messages else "Bienvenue dans AéroCarrière !",
            "missions": self._view_missions(),
            "flight": self._view_flight(),
            "career": self._view_career(),
            "journal": self._view_journal(),
        }

    def _aircraft_line(self):
        if self.aircraft is None:
            return "Avion : inconnu"
        if self.cat is None:
            return "Avion : %s – non pris en charge (planeur ?)" % self.aircraft.label
        cat = self.cfg["categories"][self.cat]
        txt = "Avion : %s – %s" % (self.aircraft.label, cat["nom"])
        if not self.career.can_fly(self.cat):
            lic = licence_by_id(self.cfg, cat["licence"])
            txt += " – LICENCE REQUISE : %s" % (lic["nom"] if lic else cat["licence"])
        return txt

    def _view_missions(self):
        c = self.career
        if self.current_ap is not None:
            ap_line = "Aéroport : %s – %s" % (self.current_ap.ident, self.current_ap.name)
        else:
            ap_line = "Aéroport : aucun à proximité (posez-vous sur un aéroport)"
        header = [
            ap_line,
            self._aircraft_line(),
            "Argent : %s    Réputation : %d/100    Heures : %.1f h    Grade : %s" % (
                fmt_money(c.money), c.reputation, c.hours, c.rank()),
        ]
        offers = []
        info = ""
        if self.mission is not None:
            info = "Mission en cours : %s (voir l'onglet Vol)." % self.mission.title()
        elif self.airports is None:
            info = self.airports_status
        elif self.aircraft is None or self.cat is None:
            info = "Chargez un avion pris en charge pour recevoir des missions."
        elif self.current_ap is None:
            info = "Les missions s'affichent quand vous êtes au sol sur un aéroport."
        elif not self.offers:
            info = "Aucune mission disponible ici pour cet avion. Essayez un autre aéroport."
        else:
            can = self.career.can_fly(self.cat)
            if not can:
                info = "Vous n'avez pas la licence pour cet avion : missions verrouillées."
            for o in self.offers:
                offers.append({"lines": self._offer_lines(o), "can_accept": can})
        return {"header": header, "offers": offers, "info": info}

    def _offer_lines(self, o):
        if o.kind == M.KIND_SCENIC:
            l1 = "Baptême de l'air  ·  %s  ·  vol de %s minimum  ·  Client : %s" % (
                o.load_text(), fmt_duration(o.min_air_s), o.client)
        else:
            brg = geo.bearing_deg(o.origin["lat"], o.origin["lon"], o.dest["lat"], o.dest["lon"])
            l1 = "%s → %s %s  ·  %.0f nm %s  ·  %s  ·  %s" % (
                M.KIND_LABELS[o.kind], o.dest["ident"], o.dest["name"][:28],
                o.distance_nm, geo.cardinal(brg), o.load_text(), o.client)
        l2 = "Paie %s  ·  Coût estimé %s  ·  Délai %s  ·  Carburant conseillé %d kg" % (
            fmt_money(o.pay), fmt_money(o.est_cost), fmt_duration(o.allowed_s), o.fuel_need_kg)
        return [l1, l2]

    def _view_flight(self):
        m = self.mission
        t = self.last_t
        lines = []
        buttons = {"board": False, "finish": False, "cancel": False}
        if m is None:
            lines.append("Aucune mission en cours. Choisissez-en une dans l'onglet Missions.")
            if self.last_landing:
                ll = self.last_landing
                lines.append("Dernier atterrissage : %d ft/min, %.2f G – %s" % (
                    abs(ll["fpm"]), ll["g"], M.rate_landing(self.cfg, ll["fpm"])[0]))
            r = self.last_result
            if r:
                lines.append("")
                lines.append(r["title"])
                for note in r.get("notes", []):
                    lines.append("   " + note)
                for label, amount in r["lines"]:
                    lines.append("   %-40s %s" % (label, fmt_money(amount)))
                lines.append("   RÉSULTAT NET : %s" % fmt_money(r["net"]))
            return {"lines": lines, "buttons": buttons}

        lines.append(m.title() + "   (client : %s)" % m.client)
        lines.append("Chargement : %s  ·  Paie prévue : %s" % (m.load_text(), fmt_money(m.pay)))
        lines.append("État : %s" % M.STATUS_LABELS.get(m.status, m.status))
        if t is not None:
            target = m.origin if m.status == M.ACCEPTED else m.dest
            d = M.distance_to(target, t.lat, t.lon)
            brg = geo.bearing_deg(t.lat, t.lon, target["lat"], target["lon"])
            lines.append("%s : %s – %s  ·  %.1f nm au %03d°" % (
                "Départ" if m.status == M.ACCEPTED else "Destination",
                target["ident"], target["name"][:34], d, brg))
        if m.status in ACTIVE_STATES:
            remaining = m.allowed_s - m.timer_s
            if remaining >= 0:
                tl = "reste %s" % fmt_duration(remaining)
            else:
                tl = "RETARD %s" % fmt_duration(-remaining)
            lines.append("Temps : %s sur %s (%s)  ·  En vol : %s" % (
                fmt_duration(m.timer_s), fmt_duration(m.allowed_s), tl, fmt_duration(m.air_s)))
            if m.kind == M.KIND_SCENIC:
                lines.append("Baptême : %s de vol sur %s demandés" % (
                    fmt_duration(m.air_s), fmt_duration(m.min_air_s)))
            if t is not None and m.fuel_start_kg is not None:
                lines.append("Carburant : %d kg (départ %d kg)  ·  G max %.2f  ·  Inclinaison max %d°" % (
                    t.fuel_kg, m.fuel_start_kg, m.max_g, m.max_bank))
        else:
            lines.append("Délai une fois embarqué : %s  ·  Carburant conseillé : %d kg" % (
                fmt_duration(m.allowed_s), m.fuel_need_kg))
        if self.last_landing and m.status in (M.IN_FLIGHT, M.ARRIVED):
            ll = self.last_landing
            lines.append("Dernier atterrissage : %d ft/min, %.2f G – %s" % (
                abs(ll["fpm"]), ll["g"], M.rate_landing(self.cfg, ll["fpm"])[0]))
        if m.status == M.ACCEPTED:
            lines.append("→ Arrêtez-vous à %s puis cliquez sur Embarquer." % m.origin["ident"])
        elif m.status == M.BOARDED:
            lines.append("→ Décollez quand vous êtes prêt.")
        elif m.status == M.ARRIVED:
            lines.append("→ Arrêtez-vous et coupez les moteurs (ou cliquez sur Terminer).")
        buttons["board"] = m.status == M.ACCEPTED
        buttons["finish"] = m.status == M.ARRIVED
        buttons["cancel"] = True
        return {"lines": lines, "buttons": buttons}

    def _view_career(self):
        c = self.career
        nxt, nxt_h = c.next_rank()
        lines = [
            "Pilote : %s  ·  Grade : %s" % (c.pilot_name, c.rank()),
            "Argent : %s  ·  Réputation : %d/100 (paie x%.2f)" % (
                fmt_money(c.money), c.reputation, c.pay_multiplier()),
            "Heures de vol : %.1f h  ·  Expérience : %d XP" % (c.hours, c.xp),
            "Missions réussies : %d  ·  Échecs : %d  ·  Atterrissages : %d" % (
                c.missions_ok, c.missions_failed, c.landings),
            "Meilleur atterrissage : %s  ·  Distance parcourue : %d nm" % (
                ("%d ft/min" % c.best_landing_fpm) if c.best_landing_fpm is not None else "–",
                c.distance_nm),
        ]
        if nxt:
            lines.append("Prochain grade : %s à %d h" % (nxt, nxt_h))
        lics = []
        for lic in self.cfg["licences"]:
            owned, ok, reasons = c.licence_status(lic["id"])
            cats = ", ".join(self.cfg["categories"][k]["nom"] for k in lic["categories"]
                             if k in self.cfg["categories"])
            if owned:
                line = "[OK] %s – %s" % (lic["nom"], cats)
            else:
                line = "[  ] %s – %s – %s" % (lic["nom"], fmt_money(lic["prix"]),
                                             "disponible !" if ok else "; ".join(reasons))
            lics.append({"id": lic["id"], "line": line, "can_buy": ok})
        return {"lines": lines, "licences": lics}

    def _view_journal(self):
        lines = []
        for h in self.career.history[:16]:
            lines.append("%-62s %s" % (h["titre"][:62], fmt_money(h["net"])))
        if not lines:
            lines.append("Votre journal de bord est vide pour l'instant.")
        return {"lines": lines}


class _NoAircraft(object):
    mtow_kg = 0.0
