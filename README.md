# missionmischief-library-events

Monthly scrape of US public library event calendars for [Mission Mischief](https://missionmischief.online) — powering missions at library events across the US.

## Data Feed

```
https://mission-mischief.github.io/library-events/data/events.json
```

<!-- RECORD_COUNT_START -->
**Total records: 7,137** — last updated 2026-12-21
<!-- RECORD_COUNT_END -->

## Schema

```json
{
  "id": "libevt_lib_ca_riverside_001_00042",
  "lib_id": "lib_ca_riverside_001",
  "lib_name": "Riverside Public Library",
  "name": "Story Time for Kids",
  "startDate": "2025-02-01T10:00:00",
  "endDate": "2025-02-01T11:00:00",
  "location": "Children's Room",
  "address": "Children's Room",
  "lat": 33.9806,
  "lng": -117.3755,
  "city": "Riverside",
  "state": "CA",
  "maps_url": "https://www.google.com/maps/search/?api=1&query=...",
  "event_url": "https://library.example.com/events/123",
  "source": "libcal_api"
}
```

## How It Works

Triggered automatically after the **Refresh Libraries Data** workflow completes successfully — ensuring `lib_id` references always match current library IDs. Falls back to a monthly schedule on the 1st of each month.

Scrapes library websites for event calendars using platform detection (priority order):

1. **LibCal API** — `libcal.com` in page source → hits public API
2. **Bibliocommons** — `bibliocommons.com` in page source → hits events endpoint
3. **Evanced** — `evanced.info` in page source → hits RSS feed
4. **Communico** — `communico.us` in page source → hits API
5. **ld+json** — Schema.org Event markup fallback
6. **Microdata** — `itemprop=startDate` fallback
7. **Events page follow** — follows `/events` or `/calendar` link and retries

## Refresh Schedule

Fires automatically after `missionmischief-libraries` refreshes (weekly).
Also runs 2AM UTC on the 1st of every month as a fallback.
Manual trigger available via `workflow_dispatch`.

## Local Development

```bash
pip install requests beautifulsoup4 lxml
python scripts/fetch_library_events.py
python scripts/transform.py
```

## Data Source

Library locations sourced from [missionmischief-libraries](https://mission-mischief.github.io/libraries/data/libraries.json).
Event data scraped from individual library websites.

## License

Copyright (c) 2026 Loyal9 LLC. MIT License — see [LICENSE](./LICENSE) for details.
