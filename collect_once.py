import csv
import io
import zipfile
from datetime import datetime, timezone
from pathlib import Path
import requests
from google.transit import gtfs_realtime_pb2

REALTIME_URL = "https://api.data.gov.my/gtfs-realtime/vehicle-position/prasarana?category=rapid-bus-kl"
STATIC_URL = "https://api.data.gov.my/gtfs-static/prasarana?category=rapid-bus-kl"

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
POSITIONS_DIR = DATA_DIR / "positions"
STATIC_DIR = DATA_DIR / "static"

POSITIONS_DIR.mkdir(parents=True, exist_ok=True)
STATIC_DIR.mkdir(parents=True, exist_ok=True)

COLUMNS = ["collected_at_utc","feed_timestamp","vehicle_timestamp","entity_id","vehicle_id","trip_id","route_id","latitude","longitude","speed_mps","bearing"]
session = requests.Session()

def download_static_feed():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    output_file = STATIC_DIR / f"gtfs_static_{today}.zip"
    if output_file.exists(): return
    r = session.get(STATIC_URL, timeout=60)
    r.raise_for_status()
    if not zipfile.is_zipfile(io.BytesIO(r.content)): return
    output_file.write_bytes(r.content)
    print(f"Static saved: {output_file.name}")

def collect_positions():
    r = session.get(REALTIME_URL, timeout=30)
    r.raise_for_status()
    feed = gtfs_realtime_pb2.FeedMessage()
    feed.ParseFromString(r.content)
    now = datetime.now(timezone.utc)
    collected_at = now.isoformat()
    output_file = POSITIONS_DIR / f"positions_{now:%Y-%m-%d}.csv"
    feed_timestamp = feed.header.timestamp if feed.header.HasField("timestamp") else ""
    rows = []
    for entity in feed.entity:
        if not entity.HasField("vehicle"): continue
        v = entity.vehicle
        if not v.HasField("position"): continue
        p = v.position
        if not (p.HasField("latitude") and p.HasField("longitude")): continue
        rows.append({
            "collected_at_utc": collected_at, "feed_timestamp": feed_timestamp,
            "vehicle_timestamp": v.timestamp if v.HasField("timestamp") else "",
            "entity_id": entity.id, "vehicle_id": v.vehicle.id if v.HasField("vehicle") else "",
            "trip_id": v.trip.trip_id if v.HasField("trip") else "",
            "route_id": v.trip.route_id if v.HasField("trip") else "",
            "latitude": p.latitude, "longitude": p.longitude,
            "speed_mps": p.speed if p.HasField("speed") else "",
            "bearing": p.bearing if p.HasField("bearing") else "",
        })
    is_new = not output_file.exists() or output_file.stat().st_size == 0
    with output_file.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        if is_new: w.writeheader()
        w.writerows(rows)
    print(f"{collected_at} | Saved {len(rows)} positions to {output_file.name}")

try: download_static_feed()
except Exception as e: print(f"Static error: {e}")
try: collect_positions()
except Exception as e: print(f"Realtime error: {e}")