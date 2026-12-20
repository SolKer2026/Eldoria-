"""Outils de test : faux aeroports, faux avion, simulateur de vol simplifie."""
import random

from aerocarriere import geo
from aerocarriere.aircraft import AircraftInfo
from aerocarriere.airports import Airport, AirportDB
from aerocarriere.config import make_config
from aerocarriere.game import Game
from aerocarriere.tracker import Telemetry


def sample_airports():
    return AirportDB([
        Airport("LFPN", "Toussus-le-Noble", 48.7519, 2.1062, 538, "land", 1100, True),
        Airport("LFOP", "Rouen Vallée de Seine", 49.3842, 1.1748, 512, "land", 1700, True),
        Airport("LFAQ", "Albert Bray", 49.9715, 2.6976, 364, "land", 2200, True),
        Airport("LFOB", "Beauvais Tillé", 49.4544, 2.1128, 359, "land", 2430, True),
        Airport("LFFE", "Enghien Moisselles", 49.0464, 2.3531, 335, "land", 600, False),
        Airport("LFPG", "Paris Charles de Gaulle", 49.0097, 2.5479, 392, "land", 4215, True),
        Airport("LFRK", "Caen Carpiquet", 49.1733, -0.4500, 256, "land", 1900, True),
        Airport("LFQQ", "Lille Lesquin", 50.5633, 3.0869, 157, "land", 2825, True),
        Airport("XHEL", "[H] Hôpital", 48.80, 2.20, 300, "heli", 0, False),
        Airport("XSEA", "[S] Lac", 48.90, 2.00, 300, "sea", 1000, False),
        Airport("XCLO", "[X] Fermé", 49.20, 2.00, 300, "land", 1000, True),
    ])


def c172():
    return AircraftInfo(icao="C172", name="Cessna 172 SP", n_engines=1,
                        engine_type=0, empty_kg=767, mtow_kg=1157,
                        max_fuel_kg=144, path="Aircraft/Laminar Research/Cessna 172SP/Cessna_172SP.acf")


class FakeHost(object):
    def __init__(self):
        self.payload = 0.0
        self.notes = []

    def notify(self, text, speak):
        self.notes.append(text)

    def get_payload(self):
        return self.payload

    def set_payload(self, kg):
        self.payload = kg


class Sim(object):
    """Avion tres simplifie qui produit des Telemetry."""

    def __init__(self, game, lat, lon, fuel=100.0):
        self.game = game
        self.t = Telemetry(lat=lat, lon=lon, on_ground=True, fuel_kg=fuel,
                           engines_running=True, sim_time=0.0)

    def step(self, dt=1.0, **kw):
        self.t = self.t.copy(sim_time=self.t.sim_time + dt, **kw)
        self.game.update(self.t, dt)
        return self.t

    def wait(self, seconds, dt=1.0, **kw):
        for _ in range(int(seconds / dt)):
            self.step(dt, **kw)

    def fly_to(self, lat, lon, speed_kt=110.0, dt=1.0, burn_kg_h=30.0):
        """Decollage, croisiere en ligne droite, atterrissage (sans le toucher)."""
        self.wait(5, dt, on_ground=False, agl_m=50.0, gs_ms=30.0, vs_fpm=700.0)
        lat0, lon0 = self.t.lat, self.t.lon
        dist = geo.distance_nm(lat0, lon0, lat, lon)
        steps = max(1, int(dist / (speed_kt / 3600.0 * dt)))
        for i in range(1, steps + 1):
            f = i / float(steps)
            self.step(dt, lat=lat0 + (lat - lat0) * f, lon=lon0 + (lon - lon0) * f,
                      on_ground=False, agl_m=900.0, gs_ms=speed_kt * 0.5144,
                      vs_fpm=0.0, g=1.0, fuel_kg=max(0.0, self.t.fuel_kg - burn_kg_h * dt / 3600.0))

    def land(self, fpm=-150.0, g=1.25, dt=0.1):
        self.wait(2, dt, on_ground=False, agl_m=3.0, vs_fpm=fpm, gs_ms=30.0)
        self.step(dt, on_ground=True, agl_m=0.0, g=g, vs_fpm=0.0, gs_ms=28.0)
        self.wait(5, dt, on_ground=True, agl_m=0.0, g=1.0, gs_ms=15.0)

    def stop_and_shutdown(self):
        self.wait(2, 0.5, gs_ms=0.0)
        self.wait(5, 0.5, gs_ms=0.0, engines_running=False)


def new_game(seed=1, **overrides):
    cfg = make_config(overrides)
    host = FakeHost()
    g = Game(cfg, host=host, rng=random.Random(seed))
    g.set_airports(sample_airports())
    g.set_aircraft(c172())
    return g, host
