# Sri Vaishnava Utsava Seva

An independent Discord announcement workflow for Sri Vaishnava festivals, Āḻvār and Ācārya Thirunakṣatrams, and verified temple utsavams.

## Separation from Sri Ekadashi Seva

This workflow uses `festival_bot.py`, `festivals.json`, and its own GitHub Actions workflow. It does not modify or replace `bot.py`, `calendar.json`, `kathas.json`, or the existing Ekadashi workflow.

Ekadashi and Dwadashi observances are excluded. They remain the responsibility of Sri Ekadashi Seva.

## Announcement schedule

- Previous-day reminder: 6:00 PM IST.
- Festival-day announcement: 6:00 AM IST.
- GitHub Actions may start a few minutes later than the scheduled time.

A hidden marker is posted after each announcement to reduce duplicates.

## Add a reviewed event

Add an object to the `events` array in `festivals.json`:

```json
{
  "id": "ramanuja-thirunakshatram-2027-region",
  "name": "Śrī Rāmānuja Thirunakṣatram",
  "date": "2027-05-01",
  "category": "Ācārya Thirunakṣatram",
  "significance": "A short, verified explanation of the observance.",
  "announcement": "Optional additional devotional information.",
  "source_name": "Name of the Sri Vaishnava Panchangam or institution",
  "source_url": "https://example.org/calendar"
}
```

Replace the example date and source with verified details before publishing. Do not use an example record as a real calendar entry.

## Date verification policy

Festival dates can differ by region, temple tradition, and Panchangam. Use a Sri Vaishnava (Ramanuja tradition) Panchangam or the relevant Divya Desam/Ācārya institution's official calendar. Record the region in the event name or announcement whenever relevant. Do not invent dates or Parana timings.

## GitHub setup

The existing repository secrets are reused:
- `DISCORD_TOKEN`
- `DISCORD_CHANNEL_ID`

No new token or secret is required if the same Discord bot and channel are intended.

To test, open **Actions → Sri Vaishnava Utsava Seva → Run workflow**. A test message is sent; it does not publish calendar events.

## Run locally

```bash
pip install -r requirements.txt
python festival_bot.py
```

Set `DISCORD_TOKEN` and `DISCORD_CHANNEL_ID` as environment variables first.
