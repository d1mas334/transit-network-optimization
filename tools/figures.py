"""Build the report figures from the saved tables. No data downloads."""
import csv
import math
from pathlib import Path

import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'work' / 'figures'
OUT.mkdir(exist_ok=True, parents=True)


def read(name):
    return (ROOT / 'results' / 'mumford' / name).read_text(encoding='utf-8')


plt.rcParams.update({'font.family': 'serif', 'font.serif': ['Times New Roman', 'DejaVu Serif'], 'font.size': 11, 'axes.spines.top': False, 'axes.spines.right': False, 'axes.edgecolor': '#53636c', 'text.color': '#142d37', 'axes.labelcolor': '#142d37', 'axes.axisbelow': True})
a = '#1C5967'
b = '#A04425'


def save(f):
    plt.savefig(OUT / (f + '.png'), dpi=300, bbox_inches='tight', pad_inches=0.05)
    plt.close()


data = list(csv.DictReader(read('internal_metrics.csv').splitlines()))
pairs = list(csv.DictReader(read('pairs_metrics.csv').splitlines()))


def fmt(x):
    return ('%.2f' % x).replace('.', ',')


def bar(n, lab, v):
    fig, ax = plt.subplots(figsize=(6.55, 1.66))
    y = np.arange(len(v))
    ax.barh(y, v, height=0.56, color=a)
    ax.set_yticks(y, labels=lab)
    ax.invert_yaxis()
    ax.grid(axis='x', color='#d5dfdf', linewidth=0.6)
    ax.set_xlim(0, max(v) * 1.21)
    ax.tick_params(length=0, pad=4)
    for i, w in enumerate(v):
        ax.text(w + max(v) * 0.022, i, fmt(w), va='center', fontsize=11.5)
    ax.set_xlabel('Средняя абсолютная ошибка, с на поездку')
    save(n)


bar('local', ['Базовая область', 'По расстоянию', 'По потоку'], [np.mean([abs(float(r['full']) - float(r[m])) for r in pairs]) for m in ['local', 'geo', 'flow']])
bar('inter', ['Общее ребро', 'Общий узел', 'Прочие участки', 'Удалённые линии'], [np.mean([abs(float(r['interaction'])) for r in data if r['group'] == g]) for g in ['shared', 'hub', 'internal', 'remote']])
fig, ax = plt.subplots(figsize=(6.7, 2.55))
row = sorted([r for r in data if r['seed'] == '41' and r['group'] == 'hub'], key=lambda x: -float(x['pred']))[:10]
i = np.arange(1, 11)
ax.axvspan(0.5, 5.5, color='#E4F0EF')
ax.axvline(5.5, color=a, ls='--', lw=1)
ax.plot(i, [float(r['pred']) for r in row], color=a, ls='--', marker='o', label='Сумма одиночных эффектов')
ax.plot(i, [float(r['full']) for r in row], color=b, marker='s', label='Полный расчёт')
ax.set(xlim=(0.5, 10.5), xticks=i, xlabel='Место по сумме одиночных эффектов', ylabel='Выигрыш, с на поездку')
ax.grid(axis='y', color='#c7d0d5', lw=0.5)
ax.legend(loc='lower center', bbox_to_anchor=(0.5, 1.0), ncol=2, frameon=False)
save('rank')
fig, axs = plt.subplots(1, 2, figsize=(7.1, 2.8), sharey=True)
for ax, groups, ttl in zip(axs, [['shared', 'hub'], ['internal', 'remote']], ['Общее ребро или узел', 'Остальные пары']):
    rows = [r for r in data if r['group'] in groups]
    ax.scatter([float(r['pred']) for r in rows], [float(r['full']) for r in rows], color=a, s=7, alpha=0.43, linewidths=0)
    ax.plot([-60, 27], [-60, 27], color=b, ls='--', lw=1.1)
    ax.set_title(ttl, fontsize=12)
    ax.set(xlim=(-46, 25), ylim=(-46, 25), xticks=[-40, -20, 0, 20], yticks=[-40, -20, 0, 20])
    ax.grid(color='#D3D7D9', lw=0.6)


axs[0].set_ylabel('Полный расчёт, с')
fig.supxlabel('Сумма одиночных эффектов, с', y=-0.07, fontsize=11)
xy = [float(r[m]) for r in data for m in ['pred', 'full']]
for ax in axs:
    lo = math.floor(min(xy) / 10) * 10
    hi = math.ceil(max(xy) / 10) * 10
    ax.set(xlim=(lo, hi), ylim=(lo, hi))
    ax.lines[0].set_data([lo, hi], [lo, hi])
    ax.set_xticks(np.arange(lo, hi + 1, math.ceil((hi - lo) / 40) * 10))
    ax.set_yticks(ax.get_xticks())


save('scatter')
fig, ax = plt.subplots(figsize=(7.0, 2.18))
ax.set_axis_off()
for k, (lab, ids, col) in enumerate([('1, до', [37, 55, 66, 6, 19], a), ('11, до', [19, 55, 39, 23, 20], b), ('1, после', [37, 23, 39, 20, 19], a), ('11, после', [19, 6, 38, 66, 20], b)]):
    y = [3.5, 2.5, 1, 0][k]
    ax.text(-0.47, y, lab, ha='right', va='center', fontsize=12)
    ax.plot(np.arange(5), [y] * 5, '-', color=col, lw=2)
    for i, v in enumerate(ids):
        ax.scatter(i, y, s=415, color=col if v == 55 else 'white', edgecolor=col, lw=1.45, zorder=3)
        ax.text(i, y, str(v), ha='center', va='center', color='white' if v == 55 else col, fontsize=11, zorder=4)


ax.set(xlim=(-1.5, 4.35), ylim=(-0.52, 4.03))
save('stops')
fig, ax = plt.subplots(figsize=(7.0, 2.92))
ax.axis('off')
ax.set(xlim=(0, 10), ylim=(0, 5))


def node(x, y, t):
    ax.text(x, y, t, ha='center', va='center', fontsize=11, bbox=dict(
        facecolor='#f3f6f7',
        edgecolor='#4A6773',
        linewidth=0.8,
        boxstyle='square,pad=.38',
    ))


def arrow(x1, y1, x2, y2):
    ax.annotate('', xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(
        arrowstyle='->',
        color='#183f4d',
        lw=1.2,
    ))


node(1.25, 4.25, 'fetch.py\nМатрицы сети')
node(4.85, 4.25, 'mumford.py\nШесть планов')
node(8.42, 4.25, 'check.py, single.py\nКонечные участки')
arrow(2.58, 4.25, 3.54, 4.25)
arrow(6.11, 4.25, 6.83, 4.25)
node(4.85, 2.61, 'internal.py\nВнутренние участки')
node(8.42, 2.61, 'validate.py\nРанги и потери')
arrow(4.85, 3.65, 4.85, 3.22)
arrow(6.49, 2.61, 7.1, 2.61)
node(1.26, 0.78, 'remote.py\nАрхивы DTPM')
node(4.85, 0.78, 'download15.py\nregistry.py')
node(8.42, 0.78, 'full_day.py\nЧастоты пар')
arrow(2.72, 0.78, 3.52, 0.78)
arrow(6.18, 0.78, 7.24, 0.78)
save('modules')
