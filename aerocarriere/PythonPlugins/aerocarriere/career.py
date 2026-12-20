"""Profil du pilote : argent, heures, licences, reputation, historique."""
from .config import licence_by_id

SAVE_VERSION = 1
HISTORY_MAX = 100


class Career(object):
    def __init__(self, cfg):
        self.cfg = cfg
        self.pilot_name = cfg["nom_pilote"]
        self.money = float(cfg["argent_depart"])
        self.reputation = float(cfg["reputation_depart"])
        self.xp = 0
        self.flight_s = 0.0
        self.flight_s_by_cat = {}
        self.licences = ["PPL"]
        self.missions_ok = 0
        self.missions_failed = 0
        self.landings = 0
        self.best_landing_fpm = None
        self.distance_nm = 0.0
        self.history = []       # [{"titre":..., "net":...}, ...] du plus recent au plus ancien
        self.next_mission_id = 1

    # --- heures et grades -------------------------------------------------
    @property
    def hours(self):
        return self.flight_s / 3600.0

    def add_flight_time(self, seconds, cat_key):
        self.flight_s += seconds
        if cat_key:
            self.flight_s_by_cat[cat_key] = self.flight_s_by_cat.get(cat_key, 0.0) + seconds

    def rank(self):
        name = self.cfg["grades"][0][1]
        for hours, label in self.cfg["grades"]:
            if self.hours >= hours:
                name = label
        return name

    def next_rank(self):
        for hours, label in self.cfg["grades"]:
            if self.hours < hours:
                return label, hours
        return None, None

    # --- argent et reputation --------------------------------------------
    def add_money(self, amount):
        self.money += amount

    def add_reputation(self, delta):
        self.reputation = max(0.0, min(100.0, self.reputation + delta))

    def pay_multiplier(self):
        """0.8 (reputation 0) a 1.2 (reputation 100)."""
        return 0.8 + self.reputation / 250.0

    # --- licences ---------------------------------------------------------
    def can_fly(self, cat_key):
        cat = self.cfg["categories"].get(cat_key)
        return bool(cat) and cat["licence"] in self.licences

    def licence_status(self, lic_id):
        """(possedee, achetable, raisons)"""
        lic = licence_by_id(self.cfg, lic_id)
        if lic is None:
            return False, False, ["Licence inconnue"]
        if lic_id in self.licences:
            return True, False, []
        reasons = []
        for req in lic["requiert"]:
            if req not in self.licences:
                other = licence_by_id(self.cfg, req)
                reasons.append("nécessite %s" % (other["nom"] if other else req))
        if self.hours < lic["heures"]:
            reasons.append("%d h de vol requises (vous : %.1f h)" % (lic["heures"], self.hours))
        if self.money < lic["prix"]:
            reasons.append("coûte %s" % fmt_money(lic["prix"]))
        return False, not reasons, reasons

    def buy_licence(self, lic_id):
        owned, ok, reasons = self.licence_status(lic_id)
        lic = licence_by_id(self.cfg, lic_id)
        if owned:
            return False, "Vous avez déjà cette licence."
        if not ok:
            return False, "Impossible : " + ", ".join(reasons)
        self.money -= lic["prix"]
        self.licences.append(lic_id)
        self.add_history("Licence obtenue : %s" % lic["nom"], -lic["prix"])
        return True, "Félicitations ! %s obtenue." % lic["nom"]

    # --- historique -------------------------------------------------------
    def add_history(self, title, net):
        self.history.insert(0, {"titre": title, "net": round(net, 2)})
        del self.history[HISTORY_MAX:]

    def new_mission_id(self):
        mid = self.next_mission_id
        self.next_mission_id += 1
        return mid

    # --- sauvegarde -------------------------------------------------------
    _FIELDS = ["pilot_name", "money", "reputation", "xp", "flight_s",
               "flight_s_by_cat", "licences", "missions_ok", "missions_failed",
               "landings", "best_landing_fpm", "distance_nm", "history",
               "next_mission_id"]

    def to_dict(self):
        d = {"version": SAVE_VERSION}
        for k in self._FIELDS:
            d[k] = getattr(self, k)
        return d

    @classmethod
    def from_dict(cls, cfg, d):
        c = cls(cfg)
        for k in cls._FIELDS:
            if k in d:
                setattr(c, k, d[k])
        if "PPL" not in c.licences:
            c.licences.insert(0, "PPL")
        return c


def fmt_money(amount):
    """1234567.8 -> '1 234 568 €'"""
    neg = amount < 0
    s = "{:,.0f}".format(abs(amount)).replace(",", " ")
    return ("-" if neg else "") + s + " €"


def fmt_duration(seconds):
    seconds = max(0, int(seconds))
    h, rem = divmod(seconds, 3600)
    m = rem // 60
    if h:
        return "%d h %02d" % (h, m)
    return "%d min" % m
