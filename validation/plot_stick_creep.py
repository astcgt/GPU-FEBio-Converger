#!/usr/bin/env python3
"""Figure: hold creep against increment count, stock FEBio 4.13 vs the stick-memory patch (reads results/stick_creep_ratio0.5.json)."""
import json, os, sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'results/stick_creep_ratio0.5.json')
rows = json.load(open(src))['rows']
COL = {'stock': '#f47230', 'patched': '#257de0'}          # categorical slots 2 and 1 of the reference palette (validated adjacent pair)
TXT, TXT2, GRID = '#191919', '#666666', '#e3e3e3'
plt.rcParams.update({'font.size': 10, 'text.color': TXT, 'axes.labelcolor': TXT2, 'xtick.color': TXT2, 'ytick.color': TXT2,
                     'axes.edgecolor': GRID, 'axes.spines.top': False, 'axes.spines.right': False})
fig, axes = plt.subplots(1, 2, figsize=(9, 4.2), sharey=True)
for ax, E in zip(axes, (10, 400)):
    for arm, lab in (('stock', 'stock contact law'), ('patched', 'with stick memory')):
        r = sorted([q for q in rows if q['E'] == E and q['arm'] == arm and q['hold_creep'] is not None], key=lambda q: q['n'])
        n = [q['n'] for q in r]; c = [abs(q['hold_creep']) for q in r]
        ax.plot(n, c, '-o', color=COL[arm], lw=2, ms=7, mec='white', mew=1.5, label=lab)
        ax.annotate(lab, (n[-1], c[-1]), xytext=(6, 0), textcoords='offset points', va='center', fontsize=9, color=TXT)
    ax.set_xscale('log', base=2); ax.set_yscale('log')
    ax.set_xticks([10, 20, 40, 80]); ax.set_xticklabels(['10', '20', '40', '80'])
    ax.set_xlim(8, 230)
    ax.set_xlabel('load increments in the same 1 s history')
    ax.set_title(f'upper block E = {E} MPa', fontsize=10, color=TXT, loc='left')
    ax.grid(True, axis='y', color=GRID, lw=0.6); ax.set_axisbelow(True)
axes[0].set_ylabel('|drift| during the hold (mm)')
axes[0].set_ylim(1e-9, 2)
fig.suptitle('Block in Coulomb stick at half the friction limit: the body must not move during the hold.\n'
             'The stock contact law drifts in proportion to the increment count; stick memory removes the drift (< 2e-6 mm, solver noise).',
             fontsize=10, color=TXT, x=0.01, ha='left')
fig.tight_layout(rect=(0, 0, 1, 0.9))
out = os.path.join(HERE, 'figures', 'stick_creep')
os.makedirs(os.path.dirname(out), exist_ok=True)
fig.savefig(out + '.png', dpi=160, facecolor='white'); fig.savefig(out + '.svg', facecolor='white')
print('wrote', out + '.png')
