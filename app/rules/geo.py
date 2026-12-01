"""Геометрия: расстояние, круг, полигон, поиск геозоны."""
import math

EARTH_RADIUS_M = 6371000.0


def distance_m(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    d_phi = p2 - p1
    d_lambda = math.radians(lon2 - lon1)
    a = (math.sin(d_phi / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(d_lambda / 2) ** 2)
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def point_in_circle(lat, lon, zone):
    if zone.center is None:
        return False
    return distance_m(lat, lon, zone.center[0], zone.center[1]) <= zone.radius_m


def point_in_polygon(lat, lon, vertices):
    """Метод луча: вершины — пары (lat, lon), замыкание не требуется."""
    if len(vertices) < 3:
        return False
    inside = False
    count = len(vertices)
    for i in range(count):
        lat_i, lon_i = vertices[i]
        lat_j, lon_j = vertices[(i + 1) % count]
        if (lat_i > lat) != (lat_j > lat):
            cross = (lon_j - lon_i) * (lat - lat_i) / (lat_j - lat_i) + lon_i
            if lon < cross:
                inside = not inside
    return inside


def point_in_zone(lat, lon, zone):
    if zone.type == "circle":
        return point_in_circle(lat, lon, zone)
    if zone.type == "polygon":
        return point_in_polygon(lat, lon, zone.vertices)
    return False


def zone_containing(lat, lon, zones):
    for zone in zones:
        if point_in_zone(lat, lon, zone):
            return zone
    return None
