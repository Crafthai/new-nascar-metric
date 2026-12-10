import sqlite3
import time
import requests
import os
from bs4 import BeautifulSoup

filtered_pages = [
    # Atlanta + Daytona
    "https://www.lapraptor.com/drivers/race-log-index?season=2026&series=1&track_type=short&track_type=intermediate&track_type=long&track_type=super_speedway&track_type=road_course&track_type=dirt&track=111&track=105&race_types=regular&race_types=playoff&finish_type=running&finish_type=out&min_date=&max_date=&min_start=1&max_start=40&min_finish=1&max_finish=40",
    # COTA + Phoenix
    "https://www.lapraptor.com/drivers/race-log-index?season=2026&series=1&track_type=short&track_type=intermediate&track_type=long&track_type=super_speedway&track_type=road_course&track_type=dirt&track=214&track=84&race_types=regular&race_types=playoff&finish_type=running&finish_type=out&min_date=&max_date=&min_start=1&max_start=40&min_finish=1&max_finish=40",
    # LV + Darlington
    "https://www.lapraptor.com/drivers/race-log-index?season=2026&series=1&track_type=short&track_type=intermediate&track_type=long&track_type=super_speedway&track_type=road_course&track_type=dirt&track=4&track=42&race_types=regular&race_types=playoff&finish_type=running&finish_type=out&min_date=&max_date=&min_start=1&max_start=40&min_finish=1&max_finish=40",
    # Martinsville + Bristol
    "https://www.lapraptor.com/drivers/race-log-index?season=2026&series=1&track_type=short&track_type=intermediate&track_type=long&track_type=super_speedway&track_type=road_course&track_type=dirt&track=14&track=22&race_types=regular&race_types=playoff&finish_type=running&finish_type=out&min_date=&max_date=&min_start=1&max_start=40&min_finish=1&max_finish=40",
    # Kansas + Talladega
    "https://www.lapraptor.com/drivers/race-log-index?season=2026&series=1&track_type=short&track_type=intermediate&track_type=long&track_type=super_speedway&track_type=road_course&track_type=dirt&track=41&track=82&race_types=regular&race_types=playoff&finish_type=running&finish_type=out&min_date=&max_date=&min_start=1&max_start=40&min_finish=1&max_finish=40",
    # Texas + Charlotte
    "https://www.lapraptor.com/drivers/race-log-index?season=2026&series=1&track_type=short&track_type=intermediate&track_type=long&track_type=super_speedway&track_type=road_course&track_type=dirt&track=162&track=43&race_types=regular&race_types=playoff&finish_type=running&finish_type=out&min_date=&max_date=&min_start=1&max_start=40&min_finish=1&max_finish=40",
    # Watkins Glen + Nashville + Michigan
    "https://www.lapraptor.com/drivers/race-log-index?season=2026&series=1&track_type=short&track_type=intermediate&track_type=long&track_type=super_speedway&track_type=road_course&track_type=dirt&track=133&track=52&track=157&race_types=regular&race_types=playoff&finish_type=running&finish_type=out&min_date=&max_date=&min_start=1&max_start=40&min_finish=1&max_finish=40",
    # Pocono + San Diego + Sonoma + Chicagoland
    "https://www.lapraptor.com/drivers/race-log-index?season=2026&series=1&track_type=short&track_type=intermediate&track_type=long&track_type=super_speedway&track_type=road_course&track_type=dirt&track=39&track=198&track=221&track=99&race_types=regular&race_types=playoff&finish_type=running&finish_type=out&min_date=&max_date=&min_start=1&max_start=40&min_finish=1&max_finish=40",
    # Indy + Iowa + Richmond + North Wilkesboro
    "https://www.lapraptor.com/drivers/race-log-index?season=2026&series=1&track_type=short&track_type=intermediate&track_type=long&track_type=super_speedway&track_type=road_course&track_type=dirt&track=123&track=206&track=177&track=26&race_types=regular&race_types=playoff&finish_type=running&finish_type=out&min_date=&max_date=&min_start=1&max_start=40&min_finish=1&max_finish=40",
    # New Hampshire + WWT + Homestead
    "https://www.lapraptor.com/drivers/race-log-index?season=2026&series=1&track_type=short&track_type=intermediate&track_type=long&track_type=super_speedway&track_type=road_course&track_type=dirt&track=40&track=138&track=45&race_types=regular&race_types=playoff&finish_type=running&finish_type=out&min_date=&max_date=&min_start=1&max_start=40&min_finish=1&max_finish=40"
]

base_url = "https://www.lapraptor.com"
headers = {"User-Agent": "Mozilla/5.0"}

APP_BASE_URL = os.getenv("https://new-nascar-metric-7b29b1bac9aa.herokuapp.com", "http://127.0.0.1:8000")

