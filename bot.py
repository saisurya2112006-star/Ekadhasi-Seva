import json
import os
import re
import urllib.request
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import discord

IST = ZoneInfo("Asia/Kolkata")
TOKEN = os.environ["DISCORD_TOKEN"]
CHANNEL_ID = int(os.environ["DISCORD_CHANNEL_ID"])

# This feed explicitly labels Ekadashi dates as Sri Vaishnava (Ramanuja tradition).
# It is calculated for Hyderabad; do not treat its Parana times as all-India timings.
CALENDAR_FEED = os.getenv("EKADASHI_ICS_URL") or (
    "https://pujadeep.com/calendar/hyderabad-in-srivaishnava.ics"
)
CALENDAR_FEED_SOURCE = "PujaDeep — Sri Vaishnava (Ramanuja tradition) calendar feed"

with open("calendar.json", "r", encoding="utf-8") as f:
    calendar = json.load(f)
with open("kathas.json", "r", encoding="utf-8") as f:
    kathas = json.load(f)

if calendar.get("tradition") != "Ramanuja Sampradaya (general)":
    raise RuntimeError("Refusing to post: calendar is not marked for Sri Ramanuja Sampradaya.")

now = datetime.now(IST)
today = now.date()
client = discord.Client(intents=discord.Intents.none())


def unfold_ics(text):
    # RFC 5545 continuation lines begin with a space or tab.
    return re.sub(r"\r?\n[ \t]", "", text).replace("\r\n", "\n").splitlines()


def unescape_ics(value):
    return (value.replace(r"\n", "\n").replace(r"\,", ",")
                 .replace(r"\;", ";").replace(r"\\", "\\"))


