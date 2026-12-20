"""Identification de l'avion charge dans X-Plane et de sa categorie."""

# Types de moteurs X-Plane (dataref sim/aircraft/prop/acf_en_type)
ENG_RECIP_CARB = 0
ENG_RECIP_INJ = 1
ENG_FREE_TURBINE = 2
ENG_ELECTRIC = 3
ENG_LO_BYPASS_JET = 4
ENG_HI_BYPASS_JET = 5
ENG_ROCKET = 6
ENG_TIP_ROCKET = 7
ENG_FIXED_TURBINE = 8

JET_TYPES = (ENG_LO_BYPASS_JET, ENG_HI_BYPASS_JET, ENG_ROCKET)
TURBOPROP_TYPES = (ENG_FREE_TURBINE, ENG_FIXED_TURBINE)


class AircraftInfo(object):
    def __init__(self, icao="", name="", n_engines=1, engine_type=0,
                 empty_kg=0.0, mtow_kg=0.0, max_fuel_kg=0.0, is_heli=False,
                 path=""):
        self.icao = (icao or "").strip()
        self.name = (name or "").strip()
        self.n_engines = int(n_engines or 0)
        self.engine_type = int(engine_type or 0)
        self.empty_kg = float(empty_kg or 0.0)
        self.mtow_kg = float(mtow_kg or 0.0)
        self.max_fuel_kg = float(max_fuel_kg or 0.0)
        self.is_heli = bool(is_heli)
        self.path = path or ""

    @property
    def label(self):
        if self.icao and self.name and self.icao not in self.name:
            return "%s (%s)" % (self.name, self.icao)
        return self.name or self.icao or "Avion inconnu"

    @property
    def key(self):
        """Identifiant stable de l'avion (pour detecter un changement)."""
        return self.path or ("%s|%s" % (self.icao, self.name))

    def to_dict(self):
        return dict(self.__dict__)


def classify(info):
    """Retourne la cle de categorie (voir config.CATEGORIES) ou None si
    l'appareil n'est pas pris en charge (planeur, etc.)."""
    if info.is_heli:
        return "HELI"
    if info.n_engines <= 0:
        return None
    mtow = info.mtow_kg
    et = info.engine_type
    if et in JET_TYPES:
        if mtow < 22000:
            return "BIZ"
        if mtow < 150000:
            return "LINER"
        return "HEAVY"
    if et in TURBOPROP_TYPES:
        if mtow <= 8000:
            return "TPL"
        return "TPH"
    # Pistons et electrique
    if info.n_engines >= 2:
        return "MEP"
    return "SEP"


def payload_capacity_kg(info, fuel_kg, cfg):
    """Charge utile disponible (hors pilote) pour une quantite de carburant."""
    if info.mtow_kg <= 0 or info.empty_kg <= 0 or info.mtow_kg <= info.empty_kg:
        return None  # donnees inconnues
    return info.mtow_kg - info.empty_kg - fuel_kg - cfg["poids_pilote_kg"]


def max_range_nm(info, cat):
    """Autonomie approximative (avec reserve) d'apres le carburant max."""
    if info.max_fuel_kg <= 0:
        return None
    hours = info.max_fuel_kg / float(cat["conso_kg_h"])
    return max(0.0, (hours - 0.75) * cat["croisiere_kt"] * 0.85)
