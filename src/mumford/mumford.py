"""Pilot: python mumford.py (numpy, scipy, networkx, pandas). No learned models."""
import numpy as np, networkx as nx, pandas as pd, random, json, itertools, hashlib
from scipy.sparse.csgraph import dijkstra
from scipy.sparse import csr_matrix
from pathlib import Path
from collections import Counter


def read(n):
    f = Path('mumford1_' + n + '.txt')
    return np.loadtxt(f, delimiter=',', skiprows=1, dtype=int)


xy = read('nodes')[:, 1:3]
n = len(xy)
R = nx.Graph()
for a, b, t in read('links'):
    R.add_edge(int(a - 1), int(b - 1), weight=int(t))


Q = np.zeros((n, n))
for a, b, x in read('demand'):
    Q[a - 1, b - 1] = x


assert n == 70 and R.number_of_edges() == 210 and np.all(Q == Q.T) and nx.is_connected(R)
s, t = np.triu_indices(n, 1)
wt = Q[s, t].copy()
wt /= wt.sum()


def cost(r):
    return sum((R[a][b]['weight'] for a, b in zip(r, r[1:])))


# Construct 15 initial lines on the supplied road graph. All nodes are terminals.
def initial(rng):
    pool = []
    for a in range(n):
        for b, path in nx.single_source_dijkstra_path(R, a, weight='weight').items():
            if b > a and 6 <= len(path) <= 14 and (cost(path) <= 60):
                pool.append(tuple(path))
    # Allow a lower-demand stop to occur inside a path via simple extensions.
    for _ in range(1200):
        p = list(rng.choice(pool))
        for _ in range(4):
            if rng.random() < 0.5:
                p.reverse()
            opts = [x for x in R[p[-1]] if x not in p and cost(p + [x]) <= 60]
            if opts and len(p) < 14:
                p.append(rng.choice(opts))
        pool.append(tuple(p))
    pool = list(dict.fromkeys(pool))
    for _ in range(50):
        lines = []
        seen = set()
        edges = set()
        for i in range(15):
            best = -1000000000.0
            for r in pool:
                if r in lines or r[::-1] in lines or (i and seen.isdisjoint(r)):
                    continue
                novel = len(set(r) - seen)
                unique = sum((tuple(sorted(e)) not in edges for e in zip(r, r[1:])))
                score = novel * 4 + unique + rng.random() * 7
                if score > best:
                    best = score
                    pick = r
            lines.append(pick)
            seen.update(pick)
            edges.update((tuple(sorted(e)) for e in zip(pick, pick[1:])))
        if len(seen) == n:
            return lines
    raise RuntimeError('no cover')


def candidates(lines, rng):
    actions = []
    for i, r in enumerate(lines):
        for rev in (0, 1):
            p = r[::-1] if rev else r
            for depth in (1, 2):
                prefix = p[:-depth]
                for end in nx.single_source_shortest_path(R, prefix[-1], cutoff=depth).values():
                    if len(end) != depth + 1 or not set(end[1:]).isdisjoint(prefix) or end[1] == p[-depth]:
                        continue
                    new = prefix + tuple(end[1:])
                    if len(new) != len(set(new)) or cost(new) > 60:
                        continue
                    actions.append((i, new[::-1] if rev else new, set(p[-depth - 1:]) | set(end), cost(new) - cost(r)))
    pairs = []
    for a, b in itertools.combinations(actions, 2):
        i, j = (a[0], b[0])
        if i == j or a[3] + b[3] > 0:
            continue
        L = lines.copy()
        L[i] = a[1]
        L[j] = b[1]
        if len(set().union(*L)) != n:
            continue
        pairs.append((a, b))
    rng.shuffle(pairs)
    return pairs


# Graph: one ground vertex per stop plus a vertex per line/stop.
# 2.5 min in each direction => 5 min per transfer, subtract 5 from each OD.
def make(L):
    edges = []
    for i, line in enumerate(L):
        prev = None
        for u in line:
            v = (i + 1) * n + u
            edges.append((u, v, 2.5))
            if prev is not None:
                edges.append((prev, v, R[prev % n][u]['weight']))
            prev = v
    a, b, w = map(np.array, zip(*edges))
    G = csr_matrix((w, (a, b)), shape=((1 + len(L)) * n,) * 2)
    return G + G.T


def calc(G, cut=None, pre=False):
    if cut is not None:
        ids = np.where(cut[np.arange(G.shape[0]) % n] & (np.diff(G.indptr) > 0))[0]
    else:
        ids = np.where(np.diff(G.indptr) > 0)[0]
    idx = np.full(G.shape[0], -1)
    idx[ids] = np.arange(len(ids))
    g = G[ids, :][:, ids]
    if pre:
        D, P = dijkstra(g, indices=idx[:n], return_predecessors=True)
        paths = []
        for a, b in zip(s, t):
            x = idx[b]
            p = [b]
            while x != idx[a]:
                x = P[a, x]
                assert x >= 0
                p.append(ids[x])
            paths.append(p[::-1])
        return (D[s, idx[t]], paths)
    if cut is None:
        return dijkstra(g, indices=idx[:n])[s, idx[t]]
    return (idx, g)


