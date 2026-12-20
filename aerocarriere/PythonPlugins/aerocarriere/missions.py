"""Generation des missions et calcul du resultat."""
from . import geo
from .aircraft import payload_capacity_kg, max_range_nm

KIND_PAX = "passagers"
KIND_CARGO = "fret"
KIND_SCENIC = "bapteme"

KIND_LABELS = {
    KIND_PAX: "Passagers",
    KIND_CARGO: "Fret",
    KIND_SCENIC: "Baptême de l'air",
}

# Etats d'une mission acceptee
ACCEPTED = "ACCEPTEE"      # en attente d'embarquement
BOARDED = "EMBARQUEE"      # charge a bord, pas encore decolle
IN_FLIGHT = "EN_VOL"
ARRIVED = "ARRIVEE"        # pose a destination, en attente de debarquement

STATUS_LABELS = {
    ACCEPTED: "Acceptée – embarquement à faire",
    BOARDED: "Embarquement terminé – prêt au départ",
    IN_FLIGHT: "En vol",
    ARRIVED: "Arrivée – débarquement à faire",
}

CLIENTS_PAX = [
    "Particulier", "Famille en vacances", "Cabinet d'avocats",
    "Équipe de tournage", "Club de rugby amateur", "Groupe de touristes",
    "Ingénieurs d'un chantier", "Agence de voyage", "Couple de jeunes mariés",
    "Photographe de presse", "Délégation municipale", "Médecin de garde",
]

CLIENTS_CARGO = [
    "Coopérative agricole", "Garage aéronautique", "Hôpital régional",
    "Entreprise de BTP", "Laboratoire d'analyses", "Imprimerie",
    "Galerie d'art", "Producteur local", "Service postal",
    "Station de recherche",
]

# (description, fragile)
CARGOS = [
    ("Pièces détachées", False), ("Courrier et colis", False),
    ("Matériel médical", True), ("Produits frais", False),
    ("Matériel électronique", True), ("Vins et spiritueux", True),
    ("Matériaux de construction", False), ("Œuvres d'art", True),
    ("Outillage de chantier", False), ("Journaux", False),
    ("Échantillons de laboratoire", True), ("Semences", False),
]


class Mission(object):
    _FIELDS = ["id", "kind", "origin", "dest", "distance_nm", "cat", "pax",
               "cargo_kg", "cargo_desc", "client", "urgent", "fragile",
               "pay", "allowed_s", "min_air_s", "est_cost", "fuel_need_kg",
               "status", "timer_s", "air_s", "fuel_start_kg", "payload_prev_kg",
               "max_g", "min_g", "max_bank", "final_landing", "aircraft_key"]

    def __init__(self, **kw):
        self.id = 0
        self.kind = KIND_PAX
        self.origin = None
        self.dest = None
        self.distance_nm = 0.0
        self.cat = "SEP"
        self.pax = 0
        self.cargo_kg = 0
        self.cargo_desc = ""
        self.client = ""
        self.urgent = False
        self.fragile = False
        self.pay = 0.0
        self.allowed_s = 3600.0
        self.min_air_s = 0.0
        self.est_cost = 0.0
        self.fuel_need_kg = 0.0
        # suivi
        self.status = None
        self.timer_s = 0.0
        self.air_s = 0.0
        self.fuel_start_kg = None
        self.payload_prev_kg = None
        self.max_g = 1.0
        self.min_g = 1.0
        self.max_bank = 0.0
        self.final_landing = None
        self.aircraft_key = None
        for k, v in kw.items():
            setattr(self, k, v)

    def payload_kg(self, cfg):
        return self.pax * cfg["poids_passager_kg"] + self.cargo_kg

    def title(self):
        if self.kind == KIND_SCENIC:
            return "Baptême de l'air au départ de %s" % self.origin["ident"]
        return "%s %s → %s" % (KIND_LABELS[self.kind], self.origin["ident"],
                               self.dest["ident"])

    def load_text(self):
        if self.kind == KIND_CARGO:
            extra = []
            if self.fragile:
                extra.append("FRAGILE")
            if self.urgent:
                extra.append("URGENT")
            tags = (" [" + ", ".join(extra) + "]") if extra else ""
            return "%d kg de %s%s" % (self.cargo_kg, self.cargo_desc.lower(), tags)
        txt = "%d passager%s" % (self.pax, "s" if self.pax > 1 else "")
        if self.urgent:
            txt += " [URGENT]"
        return txt

    def to_dict(self):
        return dict((k, getattr(self, k)) for k in self._FIELDS)

    @classmethod
    def from_dict(cls, d):
        m = cls()
        for k in cls._FIELDS:
            if k in d:
                setattr(m, k, d[k])
        return m


def airport_suits(ap, cat_key, cat):
    if ap.name.startswith("[X]"):
        return False
    if cat_key == "HELI":
        return ap.kind != "sea"
    if ap.kind != "land":
        return False
    if ap.rwy_m and ap.rwy_m < cat["piste_min_m"]:
        return False
    if cat["piste_dure"] and ap.rwy_m and not ap.paved:
        return False
    return True


