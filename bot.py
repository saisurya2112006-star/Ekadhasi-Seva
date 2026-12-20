import json
import os
import re
import urllib.request
from html.parser import HTMLParser
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import discord

IST = ZoneInfo("Asia/Kolkata")
TOKEN = os.environ["DISCORD_TOKEN"]
CHANNEL_ID = int(os.environ["DISCORD_CHANNEL_ID"])

# Independent Sri Vaishnava calendar sources. Each source is isolated so one
# timeout, 403, or malformed response cannot stop the remaining sources.
CITY_ICS_FEEDS = {
    "Hyderabad": "https://pujadeep.com/calendar/hyderabad-in-srivaishnava.ics",
    "Bengaluru": "https://pujadeep.com/calendar/bengaluru-srivaishnava.ics",
    "Chennai": "https://pujadeep.com/calendar/chennai-srivaishnava.ics",
    "Ahmedabad": "https://pujadeep.com/calendar/ahmedabad-srivaishnava.ics",
    "Bhopal": "https://pujadeep.com/calendar/bhopal-srivaishnava.ics",
    "Surat": "https://pujadeep.com/calendar/surat-srivaishnava.ics",
}
if os.getenv("EKADASHI_ICS_URL", "").strip():
    CITY_ICS_FEEDS["Hyderabad"] = os.getenv("EKADASHI_ICS_URL").strip()
for item in os.getenv("EKADASHI_ICS_URLS", "").replace(",", ";").split(";"):
    if "=" in item:
        city, url = item.split("=", 1)
        if city.strip() and url.strip():
            CITY_ICS_FEEDS[city.strip()] = url.strip()

CALENDAR_SOURCES = [
    {"kind": "andavan", "url": "https://www.andavan.org/srivaishnavacalendar/",
     "name": "Srimad Andavan Ashramam — SriVaishnava Calendar", "priority": 1},
    {"kind": "sangha", "url": "https://srivaishnava.net/",
     "name": "Karnataka Rajya Srivaishnava Sangha — Festival Calendar", "priority": 2},
    {"kind": "srirangam_hrce",
     "url": "https://uat.hrce.tn.gov.in/eservices/registration_serviceinfo.php?tid=25700",
     "name": "Sri Ranganathaswamy Temple, Srirangam — HR&CE event notice", "priority": 3},
    {"kind": "triplicane_hrce",
     "url": "https://uat.hrce.tn.gov.in/eservices/registration_serviceinfo.php?tid=5",
     "name": "Sri Parthasarathy Swamy Temple, Triplicane — HR&CE event notice", "priority": 4},
]

MONTH_NUMBERS = {
    name.lower(): number for number, name in enumerate(
        ["", "January", "February", "March", "April", "May", "June",
         "July", "August", "September", "October", "November", "December"], 0
    ) if name
}
MONTH_NUMBERS.update({key[:3].lower(): value for key, value in list(MONTH_NUMBERS.items())})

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


class PlainTextHTML(HTMLParser):
    """Small standard-library HTML-to-text helper; no third-party parser needed."""
    BLOCK_TAGS = {"p", "br", "div", "li", "tr", "h1", "h2", "h3", "h4", "section"}

    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag.lower() in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)

    def get_text(self):
        return re.sub(r"[ \t]+", " ", "".join(self.parts))


def fetch_url_text(url):
    request = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0 (compatible; SriEkadashiSeva/1.1)"},
    )
    with urllib.request.urlopen(request, timeout=18) as response:
        return response.read().decode("utf-8-sig", errors="replace")


def is_ekadashi_name(name):
    lowered = name.lower()
    return "ekadashi" in lowered or "ekadasi" in lowered


def is_parana_title(name):
    # A Dwadashi Parana notice may mention "Ekadashi" in its description/title.
    # It must never be mistaken for a new Ekadashi observance.
    return bool(re.search(
        r"(?i)\\bparana\\b|break (?:the )?(?:ekadashi )?fast|break the mokshada ekadashi fast",
        name or "",
    ))


def make_calendar_event(event_date, name, source, priority, description=""):
    return {
        "id": f"{event_date.isoformat()}-ekadashi",
        "name": name.strip() or "Ekadashi",
        "ekadashi_date": event_date.isoformat(),
        "dwadashi_date": (event_date + timedelta(days=1)).isoformat(),
        "description": description,
        "feed_source": source,
        "source_priority": priority,
    }


