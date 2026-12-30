from mumford import *
p = pd.read_csv('pairs.csv')
out = []
for k in json.load(open('starts.json')):
    L = [tuple((x - 1 for x in r)) for r in k['lines']]
    base = calc(make(L))
    cache = {}

    def single(i, edit):
        if (i, edit) not in cache:
            plan = L.copy()
            plan[i] = tuple((int(x) - 1 for x in edit.split('-')))
            score = np.nan
            if len(set().union(*plan)) == n:
                d = calc(make(plan))
                if np.isfinite(d).all():
                    score = wt @ (base - d) * 60
            cache[i, edit] = score
        return cache[i, edit]
    for v in p[p.seed == k['seed']].itertuples():
        a = single(v.i, v.editA)
        b = single(v.j, v.editB)
        out.append([v.Index, k['seed'], a, b, a + b, v.full - a - b])
    print(k['seed'], len(cache))


q = pd.DataFrame(out, columns=['index', 'seed', 'one', 'two', 'sum_benefit', 'interaction']).set_index('index')
q.to_csv('singles.csv')
p = p.join(q.drop(columns='seed')).dropna()
print('N', len(p), 'pos', (p.full > 0).sum(), 'miss', ((p.full > 0) & (p.sum_benefit <= 0)).sum(), 'false', ((p.full < 0) & (p.sum_benefit > 0)).sum())
print(p.interaction.abs().describe(), (p.interaction.abs() > 1).sum(), (p.interaction.abs() > 5).sum(), (p.interaction.abs() < 1e-08).sum())
for k, v in p.groupby('seed'):
    print(k, len(v), v.full.max(), v.nlargest(1, 'sum_benefit').full.max(), v.nlargest(5, 'sum_benefit').full.max(), v.nlargest(1, 'full').interaction.iloc[0])


print(p.groupby(p.through > 0).interaction.agg(['size', lambda x: x.abs().mean(), lambda x: (x.abs() > 1).sum()]))