def landing_fee(cfg, aircraft, dest_ap):
    tonnes = max(1.0, (aircraft.mtow_kg or 1000.0) / 1000.0)
    size = 1.0
    if dest_ap is not None and dest_ap.rwy_m:
        if dest_ap.rwy_m >= 3000:
            size = 2.5
        elif dest_ap.rwy_m >= 2000:
            size = 1.5
    return round(cfg["taxe_atterrissage_t"] * tonnes * size, 0)


def _round10(x):
    return float(int(round(x / 10.0)) * 10)


def generate_offers(rng, cfg, career, aircraft, cat_key, origin, airports,
                    count=None):
    """Cree des offres au depart de `origin` (Airport) pour l'avion donne."""
    count = count or cfg["nb_offres"]
    cat = cfg["categories"][cat_key]
    dmin, dmax = cat["distance_nm"]
    rng_max = max_range_nm(aircraft, cat)
    if rng_max is not None:
        dmax = max(dmin + 5, min(dmax, rng_max))

    candidates = airports.within(
        origin.lat, origin.lon, dmin, dmax,
        accept=lambda ap: ap.ident != origin.ident and airport_suits(ap, cat_key, cat))
    rng.shuffle(candidates)

    kinds = [KIND_PAX] * 50 + [KIND_CARGO] * 35
    if cat_key in ("SEP", "HELI", "MEP"):
        kinds += [KIND_SCENIC] * 15

    offers = []
    tries = 0
    while len(offers) < count and tries < count * 4:
        tries += 1
        kind = rng.choice(kinds)
        if kind == KIND_SCENIC:
            m = _make_scenic(rng, cfg, career, aircraft, cat_key, cat, origin)
        else:
            if not candidates:
                continue
            dest, dist = candidates.pop()
            m = _make_transport(rng, cfg, career, aircraft, cat_key, cat,
                                origin, dest, dist, kind)
        if m is not None:
            offers.append(m)
    return offers


def _fuel_need(cfg, cat, dist_nm, extra_h=0.0):
    return (dist_nm / cat["croisiere_kt"] + 0.3 + extra_h
            + cfg["reserve_carburant_h"]) * cat["conso_kg_h"]


def _estimated_cost(cfg, cat, aircraft, block_h, fuel_burn_kg, dest_ap):
    price = cfg["prix_carburant_kg"][cat["carburant"]]
    return (cat["location_h"] * block_h + fuel_burn_kg * price
            + landing_fee(cfg, aircraft, dest_ap))


