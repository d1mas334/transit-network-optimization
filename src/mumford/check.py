from mumford import *
from scipy.sparse.csgraph import floyd_warshall


def exact(lines):
    direct = np.full((n, n), np.inf)
    for r in lines:
        idx = np.ix_(r, r)
        mins = np.cumsum([0] + [R[a][b]['weight'] for a, b in zip(r, r[1:])])
        direct[idx] = np.minimum(direct[idx], np.abs(mins[:, None] - mins) + 5)
    np.fill_diagonal(direct, 0)
    return floyd_warshall(direct)[s, t] - 5


p = pd.read_csv('pairs.csv')
for k in json.load(open('starts.json')):
    lines = [[x - 1 for x in r] for r in k['lines']]
    d0 = exact(lines)
    assert abs(k['baseline'] - wt @ d0) < 1e-08
    for v in p[p.seed == k['seed']].itertuples():
        L = lines.copy()
        for i, r in [(v.i, v.editA), (v.j, v.editB)]:
            L[i] = [int(x) - 1 for x in r.split('-')]
        assert sum((cost(r) for r in L)) - k['budget'] == v.budget <= 0
        assert abs(v.full - wt @ (d0 - exact(L)) * 60) < 1e-08


print('Full recomputation and budget verified', len(p))
out = []
for k, v in p.groupby('seed'):
    for m in ['local', 'flow', 'geo']:
        err = v.full - v[m]
        rank = v.sort_values(m, ascending=False, kind='stable')
        assert rank.iloc[0][m] > 0
        out.append(dict(
            seed=k,
            method=m,
            mae=err.mean(),
            median=err.median(),
            p95=err.quantile(0.95),
            missed=((v.full > 0) & (v[m] <= 0)).sum(),
            useful=(v.full > 0).sum(),
            full=v.full.max(),
            top1=rank.full.iloc[0],
            top5=rank.full.iloc[:5].max(),
            rank_best=1 + list(rank.index).index(v.full.idxmax()),
            fallback=v[m + 'miss'].mean(),
        ))


b = pd.DataFrame(out)
b.to_csv('check.csv', index=False)
print(b.round(3).to_string(index=False))
for m in ['local', 'flow', 'geo']:
    e = p.full - p[m]
    print(m, e.quantile(0.95), ((p.full >= 5) & (p[m] <= 0)).sum(), (p.full >= 5).sum(), (p[m + 'miss'] > 0).sum(), p[m + 'miss'].mean())


q = p[(p[['localmiss', 'flowmiss', 'geomiss']] == 0).all(axis=1)]
print(len(q), [(m, (q.full - q[m]).mean()) for m in ['local', 'flow', 'geo']])
print(p.loc[p.seed == 43].nlargest(1, 'full').to_string(index=False))
print(p.groupby(p.through > 0).size(), (p.full - p.local).groupby(p.through > 0).mean())
