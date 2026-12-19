"""
Phase 1 — Scrape library websites for events
Detects calendar platform from page source:
  - LibCal (libcal.com embed or API)
  - Bibliocommons (bibliocommons.com)
  - Evanced (evanced.info)
  - Communico (communico.us)
  - ld+json / microdata fallback

Input:  libraries.json (from missionmischief-libraries GitHub Pages)
Output: library_events_raw.csv, library_events_no_signal.csv

Run: python scripts/fetch_library_events.py
"""

import csv
import json
import re
import time
import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse, urljoin, quote_plus

LIBRARIES_URL = 'https://mission-mischief.github.io/libraries/data/libraries.json'
OUTPUT        = 'library_events_raw.csv'
NO_SIGNAL     = 'library_events_no_signal.csv'
TIMEOUT       = 12
DELAY         = 0.4

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (compatible; MissionMischief-Crawler/1.0; +https://missionmischief.online)'
}

OUTPUT_FIELDS = [
    'lib_id', 'lib_name', 'city', 'state', 'lat', 'lng',
    'name', 'startDate', 'endDate', 'location', 'event_url', 'method'
]
NO_SIG_FIELDS = ['lib_id', 'lib_name', 'city', 'state', 'website', 'status']


# ── platform detectors ────────────────────────────────────────────────────────

def detect_platform(html, base_url):
    """Return platform name or None."""
    if 'libcal.com' in html:
        return 'libcal'
    if 'bibliocommons.com' in html:
        return 'bibliocommons'
    if 'evanced.info' in html or 'evancedsolutions.com' in html:
        return 'evanced'
    if 'communico.us' in html:
        return 'communico'
    return None


# ── LibCal ────────────────────────────────────────────────────────────────────

LIBCAL_SUBDOMAIN = re.compile(r'https?://([a-z0-9\-]+)\.libcal\.com', re.I)
LIBCAL_IID       = re.compile(r'libcal\.com/calendar/(\d+)', re.I)

def scrape_libcal(html, base_url):
    """Hit LibCal public API if we can find the subdomain + calendar ID."""
    events = []

    # Find subdomain
    m = LIBCAL_SUBDOMAIN.search(html)
    if not m:
        return events
    subdomain = m.group(1)

    # Find calendar ID (optional — without it we get all calendars)
    cal_id = ''
    m2 = LIBCAL_IID.search(html)
    if m2:
        cal_id = m2.group(1)

    api = f'https://{subdomain}.libcal.com/api/1.1/events'
    params = {'limit': 100, 'cal_id': cal_id} if cal_id else {'limit': 100}

    try:
        r = requests.get(api, params=params, headers=HEADERS, timeout=TIMEOUT)
        if r.status_code != 200:
            return events
        data = r.json()
        for ev in data.get('events', []):
            events.append({
                'name':      ev.get('title', '').strip(),
                'startDate': ev.get('start', ''),
                'endDate':   ev.get('end', ''),
                'location':  ev.get('location', {}).get('name', '') if isinstance(ev.get('location'), dict) else '',
                'event_url': ev.get('url', {}).get('public', '') if isinstance(ev.get('url'), dict) else '',
                'method':    'libcal_api',
            })
    except Exception:
        pass

    return events


# ── Bibliocommons ─────────────────────────────────────────────────────────────

BIBLIO_SUBDOMAIN = re.compile(r'https?://([a-z0-9\-]+)\.bibliocommons\.com', re.I)

def scrape_bibliocommons(html, base_url):
    events = []
    m = BIBLIO_SUBDOMAIN.search(html)
    if not m:
        return events
    subdomain = m.group(1)

    api = f'https://{subdomain}.bibliocommons.com/v2/events'
    try:
        r = requests.get(api, headers={**HEADERS, 'Accept': 'application/json'}, timeout=TIMEOUT)
        if r.status_code != 200:
            return events
        data = r.json()
        for ev in data.get('events', data.get('items', [])):
            events.append({
                'name':      ev.get('title', ev.get('name', '')).strip(),
                'startDate': ev.get('start_date', ev.get('startDate', '')),
                'endDate':   ev.get('end_date', ev.get('endDate', '')),
                'location':  ev.get('branch', {}).get('name', '') if isinstance(ev.get('branch'), dict) else '',
                'event_url': ev.get('url', ''),
                'method':    'bibliocommons_api',
            })
    except Exception:
        pass

    return events


# ── Evanced ───────────────────────────────────────────────────────────────────

EVANCED_BASE = re.compile(r'https?://([a-z0-9\-\.]+evanced\.info[^\s"\']*)', re.I)

