"""Base des aeroports, lue dans les fichiers apt.dat de X-Plane.

La lecture complete prend du temps (plusieurs centaines de Mo) : elle se fait
une seule fois, puis le resultat est garde dans un cache JSON. Ce module
n'appelle jamais l'API X-Plane : il peut tourner dans un thread.
"""
import glob
import json
import math
import os

from . import geo
from .storage import save_json

CACHE_VERSION = 2

KIND_LAND = "land"
KIND_SEA = "sea"
KIND_HELI = "heli"

# Codes de surface revetue (XP11 : 1, 2 ; XP12 ajoute 20-38 et 50-57)
_PAVED = set([1, 2]) | set(range(20, 39)) | set(range(50, 58))

_HEADERS = {b"1": KIND_LAND, b"16": KIND_SEA, b"17": KIND_HELI}
_PREFIXES = (b"1 ", b"16 ", b"17 ", b"100 ", b"101 ", b"102 ", b"1302 ",
             b"1\t", b"16\t", b"17\t", b"100\t", b"101\t", b"102\t", b"1302\t")


class Airport(object):
    __slots__ = ("ident", "name", "lat", "lon", "elev_ft", "kind", "rwy_m",
                 "paved")

    def __init__(self, ident, name, lat, lon, elev_ft=0, kind=KIND_LAND,
                 rwy_m=0, paved=False):
        self.ident = ident
        self.name = name
        self.lat = lat
        self.lon = lon
        self.elev_ft = elev_ft
        self.kind = kind
        self.rwy_m = rwy_m
        self.paved = paved

    def to_row(self):
        return [self.ident, self.name, round(self.lat, 6), round(self.lon, 6),
                int(self.elev_ft), self.kind, int(self.rwy_m),
                1 if self.paved else 0]

    @classmethod
    def from_row(cls, row):
        return cls(row[0], row[1], row[2], row[3], row[4], row[5], row[6],
                   bool(row[7]))

    def to_ref(self):
        """Petite description copiee dans les missions et la sauvegarde."""
        return {"ident": self.ident, "name": self.name,
                "lat": self.lat, "lon": self.lon}

    def __repr__(self):
        return "Airport(%s)" % self.ident


class _Builder(object):
    """Accumule les lignes d'un aeroport pendant la lecture d'apt.dat."""

    def __init__(self, ident, name, elev_ft, kind):
        self.ident = ident
        self.name = name
        self.elev_ft = elev_ft
        self.kind = kind
        self.datum = [None, None]
        self.points = []
        self.rwy_m = 0.0
        self.paved = False

    def runway(self, lat1, lon1, lat2, lon2, paved):
        length = geo.distance_m(lat1, lon1, lat2, lon2)
        self.points.append((lat1, lon1))
        self.points.append((lat2, lon2))
        if length > self.rwy_m:
            self.rwy_m = length
            self.paved = paved

    def build(self):
        lat, lon = self.datum
        if lat is None or lon is None:
            if not self.points:
                return None
            lat = sum(p[0] for p in self.points) / len(self.points)
            lon = sum(p[1] for p in self.points) / len(self.points)
        return Airport(self.ident, self.name, lat, lon, self.elev_ft,
                       self.kind, self.rwy_m, self.paved)


def parse_apt_dat(path, into):
    """Lit un fichier apt.dat et ajoute/remplace les aeroports dans le
    dictionnaire `into` (ident -> Airport). Retourne le nombre lu."""
    count = [0]
    current = [None]

    def flush():
        b = current[0]
        current[0] = None
        if b is None:
            return
        ap = b.build()
        if ap is None:
            return
        if ap.name.startswith("[X]"):      # aeroport ferme
            into.pop(ap.ident, None)
            return
        into[ap.ident] = ap
        count[0] += 1

    with open(path, "rb") as f:
        for line in f:
            if not line.startswith(_PREFIXES):
                if line.startswith(b"99"):
                    flush()
                continue
            parts = line.split()
            code = parts[0]
            try:
                if code in _HEADERS:
                    flush()
                    if len(parts) < 5:
                        continue
                    name = b" ".join(parts[5:]).decode("utf-8", "replace")
                    ident = parts[4].decode("utf-8", "replace")
                    current[0] = _Builder(ident, name or ident,
                                          float(parts[1]), _HEADERS[code])
                    continue
                b = current[0]
                if b is None:
                    continue
                if code == b"100" and len(parts) >= 20:
                    surface = int(float(parts[2]))
                    b.runway(float(parts[9]), float(parts[10]),
                             float(parts[18]), float(parts[19]),
                             surface in _PAVED)
                elif code == b"101" and len(parts) >= 9:
                    b.runway(float(parts[4]), float(parts[5]),
                             float(parts[7]), float(parts[8]), False)
                elif code == b"102" and len(parts) >= 4:
                    b.points.append((float(parts[2]), float(parts[3])))
                elif code == b"1302" and len(parts) >= 3:
                    key = parts[1]
                    if key == b"datum_lat":
                        b.datum[0] = float(parts[2])
                    elif key == b"datum_lon":
                        b.datum[1] = float(parts[2])
            except (ValueError, IndexError):
                continue
    flush()
    return count[0]


