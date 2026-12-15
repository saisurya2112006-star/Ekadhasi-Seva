# Sri Ekadashi Seva

A small Discord automation project for Sri Vaishnava Ekadashi reminders.

## GitHub Actions secrets

Add these under **Settings → Secrets and variables → Actions**:

- `DISCORD_TOKEN`: the bot token (never commit or share it).
- `DISCORD_CHANNEL_ID`: ID of the Discord text channel where announcements should be posted.

## Discord permissions

Invite the bot to your server with **View Channel**, **Send Messages**, **Read Message History**, and **Embed Links** permissions. The bot does not need Administrator permission.

## Calendar data

Edit `calendar.json` and add only dates and Parana timings verified against a trusted Sri Vaishnava Panchangam for the relevant location. Do not assume one city's sunrise or Parana time applies across India. The bot deliberately sends no observance posts while the events list is empty.

Each event uses this structure:

```json
{
  "id": "unique-event-id",
  "name": "Ekadashi name",
  "ekadashi_date": "YYYY-MM-DD",
  "dwadashi_date": "YYYY-MM-DD",
  "significance": "Short verified note",
  "katha": "Katha text with source attribution",
  "parana_by_region": {
    "Region or city": "Verified local Parana window with source"
  }
}
```

## Schedule

GitHub Actions checks daily at 6:00 AM IST and 6:30 PM IST. Use **Actions → Sri Ekadashi Seva → Run workflow** to test manually. A hidden marker in recent channel history prevents duplicate posts.
