import json
import os
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import discord

IST = ZoneInfo("Asia/Kolkata")
TOKEN = os.environ["DISCORD_TOKEN"]
CHANNEL_ID = int(os.environ["DISCORD_CHANNEL_ID"])

with open("festivals.json", "r", encoding="utf-8") as f:
    calendar = json.load(f)

if calendar.get("tradition") != "Ramanuja Sampradaya (general)":
    raise RuntimeError("Refusing to post: festival calendar is not marked for Sri Ramanuja Sampradaya.")

now = datetime.now(IST)
today = now.date()
client = discord.Client(intents=discord.Intents.none())


def split_message(message, limit=1900):
    chunks = []
    current = ""
    for line in message.split("\n"):
        candidate = line if not current else current + "\n" + line
        if len(candidate) <= limit:
            current = candidate
            continue
        if current:
            chunks.append(current)
            current = ""
        while len(line) > limit:
            cut = line.rfind(" ", 0, limit)
            if cut < 1:
                cut = limit
            chunks.append(line[:cut])
            line = line[cut:].lstrip()
        current = line
    if current:
        chunks.append(current)
    return chunks or [message]


def valid_event(event):
    required = ("id", "name", "date", "category", "significance", "source_name", "source_url")
    if any(not str(event.get(key, "")).strip() for key in required):
        return False
    # Ekadashi and Dwadashi are deliberately handled by Sri Ekadashi Seva only.
    excluded = (event.get("category", "") + " " + event.get("name", "")).lower()
    if "ekadashi" in excluded or "dwadashi" in excluded:
        print(f"Skipping excluded observance: {event.get('name', 'unnamed')}")
        return False
    try:
        date.fromisoformat(event["date"])
    except ValueError:
        print(f"Skipping invalid date for {event.get('name', 'unnamed')}")
        return False
    return True


def compose_announcement(event, reminder=False):
    event_date = date.fromisoformat(event["date"])
    date_text = event_date.strftime("%A, %d %B %Y")
    heading = "Tomorrow" if reminder else "Today"
    intro = (
        f"🌸 **Sri Vaishnava Utsava Seva — {heading}: {event['name']}**\n\n"
        if reminder else
        f"🙏 **Sri Vaishnava Utsava Seva — {event['name']}**\n\n"
    )
    details = (
        f"**Date:** {date_text}\n"
        f"**Observance:** {event['category']}\n\n"
        f"**Significance**\n{event['significance'].strip()}\n"
    )
    extra = event.get("announcement", "").strip()
    if extra:
        details += f"\n{extra}\n"
    source = f"**Source:** [{event['source_name']}]({event['source_url']})"
    return intro + details + "\n" + source + "\n\n*Śrīmate Rāmānujāya Namaḥ!*"


def build_posts():
    posts = []
    for event in calendar.get("events", []):
        if not valid_event(event):
            continue
        event_date = date.fromisoformat(event["date"])
        if today == event_date - timedelta(days=1) and now.hour >= 18:
            posts.append((event["id"], "eve", compose_announcement(event, reminder=True)))
        if today == event_date and now.hour < 12:
            posts.append((event["id"], "day", compose_announcement(event)))
    return posts


@client.event
async def on_ready():
    try:
        channel = await client.fetch_channel(CHANNEL_ID)
        if os.getenv("TEST_MESSAGE", "").lower() == "true":
            await channel.send(
                "🙏 **Sri Vaishnava Utsava Seva — Test Message**\n\n"
                "The festival announcement system is connected. It will post "
                "reviewed Sri Vaishnava festival and Thirunakṣatram announcements. "
                "Ekadashi and Dwadashi observances remain with Sri Ekadashi Seva.\n\n"
                "*Sriman Narayana Tiruvadigale Sharanam!*"
            )
            print(f"Test message sent to channel {CHANNEL_ID}.")
            return

        recent = [m async for m in channel.history(limit=100)]
        recent_content = "\n".join(m.content for m in recent)
        for event_id, stage, message in build_posts():
            marker = f"sri-vaishnava-utsava:{event_id}:{stage}"
            if marker in recent_content:
                print(f"Already posted: {marker}")
                continue
            parts = split_message(message)
            for index, part in enumerate(parts, start=1):
                suffix = f"\n\n(Part {index}/{len(parts)})" if len(parts) > 1 else ""
                await channel.send(part + suffix)
            await channel.send(f"||{marker}||")
            print(f"Posted: {marker}")
    finally:
        await client.close()


client.run(TOKEN)
