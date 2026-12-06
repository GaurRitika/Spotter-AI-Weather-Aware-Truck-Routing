from datetime import datetime, timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .risk import evaluate_checkpoint_risk, route_rank_key, summarize_route_risk
from .services import (
    _weather_at_time,
    build_corridor_heatmap,
    fetch_hourly_weather_batch,
    fetch_three_routes,
    geocode_suggestions,
    resolve_location,
    sample_checkpoints,
)

ALLOWED_INTERVALS = {10, 25, 50}


@api_view(["GET"])
def health_check(request):
    return Response({"status": "ok"})


@api_view(["GET"])
def geocode_view(request):
    query = request.query_params.get("q", "").strip()
    if len(query) < 2:
        return Response({"results": []})
    try:
        results = geocode_suggestions(query, count=5)
        return Response({"results": results})
    except Exception as exc:
        return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)


@api_view(["POST"])
def analyze_routes(request):
    data = request.data
    origin_text = (data.get("origin") or "").strip()
    dest_text = (data.get("destination") or "").strip()

    if not origin_text or not dest_text:
        return Response(
            {"error": "Both origin and destination are required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        load_weight = float(data.get("load_weight", 35000))
        if load_weight < 0 or load_weight > 200000:
            raise ValueError("Load weight must be between 0 and 200,000 lb.")
    except (TypeError, ValueError) as exc:
        return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    try:
        interval_miles = int(data.get("interval_miles", 25))
        if interval_miles not in ALLOWED_INTERVALS:
            raise ValueError("interval_miles must be 10, 25, or 50.")
    except (TypeError, ValueError) as exc:
        return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    departure_raw = data.get("departure_time")
    if departure_raw:
        try:
            departure_dt = datetime.fromisoformat(departure_raw.replace("Z", "+00:00"))
            if departure_dt.tzinfo is None:
                departure_dt = departure_dt.replace(tzinfo=timezone.utc)
        except ValueError:
            return Response(
                {"error": "Invalid departure_time ISO format."},
                status=status.HTTP_400_BAD_REQUEST,
            )
    else:
        departure_dt = datetime.now(timezone.utc)

    try:
        origin = resolve_location(origin_text)
        destination = resolve_location(dest_text)
        routes = fetch_three_routes(origin, destination)
    except ValueError as exc:
        return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    except Exception as exc:
        return Response(
            {"error": f"Routing service error: {exc}"},
            status=status.HTTP_502_BAD_GATEWAY,
        )

    # Sample checkpoints for all 3 routes and batch-fetch weather in one pass
    all_points: list[tuple[float, float]] = []
    route_checkpoints: list[list[dict]] = []

    for r in routes:
        cps = sample_checkpoints(
            coordinates=r["coordinates"],
            total_miles=r["distance_miles"],
            total_minutes=r["duration_minutes"],
            interval_miles=interval_miles,
            departure_dt=departure_dt,
        )
        route_checkpoints.append(cps)
        all_points.extend((cp["lat"], cp["lon"]) for cp in cps)

    try:
        weather_forecasts = fetch_hourly_weather_batch(all_points)
        heatmap = build_corridor_heatmap(routes, load_weight, departure_dt)
    except Exception as exc:
        return Response(
            {"error": f"Weather service error: {exc}"},
            status=status.HTTP_502_BAD_GATEWAY,
        )

    # Score every checkpoint and summarize each route
    offset = 0
    analyzed_routes = []
    for r, cps in zip(routes, route_checkpoints):
        scored_cps = []
        for cp in cps:
            hourly = weather_forecasts[offset]
            offset += 1
            wx = _weather_at_time(hourly, cp["eta"])
            risk = evaluate_checkpoint_risk(
                wind_mph=wx["wind_mph"],
                rain_in_hr=wx["rain_in_hr"],
                snow_in_hr=wx["snow_in_hr"],
                load_weight_lb=load_weight,
            )
            scored_cps.append({
                "index": cp["index"],
                "mile_marker": cp["mile_marker"],
                "lat": cp["lat"],
                "lon": cp["lon"],
                "eta": cp["eta"].isoformat(),
                **wx,
                **risk,
            })

        summary = summarize_route_risk(
            scored_cps,
            total_distance_miles=r["distance_miles"],
            duration_minutes=r["duration_minutes"],
        )
        analyzed_routes.append({
            "id": r["id"],
            "name": r["name"],
            "coordinates": r["coordinates"],
            "checkpoints": scored_cps,
            "summary": summary,
            "recommended": False,
        })

    # Rank routes: fewest No Travel -> fewest Severe -> fewest High -> lowest avg risk -> shortest time
    analyzed_routes.sort(key=lambda item: route_rank_key(item["summary"]))
    for rank, item in enumerate(analyzed_routes, start=1):
        item["rank"] = rank
        item["recommended"] = rank == 1

    return Response({
        "origin": origin,
        "destination": destination,
        "departure_time": departure_dt.isoformat(),
        "load_weight": load_weight,
        "interval_miles": interval_miles,
        "routes": analyzed_routes,
        "heatmap": heatmap,
    })