def scrape_evanced(html, base_url):
    events = []
    m = EVANCED_BASE.search(html)
    if not m:
        return events

    # Evanced RSS feed is the most reliable public endpoint
    parsed = urlparse('https://' + m.group(1).lstrip('https://').lstrip('http://'))
    rss_url = f'{parsed.scheme}://{parsed.netloc}/evanced/lib/eventsrss.asp'

    try:
        r = requests.get(rss_url, headers=HEADERS, timeout=TIMEOUT)
        if r.status_code != 200:
            return events
        soup = BeautifulSoup(r.text, 'xml')
        for item in soup.find_all('item')[:50]:
            title = item.find('title')
            pubdate = item.find('pubDate')
            link = item.find('link')
            loc = item.find('location') or item.find('ev:location')
            events.append({
                'name':      title.get_text(strip=True) if title else '',
                'startDate': pubdate.get_text(strip=True) if pubdate else '',
                'endDate':   '',
                'location':  loc.get_text(strip=True) if loc else '',
                'event_url': link.get_text(strip=True) if link else '',
                'method':    'evanced_rss',
            })
    except Exception:
        pass

    return events


# ── Communico ─────────────────────────────────────────────────────────────────

COMMUNICO_TENANT = re.compile(r'communico\.us/([a-z0-9\-]+)', re.I)

def scrape_communico(html, base_url):
    events = []
    m = COMMUNICO_TENANT.search(html)
    if not m:
        return events
    tenant = m.group(1)

    api = f'https://www.communico.us/{tenant}/api/events'
    try:
        r = requests.get(api, headers=HEADERS, timeout=TIMEOUT)
        if r.status_code != 200:
            return events
        data = r.json()
        for ev in data.get('data', data.get('events', [])):
            events.append({
                'name':      ev.get('title', '').strip(),
                'startDate': ev.get('startDate', ev.get('start', '')),
                'endDate':   ev.get('endDate', ev.get('end', '')),
                'location':  ev.get('location', ev.get('room', '')),
                'event_url': ev.get('url', ''),
                'method':    'communico_api',
            })
    except Exception:
        pass

    return events


# ── ld+json / microdata fallback ──────────────────────────────────────────────

def scrape_ldjson(soup, base_url):
    events = []
    EVENT_TYPES = {
        'Event', 'SocialEvent', 'Festival', 'MusicEvent',
        'TheaterEvent', 'EducationEvent', 'ChildrensEvent'
    }
    for tag in soup.find_all('script', type='application/ld+json'):
        try:
            data = json.loads(tag.string or '')
            items = data if isinstance(data, list) else [data]
            for item in items:
                if isinstance(item, dict) and item.get('@type') == 'WebPage':
                    items = item.get('@graph', [])
                for it in (items if isinstance(items, list) else [item]):
                    if not isinstance(it, dict):
                        continue
                    if it.get('@type') not in EVENT_TYPES:
                        continue
                    loc = it.get('location', {})
                    if isinstance(loc, list):
                        loc = loc[0] if loc else {}
                    loc_name = loc.get('name', '') if isinstance(loc, dict) else ''
                    addr = loc.get('address', '') if isinstance(loc, dict) else ''
                    if isinstance(addr, dict):
                        addr = ', '.join(filter(None, [
                            addr.get('streetAddress'),
                            addr.get('addressLocality'),
                            addr.get('addressRegion'),
                        ]))
                    href = it.get('url', it.get('@id', ''))
                    events.append({
                        'name':      it.get('name', '').strip(),
                        'startDate': it.get('startDate', ''),
                        'endDate':   it.get('endDate', ''),
                        'location':  f'{loc_name} {addr}'.strip(),
                        'event_url': href,
                        'method':    'ldjson',
                    })
        except Exception:
            continue
    return events


def scrape_microdata(soup, base_url):
    events = []
    for start in soup.find_all(itemprop='startDate'):
        node = start
        name = loc = end_el = link = None
        for _ in range(8):
            node = node.parent
            if node is None:
                break
            if not name:
                name = node.find(itemprop='name')
            if not loc:
                loc = node.find(itemprop='location') or node.find(itemprop='address')
            if not end_el:
                end_el = node.find(itemprop='endDate')
            if not link:
                link = node.find('a', href=True)
            if name:
                break
        if not name:
            continue
        href = link['href'] if link else ''
        if href and not href.startswith('http'):
            href = urljoin(base_url, href)
        events.append({
            'name':      name.get_text(strip=True),
            'startDate': start.get('datetime') or start.get_text(strip=True),
            'endDate':   (end_el.get('datetime') or end_el.get_text(strip=True)) if end_el else '',
            'location':  loc.get_text(separator=' ', strip=True) if loc else '',
            'event_url': href,
            'method':    'microdata',
        })
    return events


# ── find events page URL ──────────────────────────────────────────────────────

EVENTS_PATTERNS = re.compile(
    r'href=["\']([^"\']*(?:events?|calendar|programs?|happenings)[^"\']*)["\']',
    re.I
)

