"""Compile the SYTRAL GTFS for Rhône Rush without modifying the source.

Usage from the repository root: python -B scripts/geo/tcl_schedule.py [--check].
The SW corner/limits below are the game's projected world bounds (in metres).
No vehicle positions or credentials are read by this compiler.
"""
from argparse import ArgumentParser
from base64 import b64encode
from collections import Counter, defaultdict
from csv import DictReader
from datetime import datetime, timedelta
from hashlib import sha256
from io import TextIOWrapper
import json
import os
from pathlib import Path
import zlib
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
CACHE = Path(os.environ.get('LYON_TIMETABLES', 'F:/lyon-work/timetables'))
GTFS = 'https://download.data.grandlyon.com/files/rdata/tcl_sytral.tcltheorique/GTFS_TCL.ZIP'
CATALOG = 'https://transport.data.gouv.fr/datasets/horaires-theoriques-du-reseau-transports-en-commun-lyonnais'
LICENCE = 'https://data.grandlyon.com/portail/fr/assets/licences/Licence_mobilit%C3%A9s_V_02_2021.pdf'
DAYS = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
DAY = timedelta(days=1)


def pack(value):
    data = json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode()
    return b64encode(zlib.compress(data, 9)).decode('ascii')


def iso(d):
    return datetime.strptime(d, '%Y%m%d').date()


def local(lon, lat):
    return (float(lon) - 4.83365) * 77800, (45.7578 - float(lat)) * 111140


def inside(x, z):
    return -5760 <= x < 7200 and -5760 <= z < 7680


def rows(archive, name):
    with archive.open(name+'.txt') as stream:
        text = TextIOWrapper(stream, encoding='utf-8-sig', newline='')
        yield from DictReader(text)


def read_source(file, source, check_url=None):
    info = json.loads(source.read_text(encoding='utf-8'))
    if check_url and info['url'] != check_url:
        raise ValueError(f'Unexpected source for {file.name}')
    if info['sha256'] != sha256(file.read_bytes()).hexdigest():
        raise ValueError(f'Bad checksum on {file.name}')
    return info


def service_masks(calendar, exceptions, first, last):
    """Expand regular service *before* applying both types of exceptions."""
    dates = [first + DAY*d for d in range((last-first).days+1)]
    masks = defaultdict(int)
    for row in calendar:
        start, end = iso(row['start_date']), iso(row['end_date'])
        masks[row['service_id']] |= sum(
            1 << i for i,d in enumerate(dates)
            if start <= d <= end and row[DAYS[d.weekday()]] == '1')
    for row in exceptions:
        i = (iso(row['date'])-first).days
        sid = row['service_id']
        masks.setdefault(sid, 0)
        if not 0 <= i < len(dates):
            continue
        if row['exception_type'] == '1':
            masks[sid] |= 1 << i
        elif row['exception_type'] == '2':
            masks[sid] &= ~(1 << i)
        else:
            raise ValueError('Unknown GTFS calendar exception')
    return masks


def seconds(t):
    hour, minute, second = map(int,t.split(':'))
    if not (0 <= hour < 48 and 0 <= minute < 60 and 0 <= second < 60):
        raise ValueError(f'Bad GTFS service time {t}')
    return (hour*60+minute)*60+second


def load_calls(archive, platforms, trips):
    stats = Counter()
    calls = defaultdict(list)
    last = {}
    # stop_times is not ordered by trip. Filter outside city bounds early
    # and keep the provider's stop_sequence, never the order in the file.
    for row in rows(archive, 'stop_times'):
        tid = row['trip_id']
        seq = int(row['stop_sequence'])
        last[tid] = max(seq,last.get(tid,-1))
        platform = platforms.get(row['stop_id'])
        if platform is None:
            continue
        stats['insideCalls'] += 1
        if tid not in trips:
            continue
        if row.get('stop_headsign'):
            raise ValueError('Stop-specific direction needs a new pattern')
        pick, drop = int(row.get('pickup_type') or 0), int(row.get('drop_off_type') or 0)
        if pick not in (0,1) or drop not in (0,1):
            raise ValueError('On-demand stop flags need explicit handling')
        a, b = seconds(row['arrival_time']), seconds(row['departure_time'])
        if b < a:
            raise ValueError('Departure before arrival')
        calls[tid].append((seq,platform*4 + pick + 2*drop,a,b))
    # Several routes (including F2) use pickup_type=0 even at the last
    # stop. There is no onward departure there. Check the original sequence
    # so a bus that leaves the map still serves its final visible stop.
    for tid,items in calls.items():
        for i,(seq,flags,a,b) in enumerate(items):
            if seq == last[tid] and not flags & 1:
                items[i] = seq, flags | 1, a, b
                stats['arrivalOnlyTermini'] += 1
    return calls, stats


