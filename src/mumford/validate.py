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


p = pd.read_csv('internal.csv')
assert len(p) == 1920 and (not p.duplicated(['seed', 'i', 'j', 'editA', 'editB']).any())
for k in json.load(open('starts.json')):
    lines = [[x - 1 for x in r] for r in k['lines']]
    d0 = exact(lines)
    cache = {}
    for v in p[p.seed == k['seed']].itertuples():
        L = lines.copy()
        for i, r, effect in [(v.i, v.editA, v.one), (v.j, v.editB, v.two)]:
            L[i] = [int(x) - 1 for x in r.split('-')]
            assert 6 <= len(set(L[i])) == len(L[i]) <= 14 and cost(L[i]) <= 60
            assert L[i][0] == lines[i][0] and L[i][-1] == lines[i][-1]
            if (i, r) not in cache:
                T = lines.copy()
                T[i] = L[i]
                cache[i, r] = wt @ (d0 - exact(T)) * 60
            assert abs(cache[i, r] - effect) < 1e-08
        assert sum((cost(r) for r in L)) - k['budget'] == v.budget <= 0
        assert abs(v.full - wt @ (d0 - exact(L)) * 60) < 1e-08


print('Verified', len(p))
out = []
for case, df in list(p.groupby('group')) + [('pool', p)]:
    for seed, x in df.groupby('seed'):
        rank = x.sort_values('pred', ascending=False, kind='stable')
        best = x.full.max()
        out.append(dict(
            group=case,
            seed=seed,
            N=len(x),
            useful=(x.full > 0).sum(),
            miss=((x.full > 0) & (x.pred <= 0)).sum(),
            false_pos=((x.full < 0) & (x.pred > 0)).sum(),
            MAE=x.interaction.abs().mean(),
            over1=(x.interaction.abs() > 1).sum(),
            over5=(x.interaction.abs() > 5).sum(),
            best=best,
            pick1=rank.iloc[0].full,
            pick5=rank.iloc[:5].full.max(),
            rank=1 + list(rank.index).index(x.full.idxmax()),
            rank_low=1 + (x.pred > x.loc[x.full.idxmax(), 'pred'] + 1e-08).sum(),
            rank_high=(x.pred >= x.loc[x.full.idxmax(), 'pred'] - 1e-08).sum(),
            loss1=best - rank.iloc[0].full,
            loss5=best - rank.iloc[:5].full.max(),
        ))


q = pd.DataFrame(out)
q.to_csv('selection.csv', index=False)
print(q[['group', 'seed', 'best', 'pick1', 'pick5', 'rank', 'rank_low', 'rank_high']].round(2).to_string(index=False))
print(q.groupby('group').agg({'useful': 'sum', 'miss': 'sum', 'false_pos': 'sum', 'MAE': 'mean', 'over1': 'sum', 'over5': 'sum', 'loss1': 'mean', 'loss5': 'mean'}).round(3))
print(q.groupby('group').agg({'loss1': lambda x: (x > 1e-08).sum(), 'loss5': lambda x: (x > 1e-08).sum()}))
