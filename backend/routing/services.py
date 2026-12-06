"""
External API integrations (Open-Meteo Geocoding & Weather, OSRM Routing)
and geometric checkpoint sampling.
"""

from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
import requests
from django.core.cache import cache

from .risk import evaluate_checkpoint_risk

OSRM_BASE_URL = "https://router.project-osrm.org/route/v1/driving"
GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"

METERS_PER_MILE = 1609.344
CM_TO_INCHES = 0.393701
HTTP_TIMEOUT = 15


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two lat/lon points in miles."""
    r = 3958.7613
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def geocode_suggestions(query: str, count: int = 5) -> list[dict]:
    """Search places using Open-Meteo Geocoding API (no API key required)."""
    clean = query.strip()
    if len(clean) < 2:
        return []

    digest = hashlib.md5(f"{clean.lower()}:{count}".encode()).hexdigest()
    cache_key = f"geocode:{digest}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    # Open-Meteo works best on city name; if "City, State" is given, search city and filter.
    parts = [p.strip() for p in clean.split(",") if p.strip()]
    search_term = parts[0]
    hint = parts[1].lower() if len(parts) > 1 else None

    resp = requests.get(
        GEOCODE_URL,
        params={"name": search_term, "count": 10 if hint else count, "language": "en", "format": "json"},
        timeout=HTTP_TIMEOUT,
    )
    resp.raise_for_status()
    results = resp.json().get("results", [])

    if hint and results:
        filtered = [
            r for r in results
            if hint in (r.get("admin1") or "").lower()
            or hint in (r.get("country_code") or "").lower()
            or hint in (r.get("country") or "").lower()
        ]
        if filtered:
            results = filtered

    formatted = [
        {
            "name": r["name"],
            "admin1": r.get("admin1", ""),
            "country": r.get("country", ""),
            "label": ", ".join(filter(None, [r["name"], r.get("admin1"), r.get("country_code")])),
            "lat": r["latitude"],
            "lon": r["longitude"],
        }
        for r in results[:count]
    ]
    cache.set(cache_key, formatted, timeout=3600)
    return formatted


def resolve_location(place_or_coords: str) -> dict:
    """Resolve a place name (or 'lat,lon' string) to {label, lat, lon}."""
    text = place_or_coords.strip()
    if "," in text:
        pieces = [p.strip() for p in text.split(",")]
        if len(pieces) == 2:
            try:
                lat, lon = float(pieces[0]), float(pieces[1])
                if -90 <= lat <= 90 and -180 <= lon <= 180:
                    return {"label": f"{lat:.3f}, {lon:.3f}", "lat": lat, "lon": lon}
            except ValueError:
                pass

    matches = geocode_suggestions(text, count=1)
    if not matches:
        raise ValueError(f"Could not find location: '{place_or_coords}'")
    return matches[0]


def _call_osrm(waypoints: list[tuple[float, float]], alternatives: int = 3) -> list[dict]:
    coords_str = ";".join(f"{lon:.5f},{lat:.5f}" for lat, lon in waypoints)
    resp = requests.get(
        f"{OSRM_BASE_URL}/{coords_str}",
        params={"alternatives": alternatives, "overview": "full", "geometries": "geojson"},
        timeout=HTTP_TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get("code") != "Ok":
        return []
    return data.get("routes", [])


def fetch_three_routes(origin: dict, destination: dict) -> list[dict]:
    """
    Fetch 3 distinct driving routes between origin and destination using OSRM.
    If OSRM returns fewer than 3 alternatives, generate deterministic detour
    routes via perpendicular midpoint offsets.
    """
    cache_key = (
        f"routes:{origin['lat']:.3f},{origin['lon']:.3f}:"
        f"{destination['lat']:.3f},{destination['lon']:.3f}"
    )
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    raw_routes = _call_osrm(
        [(origin["lat"], origin["lon"]), (destination["lat"], destination["lon"])],
        alternatives=3,
    )

    # Deduplicate by rounded distance + duration
    unique_routes = []
    seen_sigs = set()
    for r in raw_routes:
        sig = (round(r["distance"] / 1000), round(r["duration"] / 120))
        if sig not in seen_sigs:
            seen_sigs.add(sig)
            unique_routes.append(r)

    # Guarantee 3 route options using perpendicular midpoint detours if needed
    if len(unique_routes) < 3:
        mid_lat = (origin["lat"] + destination["lat"]) / 2
        mid_lon = (origin["lon"] + destination["lon"]) / 2
        dlat = destination["lat"] - origin["lat"]
        dlon = destination["lon"] - origin["lon"]
        norm = math.hypot(dlat, dlon) or 1.0
        perp_lat, perp_lon = -dlon / norm, dlat / norm
        offset_scale = max(0.35, min(2.0, norm * 0.14))

        for sign in (1.0, -1.0, 1.8, -1.8):
            if len(unique_routes) >= 3:
                break
            via = (mid_lat + perp_lat * offset_scale * sign, mid_lon + perp_lon * offset_scale * sign)
            detours = _call_osrm(
                [(origin["lat"], origin["lon"]), via, (destination["lat"], destination["lon"])],
                alternatives=1,
            )
            for r in detours:
                sig = (round(r["distance"] / 1000), round(r["duration"] / 120))
                if sig not in seen_sigs:
                    seen_sigs.add(sig)
                    unique_routes.append(r)
                    break

    if not unique_routes:
        raise ValueError("No drivable routes found between the selected locations.")

    formatted = []
    for idx, r in enumerate(unique_routes[:3]):
        # GeoJSON coordinates are [lon, lat]; convert to [lat, lon] for Leaflet
        latlngs = [[lat, lon] for lon, lat in r["geometry"]["coordinates"]]
        formatted.append({
            "id": f"route-{idx + 1}",
            "name": f"Route {idx + 1}",
            "distance_miles": r["distance"] / METERS_PER_MILE,
            "duration_minutes": r["duration"] / 60.0,
            "coordinates": latlngs,
        })

    cache.set(cache_key, formatted, timeout=1800)
    return formatted


def sample_checkpoints(
    coordinates: list[list[float]],
    total_miles: float,
    total_minutes: float,
    interval_miles: int,
    departure_dt: datetime,
) -> list[dict]:
    """
    Sample checkpoints along a [lat, lon] polyline every `interval_miles`,
    computing interpolated coordinates and truck ETA at each checkpoint.
    """
    if not coordinates:
        return []

    checkpoints = [{
        "index": 0,
        "mile_marker": 0.0,
        "lat": coordinates[0][0],
        "lon": coordinates[0][1],
        "eta": departure_dt,
    }]

    next_target = float(interval_miles)
    cum_miles = 0.0

    for i in range(1, len(coordinates)):
        lat1, lon1 = coordinates[i - 1]
        lat2, lon2 = coordinates[i]
        seg_miles = haversine_miles(lat1, lon1, lat2, lon2)
        if seg_miles <= 0:
            continue

        while cum_miles + seg_miles >= next_target and next_target <= total_miles:
            ratio = (next_target - cum_miles) / seg_miles
            cp_lat = lat1 + (lat2 - lat1) * ratio
            cp_lon = lon1 + (lon2 - lon1) * ratio
            eta_minutes = (next_target / total_miles) * total_minutes if total_miles > 0 else 0.0
            checkpoints.append({
                "index": len(checkpoints),
                "mile_marker": round(next_target, 1),
                "lat": round(cp_lat, 5),
                "lon": round(cp_lon, 5),
                "eta": departure_dt + timedelta(minutes=eta_minutes),
            })
            next_target += interval_miles

        cum_miles += seg_miles

    return checkpoints


def fetch_hourly_weather_batch(points: list[tuple[float, float]]) -> list[dict]:
    """
    Fetch 72-hour hourly weather forecasts for a list of (lat, lon) points
    using Open-Meteo's multi-coordinate batch endpoint and Django cache.
    """
    results: list[dict | None] = [None] * len(points)
    uncached_indices: list[int] = []

    for idx, (lat, lon) in enumerate(points):
        key = f"wx:{lat:.2f},{lon:.2f}"
        cached = cache.get(key)
        if cached is not None:
            results[idx] = cached
        else:
            uncached_indices.append(idx)

    # Fetch uncached points in batches of 40
    batch_size = 40
    for start in range(0, len(uncached_indices), batch_size):
        batch_idxs = uncached_indices[start : start + batch_size]
        lats = ",".join(f"{points[i][0]:.3f}" for i in batch_idxs)
        lons = ",".join(f"{points[i][1]:.3f}" for i in batch_idxs)

        resp = requests.get(
            WEATHER_URL,
            params={
                "latitude": lats,
                "longitude": lons,
                "hourly": "wind_speed_10m,rain,snowfall,temperature_2m",
                "wind_speed_unit": "mph",
                "precipitation_unit": "inch",
                "forecast_days": 3,
                "timezone": "UTC",
            },
            timeout=HTTP_TIMEOUT,
        )
        resp.raise_for_status()
        payload = resp.json()
        # Open-Meteo returns a dict for 1 location, or a list of dicts for >1 locations
        entries = payload if isinstance(payload, list) else [payload]

        for idx, entry in zip(batch_idxs, entries):
            hourly = entry.get("hourly", {})
            lat, lon = points[idx]
            cache.set(f"wx:{lat:.2f},{lon:.2f}", hourly, timeout=900)
            results[idx] = hourly

    return [r or {} for r in results]


def _weather_at_time(hourly: dict, target_dt: datetime) -> dict:
    """Extract weather values from an Open-Meteo hourly dict at the closest UTC hour."""
    times = hourly.get("time", [])
    if not times:
        return {"wind_mph": 0.0, "rain_in_hr": 0.0, "snow_in_hr": 0.0, "temp_f": None}

    target_utc = target_dt.astimezone(timezone.utc).replace(tzinfo=None)
    # Open-Meteo times are ISO strings like "2026-12-06T16:00"
    first_dt = datetime.fromisoformat(times[0])
    hour_idx = int(round((target_utc - first_dt).total_seconds() / 3600.0))
    hour_idx = max(0, min(len(times) - 1, hour_idx))

    wind = float((hourly.get("wind_speed_10m") or [0])[hour_idx] or 0.0)
    rain = float((hourly.get("rain") or [0])[hour_idx] or 0.0)
    # Open-Meteo reports snowfall in cm even when precipitation_unit=inch
    snow_cm = float((hourly.get("snowfall") or [0])[hour_idx] or 0.0)
    snow_in = snow_cm * CM_TO_INCHES
    temp_c = (hourly.get("temperature_2m") or [None])[hour_idx]
    temp_f = round((temp_c * 9 / 5) + 32, 1) if temp_c is not None else None

    return {
        "wind_mph": round(wind, 1),
        "rain_in_hr": round(rain, 2),
        "snow_in_hr": round(snow_in, 2),
        "temp_f": temp_f,
    }


def build_corridor_heatmap(
    routes: list[dict],
    load_weight_lb: float,
    departure_dt: datetime,
) -> dict:
    """
    Build a 0-48 hour corridor weather heatmap dataset across all routes
    so the frontend forecast slider scrubs smoothly at 60fps with zero API calls.
    """
    corridor_points: list[tuple[float, float]] = []
    seen = set()

    for r in routes:
        coords = r["coordinates"]
        step = max(1, len(coords) // 12)
        for i in range(0, len(coords), step):
            lat, lon = round(coords[i][0], 2), round(coords[i][1], 2)
            if (lat, lon) not in seen:
                seen.add((lat, lon))
                corridor_points.append((lat, lon))

    weather_list = fetch_hourly_weather_batch(corridor_points)

    frames = []
    for hour_offset in range(49):
        frame_dt = departure_dt + timedelta(hours=hour_offset)
        points_data = []
        for (lat, lon), hourly in zip(corridor_points, weather_list):
            wx = _weather_at_time(hourly, frame_dt)
            risk = evaluate_checkpoint_risk(
                wx["wind_mph"], wx["rain_in_hr"], wx["snow_in_hr"], load_weight_lb
            )
            # Intensity 0.2 (Low) -> 1.0 (No Travel) for smooth heatmap rendering
            intensity = round(0.2 + (risk["risk_score"] / 4.0) * 0.8, 2)
            points_data.append([
                lat,
                lon,
                intensity,
                risk["risk_score"],
                wx["wind_mph"],
                wx["rain_in_hr"],
                wx["snow_in_hr"],
            ])
        frames.append({
            "hour": hour_offset,
            "timestamp": frame_dt.isoformat(),
            "points": points_data,
        })

    return {
        "legend": ["lat", "lon", "intensity", "risk_score", "wind_mph", "rain_in_hr", "snow_in_hr"],
        "frames": frames,
    }