def patterns(calls, trips, stats):
    # A timetable is stored as patterns of stops, repeated exact running
    # times, then departure seconds and their service calendars. No rounding.
    lines = defaultdict(lambda: defaultdict(lambda: defaultdict(dict)))
    for tid, stops in calls.items():
        rid, direction, headsign, days = trips[tid]
        stops.sort()
        sequence, offsets, dwell = [], [], []
        base, prev, last = stops[0][2], stops[0][2], None
        for seq, flags, arrival, departure in stops:
            if arrival < prev or (last is not None and seq <= last):
                raise ValueError(f'Unordered times or stops in trip {tid} at {seq}')
            sequence.append(flags)
            offsets.append(arrival-prev)
            if departure > arrival:
                dwell.extend((len(offsets)-1, departure-arrival))
            prev, last = arrival, seq
        key = (direction,headsign,tuple(sequence))
        starts = lines[rid][key][tuple(offsets[1:]),tuple(dwell)]
        # Multiple service IDs can publish the same sequence/time, e.g.
        # ordinary and holiday calendars. Disjoint dates share one slot.
        prior = starts.get(base, 0)
        if prior:
            stats['shared'] += 1
            if days & prior:
                stats['duplicateTripDays'] += (days & prior).bit_count()
        starts[base] = prior | days
        stats['activeCalls'] += len(stops)
        stats['activeTripDays'] += days.bit_count()
    return lines


def departure_rows(entries, calendars):
    # Each departure references a calendar only once. Sorted, first-order
    # seconds delta encoding keeps the high-frequency metro lines compact.
    start = 0
    values = []
    for sec, days in sorted(entries.items()):
        values.extend((sec-start, calendars.setdefault(days,len(calendars))))
        start = sec
    return values