def build_full_url(href: str, fallback_base: str) -> str | None:
    cleaned = href.strip()
    if not cleaned:
        return None
    if cleaned.startswith("http"):
        return cleaned
    return fallback_base + cleaned


def parse_int(text: str) -> int | None:
    cleaned = text.strip().replace(",", "")
    if not cleaned:
        return None
    try:
        return int(cleaned)
    except ValueError:
        return None


def parse_float(text: str) -> float | None:
    cleaned = text.strip().replace(",", "")
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None

def emit_race_data_updated(records_inserted: int, track: str = "all") -> None:
    event_payload = {
        "event_type": "race_data.updated",
        "payload": {
            "records_inserted": records_inserted,
            "track": track,
        },
    }
    try:
        requests.post(f"{APP_BASE_URL}/api/events", json=event_payload, timeout=5)
    except requests.RequestException as exc:
        print(f"Warning: could not publish race_data.updated event: {exc}")


conn = sqlite3.connect("race_logs.db")
cursor = conn.cursor()

cursor.execute("""
    CREATE TABLE IF NOT EXISTS race_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        driver_name TEXT NOT NULL,
        driver_url TEXT NOT NULL,
        track TEXT,
        race_date TEXT NOT NULL,
        race_url TEXT NOT NULL,
        start_pos INTEGER,
        mid_pos INTEGER,
        finish_pos INTEGER,
        high_pos INTEGER,
        low_pos INTEGER,
        avg_pos REAL,
        gfp_plus_minus INTEGER,
        gfp_plus INTEGER,
        gfp_minus INTEGER,
        qp INTEGER,
        pct_qp REAL,
        fastest_laps INTEGER,
        t15_laps INTEGER,
        pct_t15_laps REAL,
        laps_led INTEGER,
        pct_laps_led REAL,
        laps INTEGER,
        rating REAL,
        status TEXT,
        UNIQUE(driver_url, race_url)
    )
""")

insert_sql = """
    INSERT OR IGNORE INTO race_logs (
        driver_name, driver_url, track, race_date, race_url,
        start_pos, mid_pos, finish_pos, high_pos, low_pos, avg_pos,
        gfp_plus_minus, gfp_plus, gfp_minus, qp, pct_qp,
        fastest_laps, t15_laps, pct_t15_laps, laps_led, pct_laps_led,
        laps, rating, status
    )
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

for url in filtered_pages:
    response = requests.get(url, headers=headers, timeout=10)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    rows = soup.select("table tr")

    saved_count = 0
    for row in rows:
        cells = row.find_all("td")
        if len(cells) not in (21, 22):
            continue

        driver_link = cells[0].find("a")
        if not driver_link:
            continue

        driver_name = driver_link.get_text(strip=True)
        driver_url = build_full_url(driver_link.get("href", ""), base_url)
        if not driver_url:
            continue

        # 22 cells includes Track at cells[1]; 21 cells jumps straight to Date at cells[1]
        if len(cells) == 22:
            track = cells[1].get_text(strip=True)
            date_cell = cells[2]
            offset = 3
        else:
            track = None
            date_cell = cells[1]
            offset = 2

        race_date = date_cell.get_text(strip=True)
        race_link = date_cell.find("a")
        race_url = None
        if race_link:
            race_url = build_full_url(race_link.get("href", ""), base_url)
        if not race_url:
            continue

        row_values = (
            driver_name,
            driver_url,
            track,
            race_date,
            race_url,
            parse_int(cells[offset].get_text()),
            parse_int(cells[offset + 1].get_text()),
            parse_int(cells[offset + 2].get_text()),
            parse_int(cells[offset + 3].get_text()),
            parse_int(cells[offset + 4].get_text()),
            parse_float(cells[offset + 5].get_text()),
            parse_int(cells[offset + 6].get_text()),
            parse_int(cells[offset + 7].get_text()),
            parse_int(cells[offset + 8].get_text()),
            parse_int(cells[offset + 9].get_text()),
            parse_float(cells[offset + 10].get_text()),
            parse_int(cells[offset + 11].get_text()),
            parse_int(cells[offset + 12].get_text()),
            parse_float(cells[offset + 13].get_text()),
            parse_int(cells[offset + 14].get_text()),
            parse_float(cells[offset + 15].get_text()),
            parse_int(cells[offset + 16].get_text()),
            parse_float(cells[offset + 17].get_text()),
            cells[offset + 18].get_text(strip=True),
        )

        cursor.execute(insert_sql, row_values)
        if cursor.rowcount > 0:
            saved_count += 1

    conn.commit()
    print(f"Inserted {saved_count} new race logs from {url}")
    time.sleep(1)

conn.close()