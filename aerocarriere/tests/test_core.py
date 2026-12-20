import os
import random

from aerocarriere import geo, missions as M
from aerocarriere.aircraft import AircraftInfo, classify
from aerocarriere.airports import parse_apt_dat, AirportDB, load_or_build
from aerocarriere.career import Career, fmt_money, fmt_duration
from aerocarriere.config import make_config
from aerocarriere.game import Game
from aerocarriere.tracker import FlightTracker, Telemetry

from helpers import new_game, sample_airports, Sim, c172, FakeHost

HERE = os.path.dirname(os.path.abspath(__file__))


def test_geo():
    d = geo.distance_nm(48.7519, 2.1062, 49.0097, 2.5479)
    assert 20 < d < 25
    assert geo.cardinal(0) == "N" and geo.cardinal(95) == "E" and geo.cardinal(225) == "SO"
    assert abs(geo.bearing_deg(0, 0, 1, 0)) < 1e-6


def test_formats():
    assert fmt_money(1234567.8) == "1 234 568 €"
    assert fmt_money(-50) == "-50 €"
    assert fmt_duration(3700) == "1 h 01"
    assert fmt_duration(600) == "10 min"


def test_classify():
    def ac(**kw):
        return AircraftInfo(**kw)
    assert classify(c172()) == "SEP"
    assert classify(ac(n_engines=2, engine_type=1, mtow_kg=2500)) == "MEP"
    assert classify(ac(n_engines=2, engine_type=2, mtow_kg=4600)) == "TPL"
    assert classify(ac(n_engines=2, engine_type=2, mtow_kg=22800)) == "TPH"
    assert classify(ac(n_engines=2, engine_type=5, mtow_kg=8000)) == "BIZ"
    assert classify(ac(n_engines=2, engine_type=5, mtow_kg=79000)) == "LINER"
    assert classify(ac(n_engines=4, engine_type=5, mtow_kg=396000)) == "HEAVY"
    assert classify(ac(n_engines=2, engine_type=2, is_heli=True)) == "HELI"
    assert classify(ac(n_engines=0)) is None


def test_apt_dat_parser(tmp_path):
    p = os.path.join(HERE, "data", "mini_apt.dat")
    out = {}
    n = parse_apt_dat(p, out)
    assert n == 4
    assert "LFXX" not in out            # ferme [X]
    a = out["LFPN"]
    assert a.kind == "land" and a.paved
    assert 1000 < a.rwy_m < 1200
    assert abs(a.lat - 48.75) < 0.01    # datum
    g = out["LF0001"]
    assert not g.paved and 400 < g.rwy_m < 700
    assert out["LFH1"].kind == "heli"
    assert out["LFS1"].kind == "sea"

    # cache : construit puis relu
    root = tmp_path / "xp"
    d = root / "Custom Scenery" / "Global Airports" / "Earth nav data"
    d.mkdir(parents=True)
    (d / "apt.dat").write_bytes(open(p, "rb").read())
    cache = str(tmp_path / "cache.json")
    logs = []
    db = load_or_build(str(root), cache, logs.append)
    assert len(db) == 4 and os.path.isfile(cache)
    db2 = load_or_build(str(root), cache, logs.append)
    assert len(db2) == 4 and "cache" in logs[-1]


def test_airport_db_queries():
    db = sample_airports()
    ap, d = db.nearest(48.752, 2.107, 3)
    assert ap.ident == "LFPN" and d < 0.2
    near = db.within(48.7519, 2.1062, 10, 200)
    idents = set(a.ident for a, _ in near)
    assert "LFPG" in idents and "LFPN" not in idents
    # requete a tres grande distance (balayage du monde entier)
    assert len(db.within(0, 0, 0, 7000)) >= 10


def test_offers_respect_runways_and_licence():
    g, host = new_game()
    sim = Sim(g, 48.7519, 2.1062)
    sim.wait(3)
    assert g.current_ap.ident == "LFPN"
    assert g.offers, "des offres doivent etre generees"
    for o in g.offers:
        assert o.cat == "SEP"
        if o.kind != M.KIND_SCENIC:
            assert o.dest["ident"] not in ("XHEL", "XSEA", "XCLO", "LFPN")
            assert 15 <= o.distance_nm <= 180
        assert o.pay > 0
        assert o.pax <= 3
        assert o.payload_kg(g.cfg) <= 1157 - 767 - 85