def encode_line(data, calendars, uses, line, stats):
    patterns = []
    for (direction,headsign,sequence), curves in sorted(data.items()):
        for flag in sequence:
            uses[flag//4].add(line)
        rows = []
        for (offsets, dwell), entries in sorted(curves.items()):
            starts = departure_rows(entries,calendars)
            rows.extend((offsets, dwell, starts))
            stats['departureRows'] += len(entries)
            stats['calls'] += len(entries)*len(sequence)
            stats['tripDays'] += sum(v.bit_count() for v in entries.values())
            stats['callDays'] += sum(v.bit_count() for v in entries.values()) * len(sequence)
            stats['maxSeconds'] = max(stats['maxSeconds'],max(entries)+sum(offsets))
        patterns.append([direction,headsign,sequence,rows])
        stats['patterns'] += 1
        stats['curves'] += len(curves)
    return pack(patterns)


def platform_index(stops, platforms, uses):
    stations = {}
    places = []
    for key in platforms:
        s = stops[key]
        parent = s.get('parent_station') or key
        p = stops.get(parent,s)
        name = p['stop_name'].strip()
        x,z = local(s['stop_lon'],s['stop_lat'])
        if parent not in stations:
            stations[parent] = [len(stations),name]
        label = s['stop_name'].strip()
        places.append([key,stations[parent][0],round(x*10),round(z*10),
                       sorted(uses[platforms[key]]),label if label != name else ''])
    return [[key,name] for key,(_,name) in stations.items()],places


def publish(path, text, check):
    if check:
        if path.read_text(encoding='utf-8') != text:
            raise ValueError(f'{path} does not match local data')
    else:
        path.parent.mkdir(exist_ok=True,parents=True)
        tmp = path.with_suffix('.tmp')
        tmp.write_text(text,encoding='utf-8',newline='\n')
        tmp.replace(path)


def javascript(path, title, source, data, check):
    text = '// '+title+'\n'
    text += 'export const source = '+json.dumps(source,ensure_ascii=False,indent=2)+'\n'
    for name,value in data.items():
        text += 'export const '+name+' = '+json.dumps(value,separators=(',',':'),ensure_ascii=False)+'\n'
    print(path.name, len(text.encode()), 'bytes')
    publish(path,text,check)


def compile_feed(work, target, check=False):
    file = work/'GTFS_TCL.zip'
    source = read_source(file,work/'GTFS_TCL.zip.json',GTFS)
    with ZipFile(file) as archive:
        if 'frequencies.txt' in archive.namelist():
            raise ValueError('Frequency service is not a fixed departure')
        if any(agency['agency_timezone']!='Europe/Paris' for agency in rows(archive,'agency')):
            raise ValueError('Unexpected agency timezone')
        feed = next(rows(archive,'feed_info'))
        first,last = iso(feed['feed_start_date']),iso(feed['feed_end_date'])
        if first>last or (last-first).days>366:
            raise ValueError('Unexpected validity interval')
        masks = service_masks(rows(archive,'calendar'),rows(archive,'calendar_dates'),first,last)
        stops = {s['stop_id']:s for s in rows(archive,'stops')}
        ids = sorted(key for key,s in stops.items() if s['location_type'] in ('','0')
                     and inside(*local(s['stop_lon'],s['stop_lat'])))
        platforms = {s:n for n,s in enumerate(ids)}
        routes = {route['route_id']:route for route in rows(archive,'routes')}
        trips = {}
        for r in rows(archive,'trips'):
            service = r['service_id']
            if service not in masks:
                raise ValueError('Missing service calendar')
            if not masks[service]:
                continue
            trips[r['trip_id']] = (r['route_id'], int(r['direction_id'] or -1),
                                  r['trip_headsign'].strip(),masks[service])
        calls, stats = load_calls(archive,platforms,trips)
        print('GTFS', first, last, 'trips inside', len(calls),flush=True)
        source['issue'] = '-'.join(f'{v:02d}' for v in archive.getinfo('feed_info.txt').date_time[:3])
    lines = patterns(calls,trips,stats)
    uses = defaultdict(set)
    calendars = {}
    catalogue, schedules = [], []
    for n,rid in enumerate(sorted(lines)):
        r = routes[rid]
        catalogue.append([rid,r['route_short_name'],r['route_long_name'],int(r['route_type']),
                          r['route_color'],r['route_text_color']])
        schedules.append(encode_line(lines[rid], calendars, uses, n, stats))
    words = [[(mask>>i)&0xffffffff for i in range(0,(last-first).days+1,32)] for mask in calendars]
    stations,places = platform_index(stops, platforms, uses)
    for p in places:
        if not p[4]:
            stats['withoutDates'] += 1
    stats.update({'stations':len(stations),'platforms':len(places),'routes':len(lines),
                  'calendars':len(words),'trips':len(calls)})
    if stats['tripDays']+stats['duplicateTripDays']!=stats['activeTripDays']:
        raise ValueError('Lost calendar dates')
    print(dict(stats))
    source.update({'publisher':'SYTRAL Mobilités · TCL', 'licence':'Licence Mobilités',
                   'terms':LICENCE, 'catalogue':CATALOG, 'from':first.isoformat(),'to':last.isoformat(),
                   'timezone':'Europe/Paris','coverage':dict(stats)})
    javascript(target, 'GTFS TCL · Licence Mobilités · scripts/geo/tcl_schedule.py',source,
               {'directory':pack([catalogue,stations,places,words]), 'schedules':schedules},check)
    return catalogue


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--cache',type=Path,default=CACHE)
    parser.add_argument('--output',type=Path,default=ROOT/'src/map/timetable.js')
    args=parser.parse_args()
    compile_feed(args.cache,args.output,args.check)
