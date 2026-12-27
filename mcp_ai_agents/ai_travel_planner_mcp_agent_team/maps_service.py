"""Server-side Google Maps research for Trip Studio.

Places API (New) supplies place details and photo resource names. Routes API
supplies road distance and duration. Photo bytes are fetched on the server so
the API key is never embedded in browser-facing image URLs.

Important: Google Routes does not provide a taxi quote for DRIVE routes.
The legacy fare helper remains available for callers that explicitly want an
editable estimate, but the live dashboard does not present it as an exact fare.
An exact fare must come from a taxi provider or be entered from its quote.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlencode

import requests


PLACES_BASE = "https://places.googleapis.com/v1"
ROUTES_URL = "https://routes.googleapis.com/directions/v2:computeRoutes"
REQUEST_TIMEOUT = 25


class MapsAPIError(RuntimeError):
    """A safe, user-readable Google Maps API error."""


def _request_json(
    method: str,
    url: str,
    api_key: str,
    field_mask: str | None = None,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    headers = {
        "X-Goog-Api-Key": api_key,
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    if field_mask:
        headers["X-Goog-FieldMask"] = field_mask
    try:
        response = requests.request(
            method,
            url,
            headers=headers,
            json=payload,
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()
    except requests.HTTPError as exc:
        # Google often puts the useful PERMISSION_DENIED / API-key message in
        # the HTTP error body. Preserve that safe detail instead of hiding it
        # behind a generic network error, and never echo the key itself.
        response = exc.response
        status = response.status_code if response is not None else "unknown"
        detail = ""
        if response is not None:
            try:
                error_data = response.json()
                error = error_data.get("error", {}) if isinstance(error_data, dict) else {}
                detail = str(error.get("message", "") if isinstance(error, dict) else error)
            except (ValueError, AttributeError):
                detail = ""
        detail = detail or str(exc) or "Google Maps rejected the request."
        detail = detail.replace(api_key, "[redacted]")
        raise MapsAPIError(f"Google Maps API error (HTTP {status}): {detail}") from exc
    except requests.RequestException as exc:
        if isinstance(exc, requests.exceptions.SSLError):
            raise MapsAPIError(
                "Google Maps could not be reached from the app server because the TLS connection was closed. "
                "This preview sandbox blocks outbound access to Google API hosts. Run Trip Studio on your "
                "computer or another network with Google access, then retry. Your API key and billing have "
                "not been validated yet."
            ) from exc
        if isinstance(exc, (requests.exceptions.ConnectionError, requests.exceptions.Timeout)):
            raise MapsAPIError(
                "Google Maps could not be reached from the app server (network error). Check the server's "
                "outbound internet/proxy access. This is a connectivity error, not an API-key or billing "
                "response; those settings have not been validated yet."
            ) from exc
        status = exc.response.status_code if exc.response is not None else "network error"
        raise MapsAPIError(
            f"Google Maps request failed (HTTP {status}). Check the app server's network connection and try again."
        ) from exc
    except ValueError as exc:
        raise MapsAPIError("Google Maps returned an invalid response. Please try again.") from exc

    if not isinstance(data, dict):
        raise MapsAPIError("Google Maps returned an unexpected response.")
    if data.get("error"):
        error = data["error"]
        detail = str(error.get("message", "") if isinstance(error, dict) else error).replace(api_key, "[redacted]")
        raise MapsAPIError(detail or "Google Maps rejected the request. Check the API configuration.")
    return data


def _place_maps_url(name: str, address: str, place_id: str = "") -> str:
    query = f"place_id:{place_id}" if place_id else (address or name)
    return "https://www.google.com/maps/search/?" + urlencode({"api": "1", "query": query})


def _normalise_place(raw: dict[str, Any]) -> dict[str, Any]:
    resource = raw.get("name") or ""
    if not resource and raw.get("id"):
        resource = f"places/{raw['id']}"
    place_id = resource.rsplit("/", 1)[-1] if resource else str(raw.get("id", ""))
    display_name = raw.get("displayName") or {}
    if isinstance(display_name, dict):
        name = display_name.get("text", "")
    else:
        name = str(display_name)
    name = name or raw.get("name") or "Unnamed place"
    location = raw.get("location") or {}
    photos = []
    for photo in raw.get("photos") or []:
        attribution = photo.get("authorAttribution") or {}
        photos.append(
            {
                "resource": photo.get("name", ""),
                "attribution": {
                    "text": attribution.get("displayName", ""),
                    "uri": attribution.get("uri", ""),
                },
            }
        )
    opening_hours = raw.get("regularOpeningHours") or {}
    address = raw.get("formattedAddress") or ""
    return {
        "id": place_id,
        "resource": resource,
        "name": name,
        "address": address,
        "latitude": location.get("latitude"),
        "longitude": location.get("longitude"),
        "rating": raw.get("rating"),
        "review_count": raw.get("userRatingCount"),
        "price_level": raw.get("priceLevel"),
        "types": raw.get("types") or [],
        "maps_url": raw.get("googleMapsUri") or _place_maps_url(name, address, place_id),
        "photos": photos,
        "opening_hours": opening_hours.get("weekdayDescriptions") or [],
        "open_now": opening_hours.get("openNow"),
        "phone": raw.get("internationalPhoneNumber") or "",
        "website": raw.get("websiteUri") or "",
    }


def search_places(api_key: str, query: str, limit: int = 5) -> list[dict[str, Any]]:
    """Search Google Places and return normalized, exact place records."""
    if not query.strip():
        raise MapsAPIError("Enter a place name or address.")
    field_mask = (
        "places.name,places.id,places.displayName,places.formattedAddress,places.location,"
        "places.rating,places.userRatingCount,places.priceLevel,places.photos,"
        "places.types,places.googleMapsUri"
    )
    data = _request_json(
        "POST",
        f"{PLACES_BASE}:searchText",
        api_key,
        field_mask,
        {"query": query.strip(), "pageSize": max(1, min(int(limit), 10)), "languageCode": "en"},
    )
    return [_normalise_place(item) for item in data.get("places") or []]


def get_place_details(api_key: str, place: dict[str, Any]) -> dict[str, Any]:
    """Fetch richer details for a place returned by Text Search."""
    resource = place.get("resource") or f"places/{place.get('id', '')}"
    if not resource or resource == "places/":
        raise MapsAPIError("This place does not have a valid Google place ID.")
    field_mask = (
        "name,id,displayName,formattedAddress,location,rating,userRatingCount,priceLevel,"
        "photos,types,googleMapsUri,regularOpeningHours,internationalPhoneNumber,websiteUri"
    )
    data = _request_json("GET", f"{PLACES_BASE}/{resource}", api_key, field_mask)
    return _normalise_place(data)


def get_place_photo(api_key: str, place: dict[str, Any]) -> tuple[bytes | None, dict[str, str] | None]:
    """Fetch a place photo on the server and return its required attribution."""
    photos = place.get("photos") or []
    if not photos or not photos[0].get("resource"):
        return None, None
    photo = photos[0]
    try:
        response = requests.get(
            f"{PLACES_BASE}/{photo['resource']}/media",
            headers={"X-Goog-Api-Key": api_key},
            params={"maxWidthPx": 900, "maxHeightPx": 600},
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        status = exc.response.status_code if exc.response is not None else "network error"
        raise MapsAPIError(f"The place photo could not be loaded (HTTP {status}).") from exc
    return response.content, photo.get("attribution")


def get_static_map(api_key: str, place: dict[str, Any]) -> bytes | None:
    """Fetch an optional Google Static Maps image with a place marker."""
    if place.get("latitude") is None or place.get("longitude") is None:
        return None
    latitude = place["latitude"]
    longitude = place["longitude"]
    try:
        response = requests.get(
            "https://maps.googleapis.com/maps/api/staticmap",
            params={
                "center": f"{latitude},{longitude}",
                "zoom": 15,
                "size": "640x320",
                "scale": 1,
                "maptype": "roadmap",
                "markers": f"color:red|{latitude},{longitude}",
                "key": api_key,
            },
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        status = exc.response.status_code if exc.response is not None else "network error"
        raise MapsAPIError(f"The Google map image could not be loaded (HTTP {status}).") from exc
    return response.content


def _location(value: Any) -> dict[str, Any]:
    """Build a Routes API Waypoint.

    Routes uses mutually exclusive waypoint fields: ``location.latLng`` for
    coordinates, but top-level ``placeId`` or ``address`` for those alternatives.
    Putting an address inside ``location`` is invalid and can produce a failed
    or ambiguous route.
    """
    if isinstance(value, dict):
        # Accept an already-formed waypoint without leaking Places-only fields
        # into the request.
        if "location" in value:
            nested = value["location"]
            if isinstance(nested, dict) and "latLng" not in nested:
                if nested.get("placeId"):
                    return {"placeId": str(nested["placeId"])}
                if nested.get("address"):
                    return {"address": str(nested["address"])}
            return {"location": nested}
        if value.get("placeId"):
            return {"placeId": str(value["placeId"])}
        if value.get("address") and not value.get("id"):
            return {"address": str(value["address"])}
        if "latLng" in value:
            return {"location": {"latLng": value["latLng"]}}
        if "latitude" in value or "longitude" in value:
            if value.get("latitude") is None or value.get("longitude") is None:
                raise MapsAPIError("A place is missing one of its coordinates. Search for it again.")
            return {
                "location": {
                    "latLng": {
                        "latitude": float(value["latitude"]),
                        "longitude": float(value["longitude"]),
                    }
                }
            }
        if value.get("id"):
            # A normalized Places record can be routed by its stable ID even
            # when it also has a display address.
            return {"placeId": str(value["id"])}
        if value.get("address"):
            return {"address": str(value["address"])}
        return value
    text = str(value or "").strip()
    coordinate = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)", text)
    if coordinate:
        return {"location": {"latLng": {"latitude": float(coordinate.group(1)), "longitude": float(coordinate.group(2))}}}
    return {"address": text}


def _route_location(value: Any) -> dict[str, Any]:
    """Convert a normalized place, coordinate, address, or Routes waypoint."""
    return _location(value)


def _place_text(place: Any) -> str:
    if isinstance(place, dict):
        location = place.get("location") or {}
        lat_lng = location.get("latLng") or {} if isinstance(location, dict) else {}
        latitude = place.get("latitude", lat_lng.get("latitude"))
        longitude = place.get("longitude", lat_lng.get("longitude"))
        return str(
            place.get("address")
            or place.get("name")
            or place.get("placeId")
            or (
                f"{latitude},{longitude}"
                if latitude is not None and longitude is not None
                else ""
            )
        )
    return str(place or "").strip()


def _duration_seconds(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    match = re.fullmatch(r"([\d.]+)s", str(value or "0s"))
    return float(match.group(1)) if match else 0.0


def _directions_url(origin: str, destination: str) -> str:
    return "https://www.google.com/maps/dir/?" + urlencode(
        {"api": "1", "origin": origin, "destination": destination, "travelmode": "driving"}
    )


def compute_route(api_key: str, origin: str | dict[str, Any], place: dict[str, Any]) -> dict[str, Any]:
    """Compute a driving route with Google Routes API.

    ``origin`` may be an address/coordinate string or a normalized place. When
    it is a place, its coordinates are sent to Routes instead of a fuzzy text
    match. The returned distance and duration describe the actual route Google
    returned; neither value is a taxi-price quote.
    """
    origin_text = _place_text(origin)
    if not origin_text:
        raise MapsAPIError("Enter a pickup point or select an origin place to calculate a route.")
    destination = _route_location(place)
    destination_text = _place_text(place)
    if not destination_text:
        raise MapsAPIError("The selected place has no address or coordinates for routing.")
    payload = {
        "origin": _route_location(origin),
        "destination": destination,
        "travelMode": "DRIVE",
        # Distance is exact for the returned route; duration is route-based and
        # can still change with traffic, incidents, and pickup/drop-off points.
        "routingPreference": "TRAFFIC_UNAWARE",
        "languageCode": "en",
        "units": "METRIC",
    }
    data = _request_json(
        "POST",
        ROUTES_URL,
        api_key,
        "routes.distanceMeters,routes.duration,routes.legs,routes.polyline",
        payload,
    )
    routes = data.get("routes") or []
    if not routes:
        raise MapsAPIError("Google Maps could not find a driving route for these locations.")
    route = routes[0]
    if route.get("distanceMeters") is None or route.get("duration") is None:
        raise MapsAPIError("Google Routes returned an incomplete route without distance or duration. Please try again.")
    distance_m = float(route["distanceMeters"])
    duration_s = _duration_seconds(route["duration"])
    steps = []
    for leg in route.get("legs") or []:
        for step in leg.get("steps") or []:
            instruction = step.get("navigationInstruction") or step.get("description") or ""
            if isinstance(instruction, dict):
                instruction = instruction.get("instructions") or instruction.get("text") or instruction.get("maneuver") or ""
            steps.append(
                {
                    "instruction": str(instruction),
                    "distance_km": round(float(step.get("distanceMeters") or 0) / 1000, 2),
                    "duration_min": round(_duration_seconds(step.get("duration")) / 60, 1),
                }
            )
    return {
        "distance_m": int(distance_m),
        "distance_km": round(distance_m / 1000, 2),
        "duration_s": duration_s,
        "duration_min": round(duration_s / 60, 1),
        "steps": steps,
        "polyline": (route.get("polyline") or {}).get("encodedPolyline", ""),
        "origin": origin_text,
        "destination": destination_text,
        "maps_url": _directions_url(origin_text, destination_text),
        "source": "Google Routes",
    }


def compute_route_legs(
    api_key: str,
    origin: str | dict[str, Any],
    stops: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute exact Routes API legs through an ordered list of real places."""
    if not stops:
        raise MapsAPIError("Add at least one real place to build a live route.")
    current: str | dict[str, Any] = origin
    legs: list[dict[str, Any]] = []
    for stop in stops:
        route = compute_route(api_key, current, stop)
        legs.append(
            {
                "origin": route["origin"],
                "destination": route["destination"],
                "route": route,
            }
        )
        # Use the selected place's coordinates for the next leg, avoiding a
        # second ambiguous text search for the same stop.
        current = stop
    return {
        "origin": _place_text(origin),
        "stops": stops,
        "legs": legs,
        "total_distance_m": sum(leg["route"]["distance_m"] for leg in legs),
        "total_duration_s": sum(leg["route"]["duration_s"] for leg in legs),
        "source": "Google Places + Google Routes",
    }


