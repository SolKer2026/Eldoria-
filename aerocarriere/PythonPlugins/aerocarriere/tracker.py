"""Suivi du vol : decollage, atterrissage (vitesse verticale, G, rebonds),
accident. Recoit une mesure (Telemetry) a chaque image du simulateur."""

GROUND = "sol"
AIR = "air"
ROLLOUT = "roulage_atterrissage"

TAKEOFF_AIR_S = 2.0      # temps en l'air avant de valider un decollage
TAKEOFF_AGL_M = 3.0
BOUNCE_AIR_S = 0.3       # temps en l'air apres un toucher = rebond
SETTLE_S = 3.0           # temps continu au sol pour valider l'atterrissage
TOUCH_G_WINDOW_S = 1.5   # fenetre de mesure du G au toucher


class Telemetry(object):
    """Une mesure de l'etat de l'avion."""
    __slots__ = ("lat", "lon", "elev_m", "agl_m", "gs_ms", "ias_kt", "vs_fpm",
                 "on_ground", "g", "bank_deg", "fuel_kg", "payload_kg",
                 "engines_running", "parking_brake", "crashed", "paused",
                 "sim_time")

    def __init__(self, **kw):
        self.lat = 0.0
        self.lon = 0.0
        self.elev_m = 0.0
        self.agl_m = 0.0
        self.gs_ms = 0.0
        self.ias_kt = 0.0
        self.vs_fpm = 0.0
        self.on_ground = True
        self.g = 1.0
        self.bank_deg = 0.0
        self.fuel_kg = 0.0
        self.payload_kg = 0.0
        self.engines_running = False
        self.parking_brake = 0.0
        self.crashed = False
        self.paused = False
        self.sim_time = 0.0
        for k, v in kw.items():
            setattr(self, k, v)

    def copy(self, **kw):
        t = Telemetry()
        for k in self.__slots__:
            setattr(t, k, getattr(self, k))
        for k, v in kw.items():
            setattr(t, k, v)
        return t


class FlightTracker(object):
    def __init__(self):
        self.state = None
        self._air_t = 0.0
        self._last_air_vs = 0.0
        self._roll_t = 0.0
        self._ground_t = 0.0
        self._roll_air_t = 0.0
        self._bouncing = False
        self._touch = None
        self._crashed = False
        # statistiques du vol en cours (remises a zero au decollage)
        self.air_s = 0.0
        self.max_g = 1.0
        self.min_g = 1.0
        self.max_bank = 0.0

    @property
    def airborne(self):
        return self.state == AIR or (self.state == ROLLOUT and self._roll_air_t > 0)

    def _reset_stats(self):
        self.air_s = 0.0
        self.max_g = 1.0
        self.min_g = 1.0
        self.max_bank = 0.0

    def _landing_event(self):
        t = self._touch
        return ("atterrissage", {"fpm": round(t["fpm"]), "g": round(t["g"], 2),
                                 "bounces": t["bounces"],
                                 "lat": t["lat"], "lon": t["lon"]})

    def update(self, t, dt):
        """Retourne une liste d'evenements (nom, donnees)."""
        events = []
        if t.crashed and not self._crashed:
            self._crashed = True
            events.append(("crash", {}))
        elif not t.crashed and self._crashed:
            self._crashed = False
            self.state = None     # avion recharge apres l'accident
        if self._crashed:
            return events

        if self.state is None:
            self.state = GROUND if t.on_ground else AIR
            return events

        if self.state == GROUND:
            if not t.on_ground and t.agl_m > TAKEOFF_AGL_M:
                self._air_t += dt
            else:
                self._air_t = 0.0
            if self._air_t >= TAKEOFF_AIR_S:
                self.state = AIR
                self._reset_stats()
                self.air_s = self._air_t
                self._last_air_vs = t.vs_fpm
                events.append(("decollage", {}))
            return events

        if self.state == AIR:
            self._in_air(t, dt)
            if t.on_ground:
                self.state = ROLLOUT
                self._roll_t = 0.0
                self._ground_t = 0.0
                self._roll_air_t = 0.0
                self._bouncing = False
                self._touch = {"fpm": min(0.0, self._last_air_vs), "g": t.g,
                               "bounces": 0, "lat": t.lat, "lon": t.lon}
                events.append(("toucher", {"fpm": round(self._touch["fpm"])}))
            else:
                self._last_air_vs = t.vs_fpm
            return events

        # ROLLOUT : juste apres le toucher des roues
        self._roll_t += dt
        if self._roll_t <= TOUCH_G_WINDOW_S:
            self._touch["g"] = max(self._touch["g"], t.g)
        if t.on_ground:
            self._ground_t += dt
            self._roll_air_t = 0.0
            self._bouncing = False
            if self._ground_t >= SETTLE_S:
                self.state = GROUND
                self._air_t = 0.0
                events.append(self._landing_event())
        else:
            self._ground_t = 0.0
            self._roll_air_t += dt
            self._in_air(t, dt)
            if self._roll_air_t > BOUNCE_AIR_S and not self._bouncing:
                self._bouncing = True
                self._touch["bounces"] += 1
            if self._roll_air_t >= TAKEOFF_AIR_S and t.agl_m > 5.0:
                # remise des gaz / touch and go
                self._touch["bounces"] = max(0, self._touch["bounces"] - 1)
                events.append(self._landing_event())
                self.state = AIR
                self._last_air_vs = t.vs_fpm
                events.append(("decollage", {"touch_and_go": True}))
        return events

    def _in_air(self, t, dt):
        self.air_s += dt
        if t.g > self.max_g:
            self.max_g = t.g
        if t.g < self.min_g:
            self.min_g = t.g
        if abs(t.bank_deg) > self.max_bank:
            self.max_bank = abs(t.bank_deg)
