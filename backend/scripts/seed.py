"""Load stops and bus routes from backend/data into the database.

Run from the backend folder, with the venv active:
    python -m scripts.seed          # straight-line distances (fast, works offline)
    python -m scripts.seed --osrm   # real road distances from OSRM (slower, needs internet)

Safe to run again: stops are updated by name, and each bus's stop list is rebuilt.
"""
import argparse
import csv
import json
import sys
import time
import urllib.request
from pathlib import Path

from sqlalchemy import select

import src.models  # noqa: F401  (loads every model)
from src.buses.models import Bus, RouteStop
from src.core.database import SessionLocal
from src.core.geo import haversine_km
from src.stops.models import Stop

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
LAT_MIN, LAT_MAX = 23.6, 24.0  # Dhaka area
LNG_MIN, LNG_MAX = 90.2, 90.6


# ---------- 1. Read and check the data files ----------

def load_stops(path: Path) -> tuple[dict, list[str]]:
    """Read stops.csv. Returns {name_en: stop data} and a list of problems."""
    stops, errors = {}, []
    with path.open(encoding="utf-8-sig", newline="") as f:  # utf-8-sig also handles Excel files
        for line_no, row in enumerate(csv.DictReader(f), start=2):
            name = (row.get("name_en") or "").strip()
            if not name:
                errors.append(f"stops.csv line {line_no}: name_en is empty")
                continue
            if name in stops:
                errors.append(f"stops.csv line {line_no}: '{name}' is listed twice")
                continue
            try:
                lat = float(row["latitude"])
                lng = float(row["longitude"])
            except (KeyError, TypeError, ValueError):
                errors.append(f"stops.csv line {line_no}: '{name}' has a missing or invalid latitude/longitude")
                continue
            if not (LAT_MIN <= lat <= LAT_MAX and LNG_MIN <= lng <= LNG_MAX):
                errors.append(
                    f"stops.csv line {line_no}: '{name}' ({lat}, {lng}) is outside Dhaka - swapped latitude/longitude?"
                )
                continue
            stops[name] = {
                "name_en": name,
                "name_bn": (row.get("name_bn") or "").strip() or None,
                "latitude": lat,
                "longitude": lng,
                "area": (row.get("area") or "").strip() or None,
            }
    return stops, errors


def load_routes(path: Path, stop_names: set[str]) -> tuple[list, list[str]]:
    """Read routes.json. Returns the list of buses and a list of problems."""
    errors = []
    with path.open(encoding="utf-8") as f:
        routes = json.load(f)
    for i, route in enumerate(routes, start=1):
        label = f"routes.json bus #{i} ({route.get('name', 'no name')})"
        for key in ("name", "route_label", "stops"):
            if key not in route:
                errors.append(f"{label}: missing '{key}'")
        names = route.get("stops", [])
        if len(names) < 2:
            errors.append(f"{label}: needs at least 2 stops")
        for name in names:
            if name not in stop_names:
                errors.append(f"{label}: stop '{name}' is not in stops.csv (check the spelling)")
    return routes, errors


# ---------- 2. Distances ----------

def road_distance_km(a: dict, b: dict) -> float:
    """Road distance from the free OSRM service (note: OSRM wants lng,lat)."""
    url = (
        "https://router.project-osrm.org/route/v1/driving/"
        f"{a['longitude']},{a['latitude']};{b['longitude']},{b['latitude']}?overview=false"
    )
    request = urllib.request.Request(url, headers={"User-Agent": "dhaka-bus-route-finder (student project)"})
    with urllib.request.urlopen(request, timeout=10) as response:
        data = json.load(response)
    return data["routes"][0]["distance"] / 1000


def distance_km(a: dict, b: dict, use_osrm: bool) -> float:
    if use_osrm:
        try:
            km = road_distance_km(a, b)
            time.sleep(1)  # be polite to the free service
            return km
        except Exception as exc:  # network error, bad answer...
            print(f"  ! OSRM failed for {a['name_en']} -> {b['name_en']} ({exc}); using straight-line distance")
    return haversine_km(a["latitude"], a["longitude"], b["latitude"], b["longitude"])


# ---------- 3. Save to the database ----------

def seed(stops: dict, routes: list, use_osrm: bool) -> None:
    db = SessionLocal()
    try:
        # Stops: update if the name exists, otherwise insert
        stop_ids = {}
        for data in stops.values():
            stop = db.scalar(select(Stop).where(Stop.name_en == data["name_en"]))
            if stop is None:
                stop = Stop(**data)
                db.add(stop)
            else:
                for key, value in data.items():
                    setattr(stop, key, value)
            db.flush()  # gives the new stop its id
            stop_ids[data["name_en"]] = stop.id
        print(f"  [OK] {len(stop_ids)} stops saved")

        # Buses: find or create, then rebuild the ordered stop list
        cache = {}  # the same pair of stops is only measured once
        for route in routes:
            bus = db.scalar(select(Bus).where(Bus.name == route["name"], Bus.route_label == route["route_label"]))
            if bus is None:
                bus = Bus(name=route["name"], route_label=route["route_label"])
                db.add(bus)
            bus.is_bidirectional = route.get("is_bidirectional", True)
            bus.transport_type = route.get("transport_type", "bus")
            bus.route_stops.clear()
            db.flush()  # removes the old stop list before adding the new one

            names = route["stops"]
            total = 0.0
            for seq, name in enumerate(names, start=1):
                dist = None
                if seq < len(names):  # the last stop has no "next" stop
                    pair = (name, names[seq])
                    if pair not in cache:
                        cache[pair] = round(distance_km(stops[name], stops[names[seq]], use_osrm), 3)
                    dist = cache[pair]
                    total += dist
                bus.route_stops.append(RouteStop(stop_id=stop_ids[name], sequence=seq, distance_to_next_km=dist))
            print(f"  [OK] {route['name']} ({route['route_label']}): {len(names)} stops, {total:.1f} km")

        db.commit()
    except Exception:
        db.rollback()  # all or nothing: a failure saves nothing
        raise
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Load stops and routes into the database.")
    parser.add_argument("--osrm", action="store_true", help="use real road distances from OSRM")
    args = parser.parse_args()

    try:
        stops, errors = load_stops(DATA_DIR / "stops.csv")
        routes, route_errors = load_routes(DATA_DIR / "routes.json", set(stops))
    except FileNotFoundError as exc:
        sys.exit(f"File not found: {exc.filename}")
    except json.JSONDecodeError as exc:
        sys.exit(f"routes.json is not valid JSON: line {exc.lineno}, column {exc.colno}: {exc.msg}")

    errors += route_errors
    if errors:
        print("Problems found in the data files. Nothing was saved:")
        for error in errors:
            print("  -", error)
        sys.exit(1)

    used = {name for route in routes for name in route["stops"]}
    for name in sorted(set(stops) - used):
        print(f"  ! Note: stop '{name}' is not used by any bus")

    print(f"Data files OK: {len(stops)} stops, {len(routes)} buses")
    print("Distances:", "OSRM road distances" if args.osrm else "straight-line (Haversine)")
    seed(stops, routes, args.osrm)
    print("Done. Data is in the database.")


if __name__ == "__main__":
    main()