def estimate_taxi_fare(
    distance_km: float,
    duration_min: float = 0,
    base_fare: float = 50,
    per_km: float = 18,
    per_minute: float = 2,
    waiting_minutes: float = 0,
    tolls: float = 0,
    surge_multiplier: float = 1.0,
) -> dict[str, Any]:
    """Calculate an editable INR estimate, never a guaranteed taxi quote."""
    distance_charge = max(0, float(distance_km)) * max(0, float(per_km))
    time_charge = max(0, float(duration_min)) * max(0, float(per_minute))
    waiting_charge = max(0, float(waiting_minutes)) * max(0, float(per_minute))
    subtotal = max(0, float(base_fare)) + distance_charge + time_charge + waiting_charge + max(0, float(tolls))
    multiplier = max(0.1, float(surge_multiplier))
    return {
        "currency": "INR",
        "base_fare": round(float(base_fare), 2),
        "distance_charge": round(distance_charge, 2),
        "time_charge": round(time_charge, 2),
        "waiting_charge": round(waiting_charge, 2),
        "tolls": round(float(tolls), 2),
        "surge_multiplier": multiplier,
        "total": round(subtotal * multiplier, 2),
        "is_estimate": True,
    }


def research_place(
    api_key: str,
    query: str,
    origin: str | dict[str, Any] | None = None,
    fare_rates: dict[str, float] | None = None,
    place_id: str | None = None,
    candidate_pool: list[dict[str, Any]] | None = None,
    fare_quote: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Fetch a selected real place, its photo, and an optional exact route.

    ``place_id`` and ``candidate_pool`` let the UI ask the traveler to choose
    among Google's matches instead of silently treating the first result as
    exact. ``fare_rates`` is retained only for backward-compatible callers that
    explicitly request the legacy estimate. The dashboard passes no rates and
    uses ``fare_quote`` only for a quote entered from a taxi app.
    """
    candidates = candidate_pool if candidate_pool is not None else search_places(api_key, query)
    if not candidates:
        raise MapsAPIError("No matching places were found. Try a more specific place name or address.")
    if place_id:
        wanted_id = place_id.rsplit("/", 1)[-1]
        matches = [item for item in candidates if str(item.get("id", "")).rsplit("/", 1)[-1] == wanted_id]
        if not matches:
            raise MapsAPIError("The selected place is no longer in the search results. Search again and choose it again.")
        place = matches[0]
    else:
        place = candidates[0]
    warnings: list[str] = []
    try:
        details = get_place_details(api_key, place)
        if not details.get("photos") and place.get("photos"):
            details["photos"] = place["photos"]
        place = details
    except MapsAPIError as exc:
        warnings.append(f"Detailed place information: {exc}")

    photo_bytes = None
    photo_attribution = None
    if place.get("photos"):
        try:
            photo_bytes, photo_attribution = get_place_photo(api_key, place)
        except MapsAPIError as exc:
            warnings.append(str(exc))

    map_bytes = None
    if place.get("latitude") is not None and place.get("longitude") is not None:
        try:
            map_bytes = get_static_map(api_key, place)
        except MapsAPIError as exc:
            warnings.append(str(exc))

    route = None
    fare = None
    route_error = None
    origin_text = _place_text(origin) if origin is not None else ""
    if origin_text:
        try:
            route = compute_route(api_key, origin, place)
            # Do not calculate a fare implicitly. This branch exists only for
            # older API consumers that explicitly supplied fare_rates.
            if fare_rates is not None:
                fare = estimate_taxi_fare(
                    route["distance_km"],
                    route["duration_min"],
                    **fare_rates,
                )
        except MapsAPIError as exc:
            route_error = str(exc)

    return {
        "query": query,
        "place": place,
        "candidates": [item for item in candidates if item.get("id") != place.get("id")],
        "photo_bytes": photo_bytes,
        "photo_attribution": photo_attribution,
        "map_bytes": map_bytes,
        "route": route,
        "fare": fare,
        "fare_quote": fare_quote,
        "route_error": route_error,
        "warnings": warnings,
        "selected_place_id": place.get("id"),
    }
