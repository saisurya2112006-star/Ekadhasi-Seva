import json
import os
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import discord

IST = ZoneInfo("Asia/Kolkata")
TOKEN = os.environ["DISCORD_TOKEN"]
CHANNEL_ID = int(os.environ["DISCORD_CHANNEL_ID"])

with open("calendar.json", "r", encoding="utf-8") as f:
    calendar = json.load(f)

if calendar.get("tradition") != "Ramanuja Sampradaya (general)":
    raise RuntimeError("Refusing to post: calendar is not marked for the required Sri Ramanuja Sampradaya.")

now = datetime.now(IST)
today = now.date()
client = discord.Client(intents=discord.Intents.none())


def parse_date(value):
    return date.fromisoformat(value)


def build_posts():
    posts = []
    for event in calendar.get("events", []):
        ekadashi = parse_date(event["ekadashi_date"])
        dwadashi = parse_date(event["dwadashi_date"])
        event_id = event["id"]
        name = event["name"]

        # Previous evening reminder: one message, after 6 PM IST.
        if today == ekadashi - timedelta(days=1) and now.hour >= 18:
            text = (
                f"🌸 **Sri Ekadashi Seva — Tomorrow: {name}**\n\n"
                "Tomorrow is Ekadashi according to the Sri Ramanuja "
                "Sampradaya observance calendar used by this seva. "
                "Please follow your acharya's guidance for vrata and "
                "food observances.\n\n"
                "*Sriman Narayana Tiruvadigale Sharanam!*"
            )
            posts.append((event_id, "eve", text))

        # Ekadashi-day story: morning message.
        if today == ekadashi and now.hour < 12:
            katha = event.get("katha", "").strip()
            source = event.get("katha_source", "").strip()
            if katha and source:
                text = (
                    f"🙏 **Sri Ekadashi Seva — {name}**\n\n"
                    f"**Ekadashi Katha**\n{katha}\n\n"
                    f"**Source:** {source}\n\n"
                    "*Śrīmate Rāmānujāya Namaḥ!*"
                )
                posts.append((event_id, "katha", text))

        # Dwadashi Parana reminder: scheduled for 3 AM IST.
        # This announces the correct local Parana window; 3 AM is NOT
        # being presented as the time to break the fast.
        if today == dwadashi and now.hour == 3:
            regional = event.get("parana_by_region", {})
            source = event.get("parana_source", "").strip()
            if regional and source:
                text = (
                    f"🌿 **Sri Dwadashi Parana — {name}**\n\n"
                    "Please break the fast only within the applicable "
                    "Dwadashi Parana window for your location, following "
                    "the Sri Ramanuja Sampradaya calendar. **3:00 AM is "
                    "the reminder time, not a universal Parana time.**\n\n"
                    "**Verified regional Parana windows (IST)**\n"
                )
                for region, timing in regional.items():
                    text += f"• **{region}:** {timing}\n"
                text += f"\n**Calendar source:** {source}"
                text += "\n\n*Sriman Narayana Tiruvadigale Sharanam!*"
                posts.append((event_id, "parana", text))
            else:
                print(
                    f"Skipping Parana post for {event_id}: "
                    "regional windows or source not verified."
                )
    return posts


@client.event
async def on_ready():
    try:
        channel = await client.fetch_channel(CHANNEL_ID)
        recent = [m async for m in channel.history(limit=100)]
        recent_content = "\n".join(m.content for m in recent)

        for event_id, stage, message in build_posts():
            marker = f"ekadashi-seva:{event_id}:{stage}"
            if marker in recent_content:
                print(f"Already posted: {marker}")
                continue
            await channel.send(message + f"\n\n||{marker}||")
            print(f"Posted: {marker}")
    finally:
        await client.close()


client.run(TOKEN)