def pilot(seed):
    rng = random.Random(seed)
    lines = initial(rng)
    pairs = candidates(lines, rng)
    G = make(lines)
    d0, paths = calc(G, pre=True)
    assert np.isfinite(d0).all()
    # Directed adjacency on physical stops, weighted by original path usage.
    flow = np.zeros((n, n))
    active = np.zeros((len(paths), n), bool)
    triples = np.zeros((15, 15))
    for k, path in enumerate(paths):
        visits = [int(x % n) for x in path]
        active[k, visits] = True
        for a, b in zip(visits, visits[1:]):
            if a != b:
                flow[a, b] += wt[k]
                flow[b, a] += wt[k]
        routes = [a for a, _ in itertools.groupby((int(x // n - 1) for x in path if x >= n))]
        for i, j in set((tuple(sorted((a, b))) for a, _, b in zip(routes, routes[1:], routes[2:]) if a != b)):
            triples[i, j] += wt[k]
    # Precompute old-path vertices and cumulative costs.
    width = max(map(len, paths))
    P = np.full((len(paths), width), -1, int)
    for k, p in enumerate(paths):
        P[k, :len(p)] = p
    E = G.toarray()
    C = np.cumsum(E[P[:, :-1], P[:, 1:]], axis=1)
    C = np.column_stack([np.zeros(len(s)), C])
    assert np.allclose(C[np.arange(len(s)), (P >= 0).sum(axis=1) - 1], d0)

    def score(g, mask):
        # Freeze the exterior and every original crossing. Recompute each internal segment.
        inside = (P >= 0) & mask[P % n]
        rr, x = np.where(inside & ~np.column_stack([np.zeros(len(s), bool), inside[:, :-1]]))
        rr2, y = np.where(inside & ~np.column_stack([inside[:, 1:], np.zeros(len(s), bool)]))
        assert np.array_equal(rr, rr2)
        ok = x != y
        rr = rr[ok]
        x = x[ok]
        y = y[ok]
        idx, H = calc(g, mask)
        a, b = (idx[P[rr, x]], idx[P[rr, y]])
        assert (a >= 0).all() and (b >= 0).all()
        src, back = np.unique(a, return_inverse=True)
        D = dijkstra(H, indices=src)
        delta = D[back, b] - (C[rr, y] - C[rr, x])
        pred = d0 + np.bincount(rr, weights=delta, minlength=len(s))
        miss = ~np.isfinite(pred)
        # For unresolved OD only, reroute using full graph from affected origins.
        if miss.any():
            origins, rev = np.unique(s[miss], return_inverse=True)
            pred[miss] = dijkstra(g, indices=origins)[rev, t[miss]]
        return (float(wt @ (d0 - pred) * 60), float(wt @ miss), len(src))
    rows = []
    for a, b in pairs:
        i, j = (a[0], b[0])
        L = lines.copy()
        L[i] = a[1]
        L[j] = b[1]
        g = make(L)
        d = calc(g)
        if not np.all(np.isfinite(d)):
            continue
        affected = sorted(a[2] | b[2])
        dist = np.abs(xy[:, None, :] - xy[affected][None, :, :]).max(axis=2).min(axis=1)
        basic = dist <= 3
        # Expand by 10 stops along the busiest original paths crossing the boundary.
        extra = basic.copy()
        for z in range(10):
            f = flow[extra].sum(axis=0)
            f[extra] = -1
            if f.max() <= 0:
                break
            extra[f.argmax()] = True
        geo = basic.copy()
        geo[np.argsort(dist, kind='stable')[:extra.sum()]] = True
        row = dict(
            seed=seed,
            i=i,
            j=j,
            editA='-'.join((str(v + 1) for v in a[1])),
            editB='-'.join((str(v + 1) for v in b[1])),
            budget=a[3] + b[3],
            full=float(wt @ (d0 - d) * 60),
            through=triples[min(i, j), max(i, j)],
        )
        for name, cut in [('local', basic), ('flow', extra), ('geo', geo)]:
            row[name], row[name + 'miss'], row[name + 'sources'] = score(g, cut)
            row[name + 'n'] = cut.sum()
        rows.append(row)
        if len(rows) >= 160:
            break
    print(seed, len(pairs), len(rows), float(wt @ d0 - 5), flush=True)
    return (rows, dict(
        seed=seed,
        lines=[[int(x) + 1 for x in r] for r in lines],
        baseline=float(wt @ d0 - 5),
        pool=len(pairs),
        budget=sum((cost(p) for p in lines)),
    ))


if __name__ == '__main__':
    rows = []
    meta = []
    for seed in range(41, 47):
        r, m = pilot(seed)
        rows.extend(r)
        meta.append(m)
    pd.DataFrame(rows).to_csv('pairs.csv', index=False)
    Path('starts.json').write_text(json.dumps(meta, indent=2))
