import json
import os
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import discord

IST = ZoneInfo("Asia/Kolkata")
TOKEN = os.environ["DISCORD_TOKEN"]
CHANNEL_ID = int(os.environ["DISCORD_CHANNEL_ID"])
CALENDAR_FILE = "calendar.json"

with open(CALENDAR_FILE, "r", encoding="utf-8") as f:
    calendar = json.load(f)

today = datetime.now(IST).date()
now = datetime.now(IST)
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
        katha = event.get("katha", "")
        significance = event.get("significance", "")

        if today == ekadashi - timedelta(days=1) and now.hour >= 18:
            text = (
                f"🌸 **Sri Ekadashi Seva — Tomorrow: {name}**\n\n"
                "Tomorrow is an Ekadashi observance day according to the "
                "calendar entry maintained for this bot. Please follow your "
                "family or Sri Vaishnava acharya's guidance for the precise "
                "observance.\n\n"
                "🪷 *Sriman Narayana Tiruvadigale Sharanam!*"
            )
            posts.append((event_id, "eve", text))

        if today == ekadashi and now.hour < 12:
            text = (
                f"🙏 **Sri Ekadashi Seva — {name}**\n\n"
                "Today is Ekadashi. May this day be spent in remembrance "
                "of Sriman Narayana, nama-sankirtana, parayana and kainkaryam, "
                "according to one's health and sampradaya practice.\n"
            )
            if significance:
                text += f"\n**Significance**\n{significance}\n"
            if katha:
                text += f"\n**Ekadashi Katha**\n{katha}\n"
            text += "\n*Śrīmate Rāmānujāya Namaḥ!*"
            posts.append((event_id, "day", text))

        if today == dwadashi and now.hour < 12:
            regional = event.get("parana_by_region", {})
            text = (
                f"🌿 **Dwadashi Parana — {name}**\n\n"
                "Please observe Parana within the Dwadashi Parana period "
                "applicable to your location, as confirmed by your trusted "
                "Sri Vaishnava Panchangam or local temple."
            )
            if regional:
                text += "\n\n**Regional Parana details**\n"
                for region, timing in regional.items():
                    text += f"• **{region}:** {timing}\n"
            else:
                text += (
                    "\n\nParana timings have not yet been verified and "
                    "published for this observance. Please consult your "
                    "local Sri Vaishnava Panchangam."
                )
            text += "\n\n*Sriman Narayana Tiruvadigale Sharanam!*"
            posts.append((event_id, "parana", text))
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
