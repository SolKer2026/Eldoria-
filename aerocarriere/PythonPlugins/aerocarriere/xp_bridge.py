"""Lecture de l'etat de l'avion dans X-Plane (datarefs) via XPPython3.

Tout ce qui depend de l'API X-Plane est regroupe ici : si une fonction
manque ou change selon la version de XPPython3, c'est le seul endroit a
corriger.
"""
from .aircraft import AircraftInfo
from .tracker import Telemetry

DR = {
    "lat": "sim/flightmodel/position/latitude",
    "lon": "sim/flightmodel/position/longitude",
    "elev": "sim/flightmodel/position/elevation",
    "agl": "sim/flightmodel/position/y_agl",
    "gs": "sim/flightmodel/position/groundspeed",
    "ias": "sim/flightmodel/position/indicated_airspeed",
    "vs": "sim/flightmodel/position/vh_ind_fpm",
    "phi": "sim/flightmodel/position/phi",
    "on_ground": "sim/flightmodel/failures/onground_any",
    "g": "sim/flightmodel/forces/g_nrml",
    "fuel": "sim/flightmodel/weight/m_fuel_total",
    "payload": "sim/flightmodel/weight/m_fixed",
    "engines": "sim/flightmodel/engine/ENGN_running",
    "pbrake": "sim/cockpit2/controls/parking_brake_ratio",
    "crashed": "sim/flightmodel2/misc/has_crashed",
    "paused": "sim/time/paused",
    "sim_time": "sim/time/total_flight_time_sec",
    # avion
    "acf_icao": "sim/aircraft/view/acf_ICAO",
    "acf_descrip": "sim/aircraft/view/acf_descrip",
    "acf_ui_name": "sim/aircraft/view/acf_ui_name",
    "n_engines": "sim/aircraft/engine/acf_num_engines",
    "en_type": "sim/aircraft/prop/acf_en_type",
    "m_empty": "sim/aircraft/weight/acf_m_empty",
    "m_max": "sim/aircraft/weight/acf_m_max",
    "m_fuel_max": "sim/aircraft/weight/acf_m_fuel_tot",
    "is_heli": "sim/aircraft2/metadata/is_helicopter",
}


class XPlaneBridge(object):
    def __init__(self, xp):
        self.xp = xp
        self.refs = {}
        for key, name in DR.items():
            try:
                self.refs[key] = xp.findDataRef(name)
            except Exception:
                self.refs[key] = None
        self._n_engines = 1

    # --- lecture brute ----------------------------------------------------
    def _f(self, key, default=0.0):
        ref = self.refs.get(key)
        if ref is None:
            return default
        try:
            return float(self.xp.getDataf(ref))
        except Exception:
            return default

    def _d(self, key, default=0.0):
        ref = self.refs.get(key)
        if ref is None:
            return default
        try:
            return float(self.xp.getDatad(ref))
        except Exception:
            return self._f(key, default)

    def _i(self, key, default=0):
        ref = self.refs.get(key)
        if ref is None:
            return default
        try:
            return int(self.xp.getDatai(ref))
        except Exception:
            return default

    def _vi(self, key, count):
        ref = self.refs.get(key)
        if ref is None:
            return []
        values = []
        try:
            res = self.xp.getDatavi(ref, values, 0, count)
            if not values and isinstance(res, (list, tuple)):
                values = list(res)
        except Exception:
            return []
        return values

    def _s(self, key, count=260):
        ref = self.refs.get(key)
        if ref is None:
            return ""
        getdatas = getattr(self.xp, "getDatas", None)
        if getdatas is not None:
            try:
                s = getdatas(ref)
                if s is not None:
                    return str(s).split("\x00")[0].strip()
            except Exception:
                pass
        values = []
        try:
            res = self.xp.getDatab(ref, values, 0, count)
            if not values and isinstance(res, (list, tuple, bytes, bytearray)):
                values = list(res)
            raw = bytes(bytearray(v & 0xFF for v in values))
            return raw.split(b"\x00")[0].decode("utf-8", "replace").strip()
        except Exception:
            return ""

    # --- interface pour le jeu --------------------------------------------
    def read_telemetry(self):
        engines = self._vi("engines", 8)[:max(1, self._n_engines)]
        return Telemetry(
            lat=self._d("lat"), lon=self._d("lon"), elev_m=self._d("elev"),
            agl_m=self._f("agl"), gs_ms=self._f("gs"), ias_kt=self._f("ias"),
            vs_fpm=self._f("vs"), on_ground=self._i("on_ground", 1) != 0,
            g=self._f("g", 1.0), bank_deg=self._f("phi"),
            fuel_kg=self._f("fuel"), payload_kg=self._f("payload"),
            engines_running=any(e != 0 for e in engines) if engines else True,
            parking_brake=self._f("pbrake"), crashed=self._i("crashed") != 0,
            paused=self._i("paused") != 0, sim_time=self._f("sim_time"),
        )

    def read_aircraft(self):
        n = self._i("n_engines", 1)
        self._n_engines = n
        types = self._vi("en_type", 8)
        path = ""
        try:
            model = self.xp.getNthAircraftModel(0)
            if isinstance(model, (list, tuple)) and len(model) >= 2:
                path = model[1] or model[0]
        except Exception:
            pass
        name = self._s("acf_ui_name") or self._s("acf_descrip")
        return AircraftInfo(
            icao=self._s("acf_icao", 40), name=name, n_engines=n,
            engine_type=types[0] if types else 0,
            empty_kg=self._f("m_empty"), mtow_kg=self._f("m_max"),
            max_fuel_kg=self._f("m_fuel_max"), is_heli=self._i("is_heli") != 0,
            path=path,
        )

    def get_payload(self):
        return self._f("payload")

    def set_payload(self, kg):
        ref = self.refs.get("payload")
        if ref is not None:
            self.xp.setDataf(ref, float(kg))

    def speak(self, text):
        try:
            self.xp.speakString(text)
        except Exception:
            pass
