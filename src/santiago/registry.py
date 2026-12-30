import json
from remote import *
from collections import defaultdict, Counter
import xml.etree.ElementTree as ET, re


def table(file, sheet=1):
    with zipfile.ZipFile(file) as z:
        strings = [''.join(t.itertext()) for t in ET.fromstring(z.read('xl/sharedStrings.xml'))]
        with z.open(f'xl/worksheets/sheet{sheet}.xml') as f:
            for _, row in ET.iterparse(f):
                if not row.tag.endswith('}row'):
                    continue
                values = {}
                for c in row:
                    v = c.find('{*}v')
                    if v is not None:
                        values[re.sub('[0-9]+', '', c.get('r'))] = strings[int(v.text)] if c.get('t') == 's' else v.text
                if values:
                    yield values
                row.clear()


def norm(s):
    return ''.join(s.upper().split())


z = gt()


def gtfs(s, cols=None):
    return pd.read_csv(z.open(s + '.txt'), dtype=str, keep_default_na=False, usecols=cols)


cal = gtfs('calendar')
exc = gtfs('calendar_dates')
assert not exc.date.between('20260413', '20260417').any()
print(cal.to_string(index=False))
st = set(gtfs('stops').stop_id)
r = gtfs('routes')
tr = gtfs('trips').merge(r[r.route_type == '3'], on='route_id')
tt = gtfs('stop_times', ['trip_id', 'stop_id', 'stop_sequence'])
tt.stop_sequence = tt.stop_sequence.astype(int)
seq = tt.sort_values('stop_sequence', kind='stable').groupby('trip_id').stop_id.agg(tuple).to_dict()
lines = defaultdict(set)
for v in tr.itertuples():
    if v.service_id not in ('L', 'LJ', 'V'):
        continue
    way = v.trip_id.split('-')[-3]
    if way not in ('I', 'R'):
        continue
    for daytype in ['LJ', 'V'] if v.service_id == 'L' else [v.service_id]:
        lines[daytype, norm(v.route_short_name), way].add(seq[v.trip_id])


print('gtfs', len(st), len(r), len(tr), len(lines), len(tt))
stops = defaultdict(set)
codes = defaultdict(set)
for f, link in json.load(open('links.json')).items():
    if not Path(f).exists():
        res = requests.get(link, timeout=80)
        res.raise_for_status()
        Path(f).write_bytes(res.content)
    for a in table(f):
        if not {'B', 'C', 'D', 'G', 'H'} <= a.keys():
            continue
        if norm(a['D'])[0:1] not in ('I', 'R'):
            continue
        stops[norm(a['G'])].add(norm(a['H']))
        codes[norm(a['B']), norm(a['D'])[0]].add(norm(a['C']))


print('mapping', len(stops), len(codes))


def stop(s):
    vals = stops.get(norm(s), set()) & st
    return next(iter(vals)) if len(vals) == 1 else None


def lookup(s, a, b, dt):
    # Test route family, not vehicle or exact run. Ignore numeric variant.
    m = re.fullmatch('T(\\d+)(?: ([A-Z])\\d)? (\\d\\d)([IR])', normspaces(s))
    if not m or not a or (not b) or (a == b):
        return None
    base, suffix, variant, way = m.groups()
    good = set()
    for line in codes.get((base + (suffix or ''), way), set()):
        for path in lines.get((dt, line, way), []):
            if a in path and b in path[path.index(a) + 1:]:
                good.add(line)
    if len(good) == 1:
        return next(iter(good))


def normspaces(s):
    return ' '.join(s.upper().split())
