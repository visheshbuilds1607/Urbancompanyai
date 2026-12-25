import math

from .config import MARKETS, NEARBY_KM


def distance_km(a: str, b: str) -> float:
    lat1, lon1 = MARKETS[a][:2]
    lat2, lon2 = MARKETS[b][:2]
    dlat, dlon = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    h = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def nearby(market: str) -> list[str]:
    return sorted((m for m in MARKETS if m != market and distance_km(market, m) <= NEARBY_KM),
                  key=lambda m: distance_km(market, m))
