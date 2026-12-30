from download15 import retrieve
import gzip, csv, datetime
from functools import lru_cache
from registry import *
stop = lru_cache(None)(stop)
lookup = lru_cache(maxsize=100000)(lookup)


def audit_full(source):
    counts = Counter()
    pairs = defaultdict(Counter)
    triples = defaultdict(Counter)
    periods = defaultdict(lambda: defaultdict(set))
    profiles = defaultdict(Counter)

    def add(key, legs, h):
        a, b, c = legs
        pair = tuple(sorted((a, c)))
        pairs[key][pair] += 1
        triples[key][a, b, c] += 1
        periods[key][pair].add(h)
        profiles[key][h] += 1
    with gzip.open(source, 'rt', encoding='latin1', newline='') as f:
        header = next(f).rstrip('\r\n').split('|')
        col = {v: k for k, v in enumerate(header)}
        fields = [[col[f'{name}_{i}'] for name in ['tipo_transporte', 'srv', 'paradero_subida', 'paradero_bajada', 'tiempo_subida', 'tiempo_bajada']] for i in range(1, 5)]
        for row in f:
            if not row.strip():
                continue
            v = row.rstrip('\r\n').split('|')
            assert len(v) == len(header)
            n = int(v[col['n_etapas']])
            assert 1 <= n <= 4
            counts['rows'] += 1
            counts['n' + str(n)] += 1
            if n < 3:
                continue
            counts['long'] += 1
            h = int(v[col['tiempo_inicio_viaje']][11:13])
            if not v[col['tiempo_inicio_viaje']].startswith('2026-04-15'):
                counts['overnight'] += 1
            bus = []
            matched = []
            tm = []
            modes = []
            services = []
            stops_ok = []
            for idx in fields[:n]:
                mode, s, a, b, t0, t1 = (v[x].strip() for x in idx)
                modes.append(mode)
                services.append(s)
                bus.append(mode in ('1', '3'))
                tm.extend([t0, t1])
                if not bus[-1]:
                    matched.append(None)
                    stops_ok.append(False)
                    continue
                u, w = (stop(a), stop(b))
                stops_ok.append(bool(u and w))
                matched.append(lookup(s, u, w, 'LJ'))
            if all(bus):
                counts['bus'] += 1
                counts['bus_stops'] += int(all(stops_ok))
                if all(matched):
                    counts['bus_join'] += 1
                    counts['joined' + str(n)] += 1
                    ok = all((t not in ('', '-') for t in tm)) and sorted(tm) == tm
                    counts['chronology'] += int(ok)
                    if len(set(matched[:3])) == 3:
                        add('bus', matched[:3], h)
                        if n == 3:
                            add('exact3', matched, h)
                        if ok:
                            add('time', matched[:3], h)
                        if set(modes) == {'1'}:
                            add('bare', matched[:3], h)
                            if all((re.fullmatch('T\\d+ 00[IR]', normspaces(s)) for s in services)):
                                add('strict', matched[:3], h)
                        if 7 <= h < 10:
                            add('peak', matched[:3], h)
            elif n == 3 and bus[0] and (not bus[1]) and bus[2]:
                counts['mixed'] += 1
                if matched[0] and matched[2]:
                    counts['mixed_join'] += 1
                    if matched[0] != matched[2]:
                        add('mixed', [matched[0], modes[1], matched[2]], h)
                        if modes[1] == '2':
                            add('middle2', [matched[0], modes[1], matched[2]], h)
            if counts['rows'] == 9680:
                print('prefix', counts, flush=True)
    stats = []
    for key in pairs:
        freq = pairs[key]
        tri = triples[key]
        stats.append(dict(
            group=key,
            rows=sum(freq.values()),
            pairs=len(freq),
            triples=len(tri),
            triple2=sum((a >= 2 for a in tri.values())),
            triple10=sum((a >= 10 for a in tri.values())),
            max_triple=max(tri.values()),
            max_pair=max(freq.values()),
            hours2=sum((len(v) >= 2 for v in periods[key].values())),
            **{'atleast' + str(k): sum((a >= k for a in freq.values())) for k in (2, 3, 5, 10, 20, 30, 50, 100)},
        ))
    print(counts)
    o = pd.DataFrame(stats)
    print(o.to_string(index=False))
    o.to_csv('daily_repeat.csv', index=False)
    pd.DataFrame(profiles).fillna(0).astype(int).sort_index().to_csv('hours.csv', index_label='hour')
    Path('daily_counts.json').write_text(json.dumps(counts, indent=2))


if __name__ == '__main__':
    audit_full(retrieve())