def fetch_feed_events():
    request = urllib.request.Request(
        CALENDAR_FEED,
        headers={"User-Agent": "SriEkadashiSeva/1.0 (Discord calendar bot)"},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        raw = response.read().decode("utf-8-sig")
    lines = unfold_ics(raw)
    events = []
    current = None
    for line in lines:
        if line == "BEGIN:VEVENT":
            current = {}
        elif line == "END:VEVENT" and current is not None:
            summary = current.get("SUMMARY", "")
            description = current.get("DESCRIPTION", "")
            if "ekadashi" in (summary + " " + description).lower():
                start = current.get("DTSTART", "")
                match = re.search(r"(\d{8})", start)
                if match:
                    event_date = datetime.strptime(match.group(1), "%Y%m%d").date()
                    events.append({
                        "id": f"{event_date.isoformat()}-{re.sub(r'[^a-z0-9]+','-',summary.lower()).strip('-')}",
                        "name": summary or "Ekadashi",
                        "ekadashi_date": event_date.isoformat(),
                        "dwadashi_date": (event_date + timedelta(days=1)).isoformat(),
                        "description": description,
                        "feed_source": CALENDAR_FEED_SOURCE,
                    })
            current = None
        elif current is not None and ":" in line:
            key, value = line.split(":", 1)
            key = key.split(";", 1)[0]
            current[key] = unescape_ics(value)
    return events


def extract_parana_window(description):
    # Accept a time range only when the feed explicitly supplies one.
    patterns = [
        r"(?i)parana[^0-9]{0,60}(\d{1,2}:\d{2}\s*(?:AM|PM)?)\s*(?:-|–|to)\s*(\d{1,2}:\d{2}\s*(?:AM|PM)?)",
        r"(?i)(\d{1,2}:\d{2}\s*AM)\s*(?:-|–|to)\s*(\d{1,2}:\d{2}\s*PM)",
    ]
    for pattern in patterns:
        match = re.search(pattern, description)
        if match:
            return f"{match.group(1).strip()} – {match.group(2).strip()} IST"
    return ""


def load_events():
    # Prefer the live feed, but retain reviewed local dates if the provider is unavailable.
    try:
        events = fetch_feed_events()
    except Exception as exc:
        events = []
        print(f"WARNING: calendar feed unavailable; using reviewed local events only: {exc}")

    overrides = {e.get("ekadashi_date"): e for e in calendar.get("events", [])}
    merged = []
    for event in events:
        override = overrides.get(event["ekadashi_date"], {})
        merged_event = {**event, **override}
        merged_event["parana_window"] = (
            override.get("parana_window")
            or extract_parana_window(event.get("description", ""))
        )
        merged.append(merged_event)
    # Keep manually verified future events if the feed temporarily omits them.
    feed_dates = {e["ekadashi_date"] for e in merged}
    merged.extend(
        e for e in calendar.get("events", [])
        if e.get("ekadashi_date") not in feed_dates
    )
    if not merged:
        raise RuntimeError(
            f"No Ekadashi events were loaded from the live feed or reviewed local calendar ({CALENDAR_FEED})."
        )
    return merged


def split_message(message, limit=1900):
    """Split long Discord messages at paragraph/line boundaries."""
    chunks = []
    current = ""
    for paragraph in message.split("\n"):
        candidate = paragraph if not current else current + "\n" + paragraph
        if len(candidate) <= limit:
            current = candidate
            continue
        if current:
            chunks.append(current)
            current = ""
        while len(paragraph) > limit:
            cut = paragraph.rfind(" ", 0, limit)
            if cut < 1:
                cut = limit
            chunks.append(paragraph[:cut])
            paragraph = paragraph[cut:].lstrip()
        current = paragraph
    if current:
        chunks.append(current)
    return chunks or [message]


def find_katha(event):
    requested = (event.get("katha_key") or event.get("name") or "").lower()
    normal = lambda value: re.sub(r"[^a-z0-9]+", "", value.lower())
    if requested in kathas:
        return kathas[requested]
    for title, story in kathas.items():
        if title.startswith("_"):
            continue
        key = normal(title)
        if key and (key in normal(requested) or normal(requested) in key):
            return story
    return {}


def build_posts(events):
    posts = []
    for event in events:
        ekadashi = date.fromisoformat(event["ekadashi_date"])
        dwadashi = date.fromisoformat(event["dwadashi_date"])
        event_id = event["id"]
        name = event["name"]

        if today == ekadashi - timedelta(days=1) and now.hour >= 18:
            text = (
                f"🌸 **Sri Ekadashi Seva — Tomorrow: {name}**\n\n"
                "Tomorrow is Ekadashi according to the Sri Vaishnava "
                "(Ramanuja tradition) calendar feed. Please follow your "
                "Acharya's guidance for vrata and food observances.\n\n"
                "*Sriman Narayana Tiruvadigale Sharanam!*"
            )
            posts.append((event_id, "eve", text))

        if today == ekadashi and 6 <= now.hour < 12:
            story = find_katha(event)
            body = story.get("story", "").strip()
            source = story.get("source", "").strip()
            if body and source:
                word_count = len(re.findall(r"\b[\w’'-]+\b", body))
                text = (
                    f"🙏 **Sri Ekadashi Seva — {name}**\n\n"
                    f"**Ekadashi Katha**\n\n{body}\n\n"
                    f"**Word count:** {word_count}\n"
                    f"**Source:** {source}\n\n"
                    "*Śrīmate Rāmānujāya Namaḥ!*"
                )
                posts.append((event_id, "katha", text))

        if today == dwadashi and now.hour == 3:
            window = event.get("parana_window", "").strip()
            if window:
                text = (
                    f"🌿 **Sri Dwadashi Parana — {name}**\n\n"
                    f"**Parana window: {window}**\n\n"
                    "This is the Parana window from the configured "
                    "Sri Vaishnava calendar feed. Please follow your "
                    "Acharya's guidance. The 3:00 AM message is only "
                    "a reminder; it is not the time to break the fast.\n\n"
                    "*Sriman Narayana Tiruvadigale Sharanam!*"
                )
                posts.append((event_id, "parana", text))
            else:
                print(f"Skipping Parana post for {event_id}: no verified time range in feed or calendar.json.")
    return posts


@client.event
async def on_ready():
    try:
        channel = await client.fetch_channel(CHANNEL_ID)

        # A manual workflow_dispatch test proves the bot can send to the configured channel.
        if os.getenv("TEST_MESSAGE", "").lower() == "true":
            await channel.send(
                "🙏 **Sri Ekadashi Seva — Test Message**\n\n"
                "The bot is connected and can send messages to this channel. "
                "Regular Ekadashi reminders, Katha, and Dwadashi Parana posts "
                "will continue on their scheduled dates.\n\n"
                "*Śrīmate Rāmānujāya Namaḥ!*"
            )
            print(f"Test message sent to channel {CHANNEL_ID}.")
            return

        recent = [m async for m in channel.history(limit=100)]
        recent_content = "\n".join(m.content for m in recent)

        try:
            events = load_events()
        except Exception as exc:
            raise RuntimeError(
                f"Calendar feed failed ({CALENDAR_FEED}). Refusing to report a successful run "
                f"with no verified live calendar: {exc}"
            ) from exc

        if not events:
            raise RuntimeError(
                f"Calendar feed returned zero Ekadashi events ({CALENDAR_FEED}). "
                "Check the feed or add a reviewed event to calendar.json."
            )

        print(f"Loaded {len(events)} Ekadashi event(s) from the Sri Vaishnava calendar.")
        for event_id, stage, message in build_posts(events):
            marker = f"ekadashi-seva:{event_id}:{stage}"
            if marker in recent_content:
                print(f"Already posted: {marker}")
                continue
            parts = split_message(message)
            for index, part in enumerate(parts, start=1):
                suffix = f"\n\n(Part {index}/{len(parts)})" if len(parts) > 1 else ""
                await channel.send(part + suffix)
            await channel.send(f"||{marker}||")
            print(f"Posted: {marker} ({len(parts)} part(s))")
    finally:
        await client.close()


client.run(TOKEN)
