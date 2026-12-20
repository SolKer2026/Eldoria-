"""Test de bout en bout du plugin avec un faux X-Plane."""
import importlib
import json
import os
import sys
import time

import fake_xp

APT = """I
1100 test

1    538 0 0 LFPN Toussus le Noble
100 35.00 1 0 0.25 0 2 1 07  48.75000000  002.09700000 0 0 3 0 0 0 25  48.75400000  002.11100000 0 0 3 0 0 0

1    512 0 0 LFOP Rouen Vallee de Seine
100 45.00 1 0 0.25 0 2 1 04  49.37800000  001.16800000 0 0 3 0 0 0 22  49.39000000  001.18100000 0 0 3 0 0 0

1    359 0 0 LFOB Beauvais Tille
100 45.00 1 0 0.25 0 2 1 12  49.46000000  002.09000000 0 0 3 0 0 0 30  49.45000000  002.13000000 0 0 3 0 0 0

99
"""

C172 = {
    "sim/aircraft/view/acf_ICAO": b"C172\x00\x00",
    "sim/aircraft/view/acf_ui_name": b"Cessna 172 SP\x00",
    "sim/aircraft/engine/acf_num_engines": 1,
    "sim/aircraft/prop/acf_en_type": [0] * 8,
    "sim/aircraft/weight/acf_m_empty": 767.0,
    "sim/aircraft/weight/acf_m_max": 1157.0,
    "sim/aircraft/weight/acf_m_fuel_tot": 144.0,
    "sim/flightmodel/weight/m_fuel_total": 100.0,
    "sim/flightmodel/weight/m_fixed": 0.0,
    "sim/flightmodel/engine/ENGN_running": [1] + [0] * 7,
    "sim/flightmodel/failures/onground_any": 1,
    "sim/flightmodel/forces/g_nrml": 1.0,
}


def start_plugin(tmp_path):
    root = str(tmp_path) + os.sep
    d = os.path.join(root, "Custom Scenery", "Global Airports", "Earth nav data")
    os.makedirs(d)
    with open(os.path.join(d, "apt.dat"), "w") as f:
        f.write(APT)
    xp = fake_xp.install(root)
    xp.data.update(C172)
    sys.modules.pop("PI_AeroCarriere", None)
    plugin_mod = importlib.import_module("PI_AeroCarriere")
    p = plugin_mod.PythonInterface()
    name, sig, desc = p.XPluginStart()
    assert name == "AeroCarriere"
    assert p.XPluginEnable() == 1
    return xp, p


def tick(xp, p, n=1, dt=0.5, **data):
    for _ in range(n):
        xp.data["sim/time/total_flight_time_sec"] = xp.data.get(
            "sim/time/total_flight_time_sec", 0.0) + dt
        for k, v in data.items():
            xp.data[k] = v
        for cb in list(xp.flight_loops):
            assert cb(dt, 0, 0, None) == -1.0


def set_pos(xp, lat, lon):
    xp.data["sim/flightmodel/position/latitude"] = lat
    xp.data["sim/flightmodel/position/longitude"] = lon


def wait_airports(xp, p):
    for _ in range(100):
        tick(xp, p)
        if p.game.airports is not None:
            return
        time.sleep(0.02)
    raise AssertionError("base aeroports non chargee")


def test_plugin_end_to_end(tmp_path):
    xp, p = start_plugin(tmp_path)
    set_pos(xp, 48.7519, 2.1062)
    wait_airports(xp, p)
    tick(xp, p, 8)
    assert p.game.aircraft.icao == "C172"
    assert p.game.aircraft.name == "Cessna 172 SP"
    assert p._errors == 0
    assert p.game.offers, "offres generees"

    # ouverture de la fenetre par la commande
    xp.commands["aerocarriere/fenetre"]("aerocarriere/fenetre", 0, None)
    assert p.window.is_visible()
    texts = " ".join(xp.visible_texts())
    assert "LFPN" in texts and "Accepter" in texts
    assert all(ord(c) < 128 for c in texts), "texte ASCII par defaut"

    # accepter la premiere offre de transport
    from aerocarriere import missions as M
    idx = [i for i, o in enumerate(p.game.offers) if o.kind != M.KIND_SCENIC][0]
    assert xp.click(p.window.m_offers[idx][2])
    assert p.game.mission is not None
    assert p.window.tab == "flight"
    dest = p.game.mission.dest

    # embarquer
    assert xp.click(p.window.f_board)
    payload = p.game.mission.payload_kg(p.cfg)
    assert xp.data["sim/flightmodel/weight/m_fixed"] == payload

    # decollage puis vol "teleporte" en petites etapes jusqu'a destination
    tick(xp, p, 8, **{"sim/flightmodel/failures/onground_any": 0,
                      "sim/flightmodel/position/y_agl": 100.0,
                      "sim/flightmodel/position/groundspeed": 55.0})
    assert p.game.mission.status == M.IN_FLIGHT
    lat0, lon0 = 48.7519, 2.1062
    steps = 400
    for i in range(1, steps + 1):
        f = i / float(steps)
        set_pos(xp, lat0 + (dest["lat"] - lat0) * f, lon0 + (dest["lon"] - lon0) * f)
        tick(xp, p, 1, dt=5.0)
    # atterrissage
    tick(xp, p, 4, dt=0.1, **{"sim/flightmodel/position/y_agl": 2.0,
                              "sim/flightmodel/position/vh_ind_fpm": -120.0})
    tick(xp, p, 50, dt=0.1, **{"sim/flightmodel/failures/onground_any": 1,
                               "sim/flightmodel/position/y_agl": 0.0,
                               "sim/flightmodel/position/vh_ind_fpm": 0.0,
                               "sim/flightmodel/position/groundspeed": 10.0})
    assert p.game.mission.status == M.ARRIVED
    money = p.game.career.money
    tick(xp, p, 10, **{"sim/flightmodel/position/groundspeed": 0.0,
                       "sim/flightmodel/engine/ENGN_running": [0] * 8})
    assert p.game.mission is None
    assert p.game.career.money != money
    assert xp.data["sim/flightmodel/weight/m_fixed"] == 0.0
    assert any("Mission terminee" in s for s in xp.spoken)
    assert p._errors == 0

    # onglets carriere et journal
    assert xp.click(p.window._tab_buttons["career"])
    assert any("Licence de pilote prive" in t for t in xp.visible_texts())
    assert xp.click(p.window._tab_buttons["journal"])
    assert any("Passagers" in t or "Fret" in t for t in xp.visible_texts())

    # arret : la sauvegarde existe et se relit
    p.XPluginDisable()
    p.XPluginStop()
    save = json.load(open(p.save_path, encoding="utf-8"))
    assert save["career"]["missions_ok"] == 1
    assert os.path.isfile(p.settings_path)
    assert os.path.isfile(p.cache_path)


def test_plugin_reload_restores_progress(tmp_path):
    xp, p = start_plugin(tmp_path)
    set_pos(xp, 48.7519, 2.1062)
    wait_airports(xp, p)
    tick(xp, p, 8)
    p.game.career.money = 12345
    p.game.accept(0)
    p.XPluginDisable()
    p.XPluginStop()

    sys.modules.pop("PI_AeroCarriere", None)
    plugin_mod = importlib.import_module("PI_AeroCarriere")
    p2 = plugin_mod.PythonInterface()
    p2.XPluginStart()
    p2.XPluginEnable()
    assert p2.game.career.money == 12345
    assert p2.game.mission is not None
    assert os.path.isfile(p2.save_path + ".bak")