def test_full_passenger_mission():
    g, host = new_game(seed=3)
    sim = Sim(g, 48.7519, 2.1062, fuel=100)
    sim.wait(3)
    idx = [i for i, o in enumerate(g.offers) if o.kind == M.KIND_PAX][0]
    offer = g.offers[idx]
    money0 = g.career.money
    assert g.accept(idx)
    assert g.mission.status == M.ACCEPTED
    assert g.board()
    assert g.mission.status == M.BOARDED
    assert host.payload == offer.payload_kg(g.cfg)
    dest = g.airports.find(offer.dest["ident"])
    sim.fly_to(dest.lat, dest.lon)
    assert g.mission.status == M.IN_FLIGHT
    sim.land(fpm=-140)
    assert g.mission.status == M.ARRIVED
    sim.stop_and_shutdown()
    assert g.mission is None, "mission terminee automatiquement"
    assert host.payload == 0.0
    r = g.last_result
    assert any("Excellent" in n for n in r["notes"])
    assert g.career.money == money0 + r["net"]
    assert g.career.missions_ok == 1
    assert g.career.hours > 0.1
    assert g.career.landings == 1
    # les offres sont regenerees a la nouvelle position
    sim.wait(3)
    assert g.offers and g.offers[0].origin["ident"] == dest.ident


def test_landing_elsewhere_then_destination():
    g, host = new_game(seed=5)
    sim = Sim(g, 48.7519, 2.1062)
    sim.wait(3)
    idx = [i for i, o in enumerate(g.offers) if o.kind != M.KIND_SCENIC][0]
    g.accept(idx)
    g.board()
    dest = g.airports.find(g.mission.dest["ident"])
    other = g.airports.find("LFPG" if dest.ident != "LFPG" else "LFOB")
    sim.fly_to(other.lat, other.lon)
    sim.land(fpm=-500)
    assert g.mission.status == M.IN_FLIGHT
    sim.fly_to(dest.lat, dest.lon)
    sim.land(fpm=-200)
    assert g.mission.status == M.ARRIVED
    assert g.mission.final_landing["fpm"] == -200


def test_hard_landing_and_late_penalties():
    cfg = make_config()
    m = M.Mission(kind=M.KIND_CARGO, origin={"ident": "A", "name": "", "lat": 0, "lon": 0},
                  dest={"ident": "B", "name": "", "lat": 0, "lon": 1}, distance_nm=60,
                  cat="SEP", cargo_kg=200, fragile=True, pay=1000.0, allowed_s=3600)
    m.timer_s = 3600 + 25 * 60       # 25 min de retard -> 3 tranches
    m.fuel_start_kg = 100
    m.final_landing = {"fpm": -700, "g": 2.5, "bounces": 1}
    r = M.evaluate(cfg, m, c172(), None, 70)
    labels = dict(r["lines"])
    pct = -0.30 - 0.03 - 0.15 - 0.40
    assert abs(labels["Bonus / pénalités (%+d %%)" % round(pct * 100)] - 1000 * pct) < 0.01
    assert labels["Inspection / réparation du train"] == -2000 * 0.35
    assert r["reputation"] < 0


def test_crash_fails_mission():
    g, host = new_game(seed=2)
    sim = Sim(g, 48.7519, 2.1062)
    sim.wait(3)
    g.accept(0)
    g.board()
    sim.wait(5, on_ground=False, agl_m=100, gs_ms=40)
    money = g.career.money
    sim.step(1, crashed=True)
    assert g.mission is None
    assert g.career.missions_failed == 1
    assert g.career.money < money - 1999
    assert host.payload == 0.0


def test_teleport_cancels_mission():
    g, host = new_game(seed=2)
    sim = Sim(g, 48.7519, 2.1062)
    sim.wait(3)
    g.accept(0)
    g.board()
    sim.step(1, lat=50.5, lon=3.0)
    assert g.mission is None
    assert any("Déplacement" in n for n in host.notes)


def test_cancel_needs_confirmation():
    g, host = new_game()
    sim = Sim(g, 48.7519, 2.1062)
    sim.wait(3)
    g.accept(0)
    assert g.cancel() is False
    assert g.mission is not None
    assert g.cancel() is True
    assert g.mission is None


