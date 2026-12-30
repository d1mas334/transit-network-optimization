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


out = []
stats = []
combos = Counter()
triples = Counter()
for d in range(13, 18):
    df = day(d)
    count = Counter()
    dt = 'V' if d == 17 else 'LJ'
    assert set(df.n_etapas) <= set('1234')
    for v in df.itertuples():
        n = int(v.n_etapas)
        long = n >= 3
        bus = []
        matched = []
        stopok = []
        tm = []
        bare = []
        ends = []
        count['rows'] += 1
        count['zone_od'] += int(v.zona_inicio_viaje.isdigit() and v.zona_fin_viaje.isdigit() and (int(v.zona_inicio_viaje) > 0) and (int(v.zona_fin_viaje) > 0))
        count['n' + str(n)] += 1
        for i in range(1, n + 1):

            def field(name):
                return getattr(v, name + '_' + str(i)).strip()
            mode = field('tipo_transporte')
            s = field('srv')
            a = field('paradero_subida')
            b = field('paradero_bajada')
            ends.append((a, b))
            bus.append(mode in ['1', '3'])
            bare.append(mode == '1')
            tm.extend([field('tiempo_subida'), field('tiempo_bajada')])
            if not bus[-1]:
                matched.append(None)
                stopok.append(False)
                continue
            count['bus_legs'] += 1
            u, w = (stop(a), stop(b))
            stopok.append(bool(u and w))
            matched.append(lookup(s, u, w, dt))
            count['direct'] += int(a in st and b in st)
            count['both_raw'] += int(a not in ('', '-') and b not in ('', '-'))
            count['both_mapped'] += int(stopok[-1])
            count['line_order'] += int(bool(matched[-1]))
        if all(bus):
            count['allbus'] += 1
            if all(matched):
                count['allbus_join'] += 1
        if long:
            count['long'] += 1
            count['long_od'] += int(all((s not in ('', '-') for s in [v.paradero_inicio_viaje, v.paradero_fin_viaje])))
            count['long_ends'] += int(ends[0][0] not in ('', '-') and ends[-1][1] not in ('', '-'))
            count['long_complete'] += int(all((a not in ('', '-') and b not in ('', '-') for a, b in ends)))
            count['long_mixed'] += int(bus[0] and bus[-1] and (not all(bus)))
            count['long_mixed_join'] += int(bool(matched[0] and matched[-1] and (not all(bus))))
            if all(bus):
                count['long_bus'] += 1
                count['long_bare'] += int(all(bare))
                count['long_bus_stops'] += int(all(stopok))
                if all(matched):
                    count['long_bus_join'] += 1
                    count['join_exactly3'] += int(n == 3)
                    count['join_standard'] += int(all((re.fullmatch('T\\d+ 00[IR]', normspaces(getattr(v, 'srv_' + str(i)))) for i in range(1, n + 1))))
                    count['join_strict'] += int(all(bare) and all((re.fullmatch('T\\d+ 00[IR]', normspaces(getattr(v, 'srv_' + str(i)))) for i in range(1, n + 1))))
                    count['long_bare_join'] += int(all(bare))
                    count['long_bus_time'] += int(all((x not in ('', '-') for x in tm)) and sorted(tm) == tm)
                    count['three_distinct'] += int(len(set(matched[:3])) == 3)
                    if len(set(matched[:3])) == 3:
                        combos[tuple(sorted([matched[0], matched[2]]))] += 1
                        triples[tuple(matched[:3])] += 1
        if n == 3 and bus[0] and (not bus[1]) and bus[2]:
            count['bmb'] += 1
            count['bmb_join'] += int(bool(matched[0] and matched[2]))
        if bare[0] and v.tv1.isdigit() and (tm[0] != '-') and (tm[1] != '-'):
            import datetime
            diff = (datetime.datetime.fromisoformat(tm[1]) - datetime.datetime.fromisoformat(tm[0])).total_seconds()
            if diff > 0:
                count['timed'] += 1
                count['seconds'] += int(abs(int(v.tv1) - diff) <= 1)
    out.append(dict(day=d, **count))


o = pd.DataFrame(out).fillna(0).astype(int)
o.to_csv('santiago.csv', index=False)
print(o.sum().to_string())
print(o[['day', 'rows', 'long', 'long_bus', 'long_bus_join', 'three_distinct']])
info = {k: [len(c), sum((t >= 2 for t in c.values())), max(c.values(), default=0)] for k, c in [('pairs', combos), ('triples', triples)]}
print(info)
Path('repeat.json').write_text(json.dumps(info))