def find_events_url(soup, base_url):
    """Try to find a dedicated events/calendar page link."""
    for a in soup.find_all('a', href=True):
        href = a['href'].lower()
        if any(kw in href for kw in ['/events', '/calendar', '/programs', '/happenings']):
            full = urljoin(base_url, a['href'])
            if urlparse(full).netloc == urlparse(base_url).netloc:
                return full
    return None


# ── resume helpers ────────────────────────────────────────────────────────────

def already_done(filepath):
    done = set()
    try:
        with open(filepath, newline='', encoding='utf-8') as f:
            for row in csv.DictReader(f):
                done.add(row['lib_id'])
    except FileNotFoundError:
        pass
    return done


# ── scrape one library ────────────────────────────────────────────────────────

def scrape_library(lib):
    website = lib.get('website')
    if not website:
        return None, 'no_website'

    try:
        r = requests.get(website, headers=HEADERS, timeout=TIMEOUT, allow_redirects=True)
        if r.status_code != 200:
            return None, f'HTTP {r.status_code}'
        html = r.text
        soup = BeautifulSoup(html, 'html.parser')
    except Exception as e:
        return None, f'error: {e}'

    # Detect platform
    platform = detect_platform(html, website)

    events = []
    if platform == 'libcal':
        events = scrape_libcal(html, website)
    elif platform == 'bibliocommons':
        events = scrape_bibliocommons(html, website)
    elif platform == 'evanced':
        events = scrape_evanced(html, website)
    elif platform == 'communico':
        events = scrape_communico(html, website)

    # If platform API returned nothing, try ld+json + microdata on homepage
    if not events:
        events = scrape_ldjson(soup, website)
    if not events:
        events = scrape_microdata(soup, website)

    # If still nothing, try following a /events or /calendar link
    if not events:
        events_url = find_events_url(soup, website)
        if events_url and events_url != website:
            try:
                r2 = requests.get(events_url, headers=HEADERS, timeout=TIMEOUT, allow_redirects=True)
                if r2.status_code == 200:
                    soup2 = BeautifulSoup(r2.text, 'html.parser')
                    events = scrape_ldjson(soup2, events_url)
                    if not events:
                        events = scrape_microdata(soup2, events_url)
            except Exception:
                pass

    if not events:
        return None, 'no_signal'

    return events, None


# ── main ──────────────────────────────────────────────────────────────────────

def main():
    print('Fetching libraries.json...')
    r = requests.get(LIBRARIES_URL, headers=HEADERS, timeout=30)
    if r.status_code != 200 or not r.text.strip():
        raise SystemExit(f'Failed to fetch libraries.json: HTTP {r.status_code}\n{r.text[:200]}')
    libraries = r.json()

    # Only libraries with websites
    candidates = [l for l in libraries if l.get('website') and l.get('lat') and l.get('lng')]
    print(f'{len(candidates)} libraries with websites')

    done_raw    = already_done(OUTPUT)
    done_nosig  = already_done(NO_SIGNAL)
    done        = done_raw | done_nosig

    raw_new    = len(done_raw) > 0
    nosig_new  = len(done_nosig) > 0

    raw_f   = open(OUTPUT,    'a', newline='', encoding='utf-8')
    nosig_f = open(NO_SIGNAL, 'a', newline='', encoding='utf-8')
    raw_w   = csv.DictWriter(raw_f,   fieldnames=OUTPUT_FIELDS)
    nosig_w = csv.DictWriter(nosig_f, fieldnames=NO_SIG_FIELDS)

    if not raw_new:
        raw_w.writeheader()
    if not nosig_new:
        nosig_w.writeheader()

    total_events = 0
    total_nosig  = 0

    for i, lib in enumerate(candidates):
        if lib['id'] in done:
            continue

        print(f"[{i+1}/{len(candidates)}] {lib['name']} — {lib['city']}, {lib['state']}")

        events, err = scrape_library(lib)

        if err:
            nosig_w.writerow({
                'lib_id':   lib['id'],
                'lib_name': lib['name'],
                'city':     lib['city'],
                'state':    lib['state'],
                'website':  lib.get('website', ''),
                'status':   err,
            })
            nosig_f.flush()
            print(f'  — {err}')
            total_nosig += 1
        else:
            for ev in events:
                if not ev['name'] or not ev['startDate']:
                    continue
                raw_w.writerow({
                    'lib_id':    lib['id'],
                    'lib_name':  lib['name'],
                    'city':      lib['city'],
                    'state':     lib['state'],
                    'lat':       lib['lat'],
                    'lng':       lib['lng'],
                    **ev,
                })
            raw_f.flush()
            print(f'  + {len(events)} events ({events[0]["method"]})')
            total_events += len(events)

        time.sleep(DELAY)

    raw_f.close()
    nosig_f.close()
    print(f'\nDone. {total_events} events. {total_nosig} libraries with no signal.')
    print(f'Raw    -> {OUTPUT}')
    print(f'No sig -> {NO_SIGNAL}')


if __name__ == '__main__':
    main()
