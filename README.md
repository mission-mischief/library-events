# mission-mischief/library-events

Monthly scrape of US public library event calendars.

**Live endpoint:** `https://mission-mischief.github.io/library-events/data/events.json`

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

## Detection methods (priority order)

1. **LibCal API** — `libcal.com` in page source → hits public API
2. **Bibliocommons** — `bibliocommons.com` in page source → hits events endpoint
3. **Evanced** — `evanced.info` in page source → hits RSS feed
4. **Communico** — `communico.us` in page source → hits API
5. **ld+json** — Schema.org Event markup fallback
6. **Microdata** — `itemprop=startDate` fallback
7. **Events page follow** — follows `/events` or `/calendar` link and retries

## Schedule

Runs 2AM UTC on the 1st of every month via GitHub Actions.
Manual trigger available via `workflow_dispatch`.

## Source data

Libraries fetched from `missionmischief-libraries` GitHub Pages endpoint.
Only libraries with `website` field populated are scraped (~9,400 of 19,413).