def _make_transport(rng, cfg, career, aircraft, cat_key, cat, origin, dest,
                    dist, kind):
    fuel_need = _fuel_need(cfg, cat, dist)
    cap = payload_capacity_kg(aircraft, fuel_need, cfg)
    if cap is None:
        cap = cat["sieges_max"] * cfg["poids_passager_kg"]
    if cap < cfg["poids_passager_kg"] * 0.6:
        return None
    seats = int(min(cat["sieges_max"], cap // cfg["poids_passager_kg"]))
    urgent = rng.random() < 0.2
    fragile = False
    pax = 0
    cargo_kg = 0
    desc = ""
    if kind == KIND_PAX:
        if seats < 1:
            return None
        if seats <= 9:
            pax = rng.randint(1, seats)
        else:
            pax = max(1, int(seats * rng.uniform(0.55, 1.0)))
        client = rng.choice(CLIENTS_PAX)
        pay = cat["base_mission"] + pax * dist * cat["tarif_pax_nm"]
    else:
        desc, fragile = rng.choice(CARGOS)
        cargo_kg = int(cap * rng.uniform(0.3, 0.95))
        cargo_kg = max(10, (cargo_kg // 5) * 5)
        client = rng.choice(CLIENTS_CARGO)
        pay = cat["base_mission"] + cargo_kg * dist * cat["tarif_fret_kg_nm"]
    if urgent:
        pay *= 1 + cfg["bonus_urgent"]
    if fragile:
        pay *= 1 + cfg["bonus_fragile"]
    pay = _round10(pay * career.pay_multiplier())

    est_h = dist / cat["croisiere_kt"] + 0.35
    if urgent:
        allowed = est_h * 1.25 + 0.25
    else:
        allowed = est_h * 1.6 + 0.5
    burn = (dist / cat["croisiere_kt"] + 0.3) * cat["conso_kg_h"]
    m = Mission(kind=kind, origin=origin.to_ref(), dest=dest.to_ref(),
                distance_nm=round(dist, 1), cat=cat_key, pax=pax,
                cargo_kg=cargo_kg, cargo_desc=desc, client=client,
                urgent=urgent, fragile=fragile, pay=pay,
                allowed_s=allowed * 3600.0, fuel_need_kg=round(fuel_need),
                est_cost=round(_estimated_cost(cfg, cat, aircraft, est_h, burn, dest)))
    m.id = career.new_mission_id()
    return m


def _make_scenic(rng, cfg, career, aircraft, cat_key, cat, origin):
    min_air_min = rng.choice([20, 25, 30, 35, 40, 45])
    fuel_need = _fuel_need(cfg, cat, 0, min_air_min / 60.0)
    cap = payload_capacity_kg(aircraft, fuel_need, cfg)
    if cap is None:
        cap = cat["sieges_max"] * cfg["poids_passager_kg"]
    seats = int(min(cat["sieges_max"], 3, cap // cfg["poids_passager_kg"]))
    if seats < 1:
        return None
    pax = rng.randint(1, seats)
    per_pax = 3.0 * cat["location_h"] * (min_air_min / 60.0) / 2.0 + 40
    pay = _round10((60 + pax * per_pax) * career.pay_multiplier())
    block_h = min_air_min / 60.0 + 0.3
    burn = block_h * cat["conso_kg_h"]
    m = Mission(kind=KIND_SCENIC, origin=origin.to_ref(), dest=origin.to_ref(),
                distance_nm=0.0, cat=cat_key, pax=pax, client=rng.choice(
                    ["Anniversaire surprise", "Touristes", "Passionnés d'aviation",
                     "Enfant qui rêve de voler", "Couple en week-end"]),
                pay=pay, allowed_s=(min_air_min + 90) * 60.0,
                min_air_s=min_air_min * 60.0, fuel_need_kg=round(fuel_need),
                est_cost=round(_estimated_cost(cfg, cat, aircraft, block_h, burn, origin)))
    m.id = career.new_mission_id()
    return m


def rate_landing(cfg, fpm):
    """Retourne (libelle, bonus, reputation, part_franchise)."""
    fpm = abs(fpm)
    for limit, label, bonus, rep, fee in cfg["atterrissages"]:
        if fpm <= limit:
            return label, bonus, rep, fee
    last = cfg["atterrissages"][-1]
    return last[1], last[2], last[3], last[4]


def evaluate(cfg, mission, aircraft, dest_ap, fuel_end_kg):
    """Calcule le bilan d'une mission terminee.
    Retourne un dict : lignes [(libelle, montant)], net, reputation, xp."""
    cat = cfg["categories"][mission.cat]
    lines = []
    notes = []
    pct = 0.0
    rep = 0.0
    landing = mission.final_landing or {"fpm": 0, "g": 1.0, "bounces": 0}

    label, bonus, rep_l, fee_part = rate_landing(cfg, landing["fpm"])
    notes.append("Atterrissage : %d ft/min, %.2f G – %s" % (
        abs(landing["fpm"]), landing["g"], label))
    pct += bonus
    rep += rep_l
    if landing.get("bounces"):
        pct -= cfg["penalite_rebond"] * landing["bounces"]
        notes.append("Rebonds : %d" % landing["bounces"])

    late_s = mission.timer_s - mission.allowed_s
    if late_s > 0:
        steps = int(late_s // 600) + 1
        pen = min(cfg["penalite_retard_max"], steps * cfg["penalite_retard_10min"])
        pct -= pen
        rep -= 2
        notes.append("Retard de %d min (-%d %%)" % (late_s // 60, pen * 100))
    else:
        rep += 1
        notes.append("À l'heure")

    if mission.pax > 0:
        if (mission.max_g > cfg["confort_g_max"] or mission.min_g < cfg["confort_g_min"]
                or mission.max_bank > cfg["confort_inclinaison_max"]):
            pct -= cfg["penalite_inconfort"]
            rep -= 2
            notes.append("Passagers secoués (%.1f G max, %d° d'inclinaison max)" % (
                mission.max_g, mission.max_bank))
    if mission.fragile and (abs(landing["fpm"]) > cfg["fragile_fpm_max"]
                            or landing["g"] > cfg["fragile_g_max"]
                            or mission.max_g > cfg["fragile_g_max"]):
        pct -= cfg["penalite_fragile"]
        rep -= 3
        notes.append("Marchandise fragile endommagée")

    income = max(0.0, mission.pay * (1.0 + pct))
    lines.append(("Paiement du client", mission.pay))
    if income != mission.pay:
        lines.append(("Bonus / pénalités (%+d %%)" % round(pct * 100), income - mission.pay))

    block_h = mission.timer_s / 3600.0
    rental = cat["location_h"] * block_h
    lines.append(("Location de l'avion (%.1f h)" % block_h, -rental))
    if mission.fuel_start_kg is not None and fuel_end_kg is not None:
        burned = max(0.0, mission.fuel_start_kg - fuel_end_kg)
        price = cfg["prix_carburant_kg"][cat["carburant"]]
        lines.append(("Carburant (%d kg)" % burned, -burned * price))
    lines.append(("Taxe d'atterrissage", -landing_fee(cfg, aircraft, dest_ap)))
    if fee_part > 0:
        lines.append(("Inspection / réparation du train", -cat["franchise"] * fee_part))

    net = sum(a for _, a in lines)
    xp = int(50 + mission.distance_nm / 10.0 + mission.air_s / 120.0
             + max(0, bonus) * 200)
    return {"lines": [(l, round(a, 2)) for l, a in lines], "net": round(net, 2),
            "reputation": rep, "xp": xp, "notes": notes}


def distance_to(mission_point, lat, lon):
    return geo.distance_nm(lat, lon, mission_point["lat"], mission_point["lon"])