def find_apt_files(xp_root):
    """Fichiers apt.dat dans l'ordre de lecture (les derniers l'emportent)."""
    files = []
    candidates = [
        os.path.join(xp_root, "Resources", "default scenery", "default apt dat",
                     "Earth nav data", "apt.dat"),
        os.path.join(xp_root, "Global Scenery", "Global Airports",
                     "Earth nav data", "apt.dat"),          # X-Plane 12
        os.path.join(xp_root, "Custom Scenery", "Global Airports",
                     "Earth nav data", "apt.dat"),          # X-Plane 11
    ]
    for c in candidates:
        if os.path.isfile(c):
            files.append(c)
    custom = sorted(glob.glob(os.path.join(xp_root, "Custom Scenery", "*",
                                           "Earth nav data", "apt.dat")))
    for c in custom:
        if os.path.normcase(c) not in [os.path.normcase(x) for x in files]:
            files.append(c)
    return files


def _signature(files):
    sig = []
    for f in files:
        try:
            st = os.stat(f)
            sig.append([f, int(st.st_mtime), st.st_size])
        except OSError:
            pass
    return sig


class AirportDB(object):
    def __init__(self, airports):
        self.by_ident = {}
        self.grid = {}
        for ap in airports:
            self.by_ident[ap.ident] = ap
            cell = (int(math.floor(ap.lat)), int(math.floor(ap.lon)))
            self.grid.setdefault(cell, []).append(ap)

    def __len__(self):
        return len(self.by_ident)

    def find(self, ident):
        return self.by_ident.get(ident)

    def _cells(self, lat, lon, radius_nm):
        dlat = radius_nm / 60.0 + 1
        lat0 = int(math.floor(max(-90.0, lat - dlat)))
        lat1 = int(math.floor(min(89.999, lat + dlat)))
        coslat = max(0.01, min(math.cos(math.radians(lat0)),
                               math.cos(math.radians(lat1 + 1)),
                               math.cos(math.radians(lat))))
        dlon = radius_nm / (60.0 * coslat) + 1
        if dlon >= 180 or lat1 >= 88 or lat0 <= -89:
            lons = range(-180, 180)
        else:
            lo = int(math.floor(lon - dlon))
            hi = int(math.floor(lon + dlon))
            lons = [((x + 180) % 360) - 180 for x in range(lo, hi + 1)]
            lons = sorted(set(lons))
        for la in range(lat0, lat1 + 1):
            for lo in lons:
                cell = self.grid.get((la, lo))
                if cell:
                    yield cell

    def within(self, lat, lon, dmin_nm, dmax_nm, accept=None):
        """Liste de (aeroport, distance) entre dmin et dmax."""
        out = []
        for cell in self._cells(lat, lon, dmax_nm):
            for ap in cell:
                d = geo.distance_nm(lat, lon, ap.lat, ap.lon)
                if dmin_nm <= d <= dmax_nm and (accept is None or accept(ap)):
                    out.append((ap, d))
        return out

    def nearest(self, lat, lon, max_nm=3.0, accept=None):
        best = None
        best_d = None
        for ap, d in self.within(lat, lon, 0.0, max_nm, accept):
            if best_d is None or d < best_d:
                best, best_d = ap, d
        return best, best_d


def load_or_build(xp_root, cache_path, log=None):
    """Charge le cache si les apt.dat n'ont pas change, sinon relit tout."""
    def say(msg):
        if log:
            log(msg)

    files = find_apt_files(xp_root)
    sig = _signature(files)
    if os.path.isfile(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if data.get("version") == CACHE_VERSION and data.get("sources") == sig:
                airports = [Airport.from_row(r) for r in data["airports"]]
                say("Base aéroports chargée depuis le cache (%d)." % len(airports))
                return AirportDB(airports)
        except (ValueError, KeyError, IndexError, OSError):
            say("Cache aéroports illisible, reconstruction.")
    if not files:
        say("Aucun fichier apt.dat trouvé.")
        return None
    by_ident = {}
    for path in files:
        try:
            n = parse_apt_dat(path, by_ident)
            say("apt.dat lu : %s (%d aéroports)" % (path, n))
        except (IOError, OSError) as e:
            say("Erreur de lecture %s : %s" % (path, e))
    airports = list(by_ident.values())
    try:
        save_json(cache_path, {"version": CACHE_VERSION, "sources": sig,
                               "airports": [a.to_row() for a in airports]})
    except (IOError, OSError) as e:
        say("Impossible d'écrire le cache : %s" % e)
    return AirportDB(airports)