def fetch_ics_events(url, city):
    source = f"PujaDeep Sri Vaishnava ICS — {city} ({url})"
    request = urllib.request.Request(url, headers={"User-Agent": "SriEkadashiSeva/1.2"})
    with urllib.request.urlopen(request, timeout=18) as response:
        raw = response.read().decode("utf-8-sig")
    lines = unfold_ics(raw)
    events, current = [], None
    for line in lines:
        if line == "BEGIN:VEVENT":
            current = {}
        elif line == "END:VEVENT" and current is not None:
            summary = unescape_ics(current.get("SUMMARY", ""))
            description = unescape_ics(current.get("DESCRIPTION", ""))
            combined = f"{summary} {description}"
            match = re.search(r"(\d{8})", current.get("DTSTART", ""))
            if match:
                event_date = datetime.strptime(match.group(1), "%Y%m%d").date()
                is_parana_event = bool(re.search(
                    r"(?i)^\s*(?:parana|break (?:the )?fast)\b", summary
                ))
                window = extract_parana_window(combined)
                if is_parana_event and is_ekadashi_name(combined):
                    name_match = re.search(
                        r"(?i)((?:Mokshada|Vaikuntha|Vaikunta|Utpanna|Saphala|Jaya|Vijaya|Amalaki|Papamochani|Papankusha|Rama|Nirjala|Yogini|Devshayani|Kamika|Apara|Varuthini|Mohini|Putrada|Shattila)[^,;\n]{0,45}?Ekadashi)",
                        combined,
                    )
                    name = name_match.group(1).strip() if name_match else "Ekadashi"
                    event = make_calendar_event(
                        event_date - timedelta(days=1), name, source, 0, combined
                    )
                    event["dwadashi_date"] = event_date.isoformat()
                    event["parana_city"] = city
                    event["parana_window"] = window
                    events.append(event)
                elif is_ekadashi_name(combined):
                    event = make_calendar_event(event_date, summary or "Ekadashi", source, 0, description)
                    if window:
                        event["parana_city"] = city
                        event["parana_window"] = window
                    events.append(event)
            current = None
        elif current is not None and ":" in line:
            key, value = line.split(":", 1)
            current[key.split(";", 1)[0]] = value
    return events

def html_lines(url):
    parser = PlainTextHTML()
    parser.feed(fetch_url_text(url))
    return [line.strip() for line in parser.get_text().splitlines() if line.strip()]


def fetch_andavan_events(today):
    lines = html_lines(CALENDAR_SOURCES[0]["url"])
    events, year, previous_month = [], today.year, None
    pattern = re.compile(
        r"^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\.?\s+(\d{1,2})\s*[–—-]\s*(.+)$",
        re.IGNORECASE,
    )
    for line in lines:
        match = pattern.match(line)
        if not match:
            continue
        month = MONTH_NUMBERS[match.group(1).lower()]
        day, title = int(match.group(2)), match.group(3).strip()
        if previous_month is not None and month < previous_month:
            year += 1
        previous_month = month
        if is_ekadashi_name(title) and not is_parana_title(title):
            event_date = date(year, month, day)
            if today - timedelta(days=2) <= event_date <= today + timedelta(days=400):
                events.append(make_calendar_event(event_date, title, CALENDAR_SOURCES[0]["name"], 1))
    return events


def fetch_sangha_events(today):
    lines = html_lines(CALENDAR_SOURCES[1]["url"])
    date_pattern = re.compile(
        r"^(?:(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday),?\s*)?"
        r"(\d{1,2})\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})$",
        re.IGNORECASE,
    )
    events = []
    for index, line in enumerate(lines):
        match = date_pattern.match(line)
        if not match:
            continue
        event_date = date(int(match.group(3)), MONTH_NUMBERS[match.group(2).lower()], int(match.group(1)))
        title = next((candidate for candidate in lines[index + 1:index + 4]
                      if len(candidate) < 100), "")
        if title and is_ekadashi_name(title) and not is_parana_title(title) and today - timedelta(days=2) <= event_date <= today + timedelta(days=400):
            events.append(make_calendar_event(event_date, title, CALENDAR_SOURCES[1]["name"], 2))
    return events


def fetch_hrce_temple_events(today, source_index):
    source = CALENDAR_SOURCES[source_index]
    content = "\\n".join(html_lines(source["url"]))
    pattern = re.compile(
        r"Vaikun(?:ta|da)\\s+Ekadasi(?:\\s+Paramapada Vasal Opening)?\\s+([A-Za-z]+)\\s+(\\d{1,2}),?\\s+(\\d{4})",
        re.IGNORECASE,
    )
    events = []
    for match in pattern.finditer(content):
        event_date = date(int(match.group(3)), MONTH_NUMBERS[match.group(1).lower()], int(match.group(2)))
        if today - timedelta(days=2) <= event_date <= today + timedelta(days=400):
            events.append(make_calendar_event(event_date, "Vaikunta Ekadashi", source["name"], source["priority"]))
    return events


