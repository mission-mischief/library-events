"""
Transform library_events_raw.csv -> data/events.json
- Uses exact library lat/lng (not city centroid)
- Drops rows with no name or no startDate
- Deduplicates by name+lib_id+startDate
- Output schema matches city-events for game engine compatibility
"""

import csv
import json
import os
import re
from urllib.parse import quote_plus

RAW_IN = 'library_events_raw.csv'
OUTPUT = 'data/events.json'


def maps_url(location, city, state):
    query = location or f'{city}, {state}'
    return 'https://www.google.com/maps/search/?api=1&query=' + quote_plus(query)


def normalize_date(d):
    """Best-effort ISO date normalization."""
    if not d:
        return None
    d = d.strip()
    # Already ISO-ish
    if re.match(r'\d{4}-\d{2}-\d{2}', d):
        return d[:19]  # trim to datetime if needed
    return d


def main():
    events = []
    seen = set()
    skipped = 0

    with open(RAW_IN, newline='', encoding='utf-8') as f:
        for i, row in enumerate(csv.DictReader(f)):
            name = row['name'].strip()
            start = normalize_date(row['startDate'])

            if not name or not start:
                skipped += 1
                continue

            # Deduplicate
            key = (row['lib_id'], name.lower(), start[:10])
            if key in seen:
                skipped += 1
                continue
            seen.add(key)

            lat = float(row['lat']) if row['lat'] else None
            lng = float(row['lng']) if row['lng'] else None

            if lat is None or lng is None:
                skipped += 1
                continue

            location = row['location'].strip() or None

            events.append({
                'id':        f"libevt_{row['lib_id']}_{i:05d}",
                'lib_id':    row['lib_id'],
                'name':      name,
                'startDate': start,
                'endDate':   normalize_date(row['endDate']) or None,
                'location':  location,
                'address':   location,
                'lat':       lat,
                'lng':       lng,
                'city':      row['city'],
                'state':     row['state'],
                'lib_name':  row['lib_name'],
                'maps_url':  maps_url(location, row['city'], row['state']),
                'event_url': row['event_url'].strip() or None,
                'source':    row['method'],
            })

    os.makedirs('data', exist_ok=True)
    with open(OUTPUT, 'w', encoding='utf-8') as f:
        json.dump(events, f, indent=2)

    print(f'Events written: {len(events):,} -> {OUTPUT}')
    print(f'Skipped:        {skipped}')

    # Method breakdown
    methods = {}
    for e in events:
        methods[e['source']] = methods.get(e['source'], 0) + 1
    for method, count in sorted(methods.items(), key=lambda x: -x[1]):
        print(f'  {method}: {count}')


if __name__ == '__main__':
    main()