def test_scenic_flight_minimum_time():
    g, host = new_game(seed=11)
    sim = Sim(g, 48.7519, 2.1062)
    sim.wait(3)
    scenic = None
    for attempt in range(30):
        scenic = [i for i, o in enumerate(g.offers) if o.kind == M.KIND_SCENIC]
        if scenic:
            break
        g.refresh_offers()
    assert scenic
    g.accept(scenic[0])
    g.board()
    need = g.mission.min_air_s
    sim.wait(60, on_ground=False, agl_m=300, gs_ms=50)
    sim.land()
    assert g.mission.status == M.IN_FLIGHT        # trop court
    sim.wait(need, on_ground=False, agl_m=300, gs_ms=50)
    sim.land()
    assert g.mission.status == M.ARRIVED


def test_licence_gate_and_purchase():
    g, host = new_game()
    baron = AircraftInfo(icao="BE58", name="Baron 58", n_engines=2, engine_type=1,
                         empty_kg=1650, mtow_kg=2495, max_fuel_kg=550)
    g.set_aircraft(baron)
    sim = Sim(g, 48.7519, 2.1062, fuel=300)
    sim.wait(3)
    v = g.view()["missions"]
    assert v["offers"] and not v["offers"][0]["can_accept"]
    assert g.accept(0) is False
    assert g.buy_licence("MEP") is False          # pas assez d'heures
    g.career.flight_s = 20 * 3600
    g.career.money = 10000
    assert g.buy_licence("MEP") is True
    assert g.career.money == 2000
    sim.wait(3)
    assert g.view()["missions"]["offers"][0]["can_accept"]


def test_aircraft_change_during_mission():
    g, host = new_game()
    sim = Sim(g, 48.7519, 2.1062)
    sim.wait(3)
    g.accept(0)
    g.board()
    other = AircraftInfo(icao="SR22", name="Cirrus SR22", n_engines=1, engine_type=1,
                         empty_kg=1000, mtow_kg=1540, max_fuel_kg=250, path="x/sr22.acf")
    g.set_aircraft(other)
    assert g.mission is None


def test_save_and_reload_keeps_mission():
    g, host = new_game(seed=4)
    sim = Sim(g, 48.7519, 2.1062)
    sim.wait(3)
    g.accept(0)
    g.board()
    data = g.to_save()
    import json
    data = json.loads(json.dumps(data))
    host2 = FakeHost()
    g2 = Game.from_save(g.cfg, data, host2, random.Random(1))
    g2.set_airports(sample_airports())
    g2.set_aircraft(c172())
    assert g2.mission.status == M.BOARDED
    assert host2.payload == g.mission.payload_kg(g.cfg)
    assert g2.career.next_mission_id == g.career.next_mission_id


def test_tracker_bounce_and_touch_and_go():
    tr = FlightTracker()
    t = Telemetry(on_ground=True)
    tr.update(t, 0.1)
    ev = []
    for _ in range(30):
        ev += tr.update(t.copy(on_ground=False, agl_m=20, vs_fpm=500), 0.1)
    assert ("decollage", {}) in ev
    ev = []
    ev += tr.update(t.copy(on_ground=False, agl_m=1, vs_fpm=-300), 0.1)
    ev += tr.update(t.copy(on_ground=True, g=1.6), 0.1)
    for _ in range(5):
        ev += tr.update(t.copy(on_ground=False, agl_m=1, vs_fpm=50), 0.1)
    for _ in range(40):
        ev += tr.update(t.copy(on_ground=True, g=1.0), 0.1)
    land = [d for n, d in ev if n == "atterrissage"]
    assert land and land[0]["fpm"] == -300 and land[0]["bounces"] == 1 and land[0]["g"] == 1.6
    # touch and go
    ev = []
    for _ in range(30):
        ev += tr.update(t.copy(on_ground=False, agl_m=20, vs_fpm=500), 0.1)
    ev += tr.update(t.copy(on_ground=False, agl_m=1, vs_fpm=-200), 0.1)
    ev += tr.update(t.copy(on_ground=True), 0.1)
    for _ in range(25):
        ev += tr.update(t.copy(on_ground=False, agl_m=10, vs_fpm=600), 0.1)
    names = [n for n, _ in ev]
    assert "atterrissage" in names and names[-1] == "decollage"


def test_views_render():
    g, host = new_game()
    sim = Sim(g, 48.7519, 2.1062)
    sim.wait(3)
    v = g.view()
    assert "LFPN" in v["missions"]["header"][0]
    assert len(v["career"]["licences"]) == len(g.cfg["licences"])
    g.accept(0)
    v = g.view()
    assert v["flight"]["buttons"]["board"]
    assert "Mission en cours" in v["missions"]["info"]
    g.board()
    assert g.view()["flight"]["buttons"]["cancel"]