def fetch_all_calendar_events():
    events, failures = [], []
    for city, url in CITY_ICS_FEEDS.items():
        try:
            found = fetch_ics_events(url, city)
            events.extend(found)
            print(f"Calendar source OK: PujaDeep Sri Vaishnava ICS — {city}: {len(found)} event(s)")
        except Exception as exc:
            failures.append(f"PujaDeep Sri Vaishnava ICS {city} {url}: {exc}")
            print(f"WARNING: Sri Vaishnava ICS failed ({city}, {url}): {exc}")

    for fetcher, label in (
        (fetch_andavan_events, "Srimad Andavan Ashramam"),
        (fetch_sangha_events, "Karnataka Rajya Srivaishnava Sangha"),
        (lambda current: fetch_hrce_temple_events(current, 2), "Srirangam HR&CE"),
        (lambda current: fetch_hrce_temple_events(current, 3), "Triplicane HR&CE"),
    ):
        try:
            found = fetcher(today)
            events.extend(found)
            print(f"Calendar source OK: {label} — {len(found)} event(s)")
        except Exception as exc:
            failures.append(f"{label}: {exc}")
            print(f"WARNING: calendar source failed ({label}): {exc}")
    return events, failures


def extract_parana_window(description):
    text = description or ""
    clock = r"(?:0?[1-9]|1[0-2]):[0-5]\d\s*(?:AM|PM)"
    patterns = [
        rf"(?i)parana[^0-9]{{0,100}}({clock})\s*(?:-|–|—|to)\s*({clock})",
        rf"(?i)({clock})\\s*(?:-|–|—|to)\\s*({clock})",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return f"{match.group(1).strip()} – {match.group(2).strip()} IST"
    return ""

def load_events():
    # Collect every independent source. A failed source never suppresses a working one.
    source_events, failures = fetch_all_calendar_events()
    by_date = {}
    for event in source_events:
        event_date = event["ekadashi_date"]
        existing = by_date.get(event_date)
        if existing is None:
            by_date[event_date] = {**event, "calendar_sources": [event["feed_source"]], "parana_windows": {}}
            existing = by_date[event_date]
        else:
            existing["calendar_sources"].append(event["feed_source"])
            if event.get("source_priority", 99) < existing.get("source_priority", 99):
                sources = existing["calendar_sources"]
                windows = existing.get("parana_windows", {})
                by_date[event_date] = {**event, "calendar_sources": sources, "parana_windows": windows}
                existing = by_date[event_date]
        if event.get("parana_city") and event.get("parana_window"):
            existing.setdefault("parana_windows", {})[event["parana_city"]] = event["parana_window"]

    overrides = {e.get("ekadashi_date"): e for e in calendar.get("events", [])}
    merged = []
    for event_date, event in sorted(by_date.items()):
        override = overrides.get(event_date, {})
        merged_event = {**event, **override}
        merged_event["calendar_sources"] = sorted(set(event["calendar_sources"]))
        merged_event["parana_windows"] = {
            **event.get("parana_windows", {}),
            **override.get("parana_windows", {}),
        }
        legacy_window = override.get("parana_window") or extract_parana_window(event.get("description", ""))
        if legacy_window and not merged_event["parana_windows"]:
            merged_event["parana_windows"]["Hyderabad"] = legacy_window
        merged.append(merged_event)

    # Reviewed local events remain available if every remote source is down or omits a date.
    live_dates = {event["ekadashi_date"] for event in merged}
    merged.extend(event for event in calendar.get("events", [])
                  if event.get("ekadashi_date") not in live_dates)

    if failures:
        print(f"Calendar source failures: {len(failures)}; working sources were retained.")
    if not merged:
        raise RuntimeError(
            "No Ekadashi events were loaded from any remote Sri Vaishnava source "
            "or the reviewed local calendar. " + " | ".join(failures)
        )
    print(f"Loaded {len(merged)} unique Ekadashi date(s) from {len(source_events)} remote result(s).")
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
                "(Ramanuja tradition) calendar sources. Please follow your "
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

        if today == dwadashi and now.hour in (3, 6):
            windows = event.get("parana_windows", {})
            if windows:
                lines = [f"• **{city}:** {window}" for city, window in sorted(windows.items())]
                text = (
                    f"🌿 **Sri Dwadashi Parana — {name}**\n\n"
                    "**Verified city-wise Parana windows (IST):**\n"
                    + "\n".join(lines)
                    + "\n\nPlease observe Parana according to your own city, "
                    "Sri Vaishnava calendar, and Acharya's guidance. "
                    "The reminder time is not the time to break the fast.\n\n"
                    "*Sriman Narayana Tiruvadigale Sharanam!*"
                )
                posts.append((event_id, "parana", text))
            else:
                print(f"Skipping Parana post for {event_id}: no verified city-specific time range was supplied.")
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
                "All calendar sources failed or returned no events. Refusing to report a successful run "
                f"with no verified live calendar: {exc}"
            ) from exc

        if not events:
            raise RuntimeError(
                "No Ekadashi events were available from remote sources or calendar.json."
            )

        print(f"Loaded {len(events)} unique Sri Vaishnava Ekadashi event(s).")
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
