from mumford import *
p = pd.read_csv('pairs.csv')
v = p[p.seed == 44].nlargest(1, 'full').iloc[0]
L = [tuple((x - 1 for x in r)) for r in json.load(open('starts.json'))[3]['lines']]
base, _ = calc(make(L), pre=True)


def apply(i, edit, lines):
    lines[i] = tuple((int(x) - 1 for x in edit.split('-')))


a = L.copy()
b = L.copy()
apply(v.i, v.editA, a)
apply(v.j, v.editB, b)
print('covered nodes for separate changes', len(set().union(*a)), len(set().union(*b)))
for plan in [a, b]:
    if len(set().union(*plan)) == n:
        print('individual benefit', wt @ (base - calc(make(plan))) * 60)


apply(v.j, v.editB, a)
d, paths = calc(make(a), pre=True)


def link(path):
    return any(({x // n - 1, z // n - 1} == {0, 2} and y == 8 for x, y, z in zip(path, path[1:], path[2:])))


uses = np.array([link(pt) for pt in paths])
print('use hub', wt @ uses, 'net seconds', wt[uses] @ (base - d)[uses] * 60, 'positive', wt @ np.maximum(0, base - d) * 60, 'total', wt @ (base - d) * 60)
print('nodes', set(a[0]) & set(a[2]), set(L[0]) & set(L[2]))
