import sqlite3
import logging
import time
from pathlib import Path
from fastapi import FastAPI, Query, Request, Body
from fastapi.responses import FileResponse, StreamingResponse
from prometheus_fastapi_instrumentator import Instrumentator
from event_bus import event_bus

app = FastAPI(title="Race Logs Dashboard")
DB_PATH = Path(__file__).parent / "race_logs.db"
STATIC_DIR = Path(__file__).parent / "static"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("nascar_metric")

Instrumentator().instrument(app).expose(app, endpoint="/metrics")


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def calculate_custom_metrics(row_dict: dict) -> dict:
    # Safely extract existing stats with 0 fallbacks if NULL
    start_pos = row_dict.get("start_pos") or 0
    finish_pos = row_dict.get("finish_pos") or 0
    avg_pos = row_dict.get("avg_pos") or 0.0
    gfp_pm = row_dict.get("gfp_plus_minus") or 0
    pct_t15 = row_dict.get("pct_t15_laps") or 0.0
    pct_led = row_dict.get("pct_laps_led") or 0.0
    fastest_laps = row_dict.get("fastest_laps") or 0
    laps = row_dict.get("laps") or 0

    if start_pos > 0 and finish_pos > 0:
        pos_diff = start_pos - finish_pos
    else:
        pos_diff = None

    # What I believe to be a superior statistic
    if avg_pos > 0 and laps > 0:
        base_running_score = max(0.0, (41.0 - avg_pos) * 2.0)
        speed_bonus = (pct_t15 * 0.25) + (pct_led * 0.40) + (fastest_laps * 0.35)
        passing_bonus = gfp_pm * 0.30
        custom_rating = round(base_running_score + speed_bonus + passing_bonus, 2)
    else:
        custom_rating = None

    row_dict["pos_diff"] = pos_diff
    row_dict["custom_rating"] = custom_rating
    return row_dict

def on_race_data_updated(event: dict) -> None:
    logger.info("Event consumed: %s | payload=%s", event["event_type"], event["payload"])
    # If you cache query results in memory, clear/refresh that cache here


event_bus.subscribe_handler("race_data.updated", on_race_data_updated)


@app.get("/")
def serve_frontend():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/filters")
def get_filter_options():
    conn = get_db_connection()
    drivers = conn.execute(
        "SELECT DISTINCT driver_name FROM race_logs ORDER BY driver_name"
    ).fetchall()
    tracks = conn.execute(
        "SELECT DISTINCT track FROM race_logs WHERE track IS NOT NULL ORDER BY track"
    ).fetchall()
    conn.close()

    driver_list = []
    for row in drivers:
        driver_list.append(row["driver_name"])

    track_list = []
    for row in tracks:
        track_list.append(row["track"])

    return {"drivers": driver_list, "tracks": track_list}


@app.get("/api/logs")
def get_race_logs(
    driver: str | None = Query(default=None),
    track: str | None = Query(default=None),
):
    conn = get_db_connection()
    query = "SELECT * FROM race_logs WHERE 1=1"
    params = []

    if driver:
        query += " AND driver_name = ?"
        params.append(driver)
    if track:
        query += " AND track = ?"
        params.append(track)

    query += " ORDER BY race_date DESC, finish_pos ASC"
    rows = conn.execute(query, params).fetchall()
    conn.close()

    results = []
    for row in rows:
        enriched_row = calculate_custom_metrics(dict(row))
        results.append(enriched_row)

    return {"count": len(results), "logs": results}

@app.middleware("http")
async def log_request_telemetry(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - start) * 1000, 2)
    logger.info(
        "method=%s path=%s status=%s duration_ms=%s",
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
    )
    return response


@app.get("/health")
def health_check():
    return {"status": "ok"}

@app.post("/api/events")
async def publish_event(body: dict = Body(...)):
    event_type = body.get("event_type", "race_data.updated")
    payload = body.get("payload", {})
    event = await event_bus.publish(event_type, payload)
    return {"published": True, "event": event}


@app.get("/api/events/stream")
async def stream_events():
    return StreamingResponse(event_bus.stream(), media_type="text/event-stream")


@app.get("/api/events/recent")
def recent_events():
    return {"events": event_bus.event_history}