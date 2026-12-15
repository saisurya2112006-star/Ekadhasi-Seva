# Sri Ekadashi Seva

A Discord automation project for Sri Vaishnava Ekadashi reminders.

## Automatic calendar

The bot reads the Sri Vaishnava (Ramanuja tradition) ICS feed from PujaDeep:
\`https://pujadeep.com/calendar/hyderabad-in-srivaishnava.ics\`

This feed is **calculated for Hyderabad**. Its Parana times must not be presented as universal timings for all of India. The bot displays only the time range (no city name) when the feed supplies a Parana range. If no range is supplied, it skips the Parana message rather than inventing one.

You can override the feed by setting the GitHub Actions variable \`EKADASHI_ICS_URL\` to another city-specific Sri Vaishnava feed URL. Choose the city/region followed by your temple or Acharya's guidance.

## English Kathas

Add stories to \`kathas.json\`. Each entry must have:
- \`story\`: complete English story
- \`source\`: specific text/source reference

The bot will not publish an empty or unsourced Katha. It includes the word count and splits long messages into consecutive parts below Discord's 2,000-character limit.

## GitHub Actions secrets

Under **Settings → Secrets and variables → Actions**, add:
- \`DISCORD_TOKEN\`: bot token (never commit or share it).
- \`DISCORD_CHANNEL_ID\`: announcement channel ID.

Optional variable:
- \`EKADASHI_ICS_URL\`: alternate city-specific Sri Vaishnava ICS feed.

## Discord permissions

Invite the bot with **View Channel**, **Send Messages**, and **Read Message History**. It does not need Administrator permission.

## Schedule

GitHub Actions runs daily at 3:00 AM, 6:00 AM, and 6:00 PM IST. A hidden event marker prevents duplicate announcements.
