"""Calculs geographiques simples."""
import math

EARTH_RADIUS_NM = 3440.065
M_PER_NM = 1852.0


def distance_nm(lat1, lon1, lat2, lon2):
    """Distance orthodromique en milles nautiques."""
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_NM * math.asin(min(1.0, math.sqrt(a)))


def distance_m(lat1, lon1, lat2, lon2):
    return distance_nm(lat1, lon1, lat2, lon2) * M_PER_NM


def bearing_deg(lat1, lon1, lat2, lon2):
    """Cap vrai initial de 1 vers 2, en degres (0-360)."""
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(x, y)) + 360.0) % 360.0


_CARDINAUX = ["N", "NE", "E", "SE", "S", "SO", "O", "NO"]


def cardinal(bearing):
    return _CARDINAUX[int(((bearing % 360) + 22.5) // 45) % 8]
