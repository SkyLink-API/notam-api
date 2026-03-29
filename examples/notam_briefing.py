"""
SkyLink API — NOTAM Briefing Tool
Fetches and categorizes active NOTAMs for any airport.

Usage:
  python notam_briefing.py --key YOUR_KEY --icao KJFK
  python notam_briefing.py --key YOUR_KEY --icao EGLL --filter RWY
  python notam_briefing.py --key YOUR_KEY --icao KLAX --watch

Get your free API key: https://rapidapi.com/skylink-api-skylink-api-default/api/skylink-api
"""

import requests
import argparse
import time
from datetime import datetime


API_HOST = "skylink-api.p.rapidapi.com"

CATEGORIES = {
    "RUNWAY": ["RWY", "RUNWAY", "TWY", "TAXIWAY"],
    "NAVAID": ["ILS", "VOR", "NDB", "DME", "LOC", "GS", "GP", "ATIS", "ATC"],
    "TFR": ["TFR", "TEMPORARY FLIGHT RESTRICTION", "VIP", "NOTAM TFR"],
    "AIRSPACE": ["AIRSPACE", "SUA", "MOA", "PROHIBITED", "RESTRICTED", "CLASS"],
    "LIGHTING": ["LIGHT", "PAPI", "VASI", "ALS", "REIL"],
    "OBSTACLE": ["CRANE", "TOWER", "OBSTACLE", "WIND TURBINE"],
}


def get_headers(api_key: str) -> dict:
    return {
        "x-rapidapi-key": api_key,
        "x-rapidapi-host": API_HOST,
    }


def fetch_notams(api_key: str, icao: str) -> dict:
    r = requests.get(
        f"https://{API_HOST}/v3/notams/{icao.upper()}",
        headers=get_headers(api_key),
    )
    r.raise_for_status()
    return r.json()


def categorize(notam: dict) -> str:
    body = notam.get("body", "").upper()
    for category, keywords in CATEGORIES.items():
        if any(kw in body for kw in keywords):
            return category
    return "OTHER"


def print_briefing(data: dict, keyword_filter: str = None):
    icao = data["icao"]
    notams = data["notams"]

    if keyword_filter:
        kw = keyword_filter.upper()
        notams = [n for n in notams if kw in n.get("body", "").upper()]
        print(f"\nNOTAM Briefing — {icao} (filtered: '{keyword_filter}')")
    else:
        print(f"\nNOTAM Briefing — {icao}")

    print(f"Total active: {len(notams)}\n")

    if not notams:
        print("  No NOTAMs matching criteria.")
        return

    grouped = {}
    for n in notams:
        cat = categorize(n)
        grouped.setdefault(cat, []).append(n)

    for cat, items in sorted(grouped.items()):
        print(f"  [{cat}] ({len(items)} NOTAM{'s' if len(items) > 1 else ''})")
        for n in items:
            print(f"    [{n.get('notam_id', '?')}] Expires: {n.get('expiration', 'N/A')}")
            print(f"    {n.get('body', '')[:120]}")
        print()


def watch_notams(api_key: str, icao: str, interval: int = 600):
    print(f"Watching NOTAMs for {icao.upper()} every {interval // 60}min (Ctrl+C to stop)")
    seen_ids = set()

    while True:
        try:
            data = fetch_notams(api_key, icao)
            current = {n["notam_id"]: n for n in data["notams"]}
            current_ids = set(current.keys())
            ts = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")

            new = current_ids - seen_ids
            expired = seen_ids - current_ids

            if new:
                print(f"\n[{ts}] NEW NOTAMs:")
                for nid in new:
                    n = current[nid]
                    print(f"  + [{nid}] {n.get('body', '')[:120]}")

            if expired:
                print(f"\n[{ts}] EXPIRED: {', '.join(expired)}")

            if not new and not expired:
                print(f"[{ts}] No changes ({len(current_ids)} active NOTAMs)")

            seen_ids = current_ids

        except requests.HTTPError as e:
            print(f"API error: {e}")

        time.sleep(interval)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SkyLink NOTAM Briefing Tool")
    parser.add_argument("--key", required=True, help="Your RapidAPI key")
    parser.add_argument("--icao", required=True, help="ICAO airport code (e.g. KJFK)")
    parser.add_argument("--filter", help="Filter NOTAMs by keyword (e.g. RWY, ILS, TFR)")
    parser.add_argument("--watch", action="store_true",
                        help="Watch for new/expired NOTAMs continuously")
    parser.add_argument("--interval", type=int, default=600,
                        help="Watch interval in seconds (default: 600 = 10min)")
    args = parser.parse_args()

    if args.watch:
        watch_notams(args.key, args.icao, args.interval)
    else:
        data = fetch_notams(args.key, args.icao)
        print_briefing(data, keyword_filter=args.filter)
