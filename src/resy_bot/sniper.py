from __future__ import annotations

import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from resy_bot.client import ResyClient, ResyAPIError

ET = ZoneInfo("America/New_York")

POLL_INTERVAL = 0.25  # seconds between find requests
PRE_RELEASE_LEAD = 2  # start polling this many seconds early


def _parse_release_dt(release_time: str, date: str) -> datetime:
    hour, minute = map(int, release_time.split(":"))
    return datetime.strptime(date, "%Y-%m-%d").replace(
        hour=hour, minute=minute, second=0, tzinfo=ET
    )


def _parse_slot_time(slot: dict) -> str | None:
    try:
        start = slot["date"]["start"]
        return start.split(" ")[-1][:5]  # "2026-05-07 19:00:00" → "19:00"
    except (KeyError, IndexError):
        return None


def _parse_preferred_times(times_str: str) -> list[str]:
    if "-" in times_str and "," not in times_str:
        parts = times_str.split("-")
        start_h, start_m = map(int, parts[0].strip().split(":"))
        end_h, end_m = map(int, parts[1].strip().split(":"))
        result = []
        h, m = start_h, start_m
        while (h, m) <= (end_h, end_m):
            result.append(f"{h:02d}:{m:02d}")
            m += 30
            if m >= 60:
                h += 1
                m = 0
        return result
    return [t.strip() for t in times_str.split(",")]


def _pick_best_slot(
    slots: list[dict], preferred_times: list[str], table_type: str | None
) -> dict | None:
    if table_type:
        table_lower = table_type.lower()
        slots = [
            s
            for s in slots
            if table_lower
            in s.get("config", {}).get("type", "").lower()
        ]

    if not preferred_times:
        return slots[0] if slots else None

    scored: list[tuple[int, dict]] = []
    for slot in slots:
        slot_time = _parse_slot_time(slot)
        if slot_time is None:
            continue
        if slot_time in preferred_times:
            scored.append((preferred_times.index(slot_time), slot))

    if scored:
        scored.sort(key=lambda x: x[0])
        return scored[0][1]

    return slots[0] if slots else None


def snipe(
    client: ResyClient,
    venue_id: int,
    date: str,
    party_size: int,
    preferred_times: list[str],
    release_time: str,
    table_type: str | None,
    dry_run: bool,
    retries: int,
    retry_window: int,
    payment_method_id: int,
) -> dict | None:
    release_dt = _parse_release_dt(release_time, date)
    now = datetime.now(ET)

    if release_dt < now:
        print(f"Release time {release_time} ET already passed. Trying immediately.", file=sys.stderr)
    else:
        wait_seconds = (release_dt - now).total_seconds() - PRE_RELEASE_LEAD
        if wait_seconds > 0:
            print(f"Waiting {wait_seconds:.0f}s until {release_time} ET...")
            time.sleep(wait_seconds)

    print("Polling for slots...")
    deadline = time.monotonic() + retry_window
    attempt = 0

    while attempt < retries and time.monotonic() < deadline:
        attempt += 1

        try:
            slots = client.find_slots(venue_id, date, party_size)
        except ResyAPIError as e:
            print(f"  Find failed (attempt {attempt}): {e}", file=sys.stderr)
            time.sleep(POLL_INTERVAL)
            continue

        if not slots:
            if attempt == 1:
                print("  No slots yet, retrying...")
            time.sleep(POLL_INTERVAL)
            continue

        slot = _pick_best_slot(slots, preferred_times, table_type)
        if not slot:
            available = [_parse_slot_time(s) for s in slots]
            print(f"  No slots match preferences. Available: {available}", file=sys.stderr)
            time.sleep(POLL_INTERVAL)
            continue

        slot_time = _parse_slot_time(slot)
        config_token = slot.get("config", {}).get("token", "")
        print(f"  Found slot at {slot_time}, grabbing details...")

        try:
            details = client.get_details(config_token, date, party_size)
            book_token = details.get("book_token", {}).get("value", "")
        except ResyAPIError as e:
            print(f"  Details failed (attempt {attempt}): {e}", file=sys.stderr)
            time.sleep(POLL_INTERVAL)
            continue

        if not book_token:
            print(f"  No book token returned (attempt {attempt})", file=sys.stderr)
            time.sleep(POLL_INTERVAL)
            continue

        if dry_run:
            print(f"  [DRY RUN] Would book slot at {slot_time}")
            return {"dry_run": True, "time": slot_time, "config_token": config_token}

        try:
            result = client.book(book_token, payment_method_id)
            print(f"  Booked! Confirmation: {result.get('resy_token', 'N/A')}")
            return result
        except ResyAPIError as e:
            print(f"  Book failed (attempt {attempt}): {e}", file=sys.stderr)
            time.sleep(POLL_INTERVAL)
            continue

    print("Failed to book — exhausted all retries.", file=sys.stderr)
    return None
