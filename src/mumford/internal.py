"""Second pilot. From existing starts, no changes to route endpoints."""
from mumford import *
from collections import defaultdict


def actions(lines):
    out = []
    for i, r in enumerate(lines):
        for a in range(len(r) - 2):
            for depth in (1, 2, 3):
                b = a + depth + 1
                if b >= len(r):
                    continue
                used = set(r)
                for path in nx.all_simple_paths(R, r[a], r[b], cutoff=min(5, 15 - len(r) + depth)):
                    if set(path[1:-1]) & used or len(path) < 3:
                        continue
                    new = r[:a] + tuple(path) + r[b + 1:]
                    if len(new) > 14 or len(new) < 6 or cost(new) > 60:
                        continue
                    out.append((i, new, cost(new) - cost(r), frozenset(r[a + 1:b]), frozenset(path[1:-1])))
    return out


def process(z):
    seed = z['seed']
    rng = random.Random(500 + seed)
    L = [tuple((x - 1 for x in r)) for r in z['lines']]
    d0, paths = calc(make(L), pre=True)
    use = np.zeros(n)
    via = defaultdict(float)
    for k, path in enumerate(paths):
        for node in path[1:-1]:
            if node < n:
                use[node] += wt[k]
        legs = [a for a, _ in itertools.groupby((int(x // n - 1) for x in path if x >= n))]
        for i, j in set((tuple(sorted((a, b))) for a, _, b in zip(legs, legs[1:], legs[2:]) if a != b)):
            via[i, j] += wt[k]
    hubs = set(np.argsort(-use, kind='stable')[:10])
    assert min(use[list(hubs)]) > 0
    freq = Counter((x for r in L for x in r))
    acts = actions(L)
    assert len(acts) == len(set(((a[0], a[1]) for a in acts)))
    # Sample feasible changes, independent of passenger benefit.
    valid = [a for a in acts if all((freq[x] >= 2 for x in a[3]))]
    print('seed', seed, 'actions', len(acts), len(valid), flush=True)
    cache = {}
    rows = []

    def single(a):
        if a[:2] not in cache:
            edit = L.copy()
            edit[a[0]] = a[1]
            d = calc(make(edit))
            cache[a[:2]] = float(wt @ (d0 - d) * 60) if np.isfinite(d).all() else None
        return cache[a[:2]]
    groups = defaultdict(list)
    for a in valid:
        groups[a[0]].append(a)
    links = [(i, j) for i, j in itertools.combinations(sorted(groups), 2)]
    remote = [(i, j) for i, j in links if set(L[i]).isdisjoint(L[j]) and via[i, j] > 0]
    shared = [(i, j) for i, j in links if any(({a, b}.issubset(L[j]) and abs(L[j].index(a) - L[j].index(b)) == 1 for a, b in zip(L[i], L[i][1:])))]
    seen = set()
    for typ, choices in [('shared', shared), ('hub', links), ('remote', remote), ('internal', links)]:
        cnt = 0
        if not choices:
            continue
        for _ in range(60000):
            i, j = rng.choice(choices)
            a = rng.choice(groups[i])
            b = rng.choice(groups[j])
            if a[2] + b[2] > 0 or (a[:2], b[:2]) in seen:
                continue
            if any((freq[x] == 2 for x in a[3] & b[3])):
                continue
            joint = a[3] & b[3]
            same = any(((x in a[3] or y in a[3]) and (x in b[3] or y in b[3]) and (x in L[j]) and (y in L[j]) and (abs(L[j].index(x) - L[j].index(y)) == 1) for x, y in zip(L[i], L[i][1:])))
            hub = bool((a[3] | a[4]) & (b[3] | b[4]) & hubs)
            far = (i, j) in remote and min((np.max(np.abs(xy[x] - xy[y])) for x in a[3] | a[4] for y in b[3] | b[4])) >= 5
            label = 'shared' if same else 'hub' if hub else 'remote' if far else 'internal'
            if typ != label:
                continue
            seen.add((a[:2], b[:2]))
            one, two = (single(a), single(b))
            if one is None or two is None:
                continue
            pair = L.copy()
            pair[i] = a[1]
            pair[j] = b[1]
            d = calc(make(pair))
            if not np.isfinite(d).all():
                continue
            value = float(wt @ (d0 - d) * 60)
            rows.append(dict(
                seed=seed,
                group=typ,
                i=i,
                j=j,
                editA='-'.join((str(x + 1) for x in a[1])),
                editB='-'.join((str(x + 1) for x in b[1])),
                budget=a[2] + b[2],
                via=via[i, j],
                one=one,
                two=two,
                pred=one + two,
                full=value,
                interaction=value - one - two,
            ))
            cnt += 1
            if cnt == 80:
                break
        print(typ, cnt, flush=True)
    return rows


if __name__ == '__main__':
    records = []
    for z in json.load(open('starts.json')):
        records += process(z)
        pd.DataFrame(records).to_csv('internal.csv', index=False)
