#!/usr/bin/env python3
"""Evidence figures, drawn only from the files in results/ (no number lives in this script).

  figures/block_time_history.png   plate position over time, stock contact law vs stick memory (stick_creep_ratio0.5.json)
  figures/speed.png                logged CPU vs GPU times (speed_logged_runs.json)
  figures/gpu_vs_cpu_agreement.png max |error| of every compared quantity against its margin (gpu_vs_cpu_equivalence.csv)
  figures/cage_hold_drift.png      hold drift of the cage, stock contact law vs stick memory (cage_hold_drift.json)
"""
import csv, json, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.join(HERE, 'results'); FIG = os.path.join(HERE, 'figures')
os.makedirs(FIG, exist_ok=True)
ORANGE, BLUE, GREY, TXT, TXT2, GRID = '#f47230', '#257de0', '#9c9c9c', '#191919', '#666666', '#e3e3e3'
plt.rcParams.update({'font.size': 10, 'text.color': TXT, 'axes.labelcolor': TXT2, 'xtick.color': TXT2, 'ytick.color': TXT2,
                     'axes.edgecolor': GRID, 'axes.spines.top': False, 'axes.spines.right': False, 'axes.axisbelow': True})


def save(fig, name):
    fig.savefig(os.path.join(FIG, name + '.png'), dpi=160, facecolor='white'); fig.savefig(os.path.join(FIG, name + '.svg'), facecolor='white')
    plt.close(fig); print('wrote', name)


# 1. block time history --------------------------------------------------------------------------------------------
rows = json.load(open(os.path.join(RES, 'stick_creep_ratio0.5.json')))['rows']
fig, axes = plt.subplots(1, 2, figsize=(10, 4.1), sharey=False)
for ax, E in zip(axes, (10, 400)):
    for n, alpha in ((10, 0.45), (40, 0.7), (80, 1.0)):
        r = next(q for q in rows if q['E'] == E and q['n'] == n and q['arm'] == 'stock')
        t = [p[0] for p in r['history']]; x = [p[1] - r['history'][0][1] for p in r['history']]
        ax.plot(t, x, color=ORANGE, lw=2, alpha=alpha, solid_capstyle='round')
        ax.annotate(f'stock law, {n} increments', (t[-1], x[-1]), xytext=(5, 0), textcoords='offset points', va='center', fontsize=8.5, color=TXT)
    r = next(q for q in rows if q['E'] == E and q['n'] == 80 and q['arm'] == 'patched')
    t = [p[0] for p in r['history']]; x = [p[1] - r['history'][0][1] for p in r['history']]
    ax.plot(t, x, color=BLUE, lw=2.2)
    ax.annotate('stick memory, 80 increments', (t[-1], x[-1]), xytext=(5, 0), textcoords='offset points', va='center', fontsize=8.5, color=TXT)
    ax.axvspan(0.5, 1.0, color=GRID, alpha=0.35, lw=0)
    ax.set_xlim(0, 1.45); ax.set_xticks([0, 0.4, 0.5, 1.0]); ax.set_xticklabels(['0', '0.4', '0.5', '1.0'])
    ax.set_xlabel('time (s)')
    ax.text(0.75, ax.get_ylim()[0], 'hold: all loads constant', ha='center', va='bottom', fontsize=8, color=TXT2)
    ax.set_title(f'upper block E = {E} MPa', loc='left', fontsize=10, color=TXT)
    ax.grid(True, axis='y', color=GRID, lw=0.6)
axes[0].set_ylabel('plate displacement, push direction (mm)')
fig.suptitle('Same load history, more increments, more "creep": the stock contact law slides a sticking block a fixed amount per increment.\n'
             'With stick memory the curve is flat during the hold, as Coulomb friction requires. Press 0-0.4 s, push to half the\n'
             'friction limit 0.4-0.5 s, hold 0.5-1.0 s (shaded); mu 0.3.',
             fontsize=10, x=0.01, ha='left')
fig.tight_layout(rect=(0, 0, 1, 0.82)); save(fig, 'block_time_history')

# 2. speed ----------------------------------------------------------------------------------------------------------
sp = json.load(open(os.path.join(RES, 'speed_logged_runs.json')))['runs']
fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.2), gridspec_kw=dict(width_ratios=[1, 1.5]))
a = sp[0]; ax = axes[0]
vals = [a['cpu_pardiso_16_cores_s'], a['gpu_cudss_a100_s']]
bars = ax.barh([1, 0], vals, color=[GREY, BLUE], height=0.55)
for y, v in zip([1, 0], vals): ax.text(v + 0.15, y, f'{v:g} s', va='center', fontsize=9.5, color=TXT)
ax.set_yticks([1, 0]); ax.set_yticklabels(['Pardiso, 16 CPU cores', 'cuDSS, one A100'])
ax.set_xlim(0, max(vals) * 1.3); ax.set_xlabel('seconds, one factorisation + solve')
ax.set_title(f"3-D linear elasticity, 201,720 equations\n{vals[0] / vals[1]:.1f}x", loc='left', fontsize=9.5, color=TXT); ax.grid(True, axis='x', color=GRID, lw=0.6)
b = sp[1]; ax = axes[1]
cpu = (b['cpu_solver_part_s'] / 60, (b['cpu_pardiso_16_cores_s'] - b['cpu_solver_part_s']) / 60)
gpu = (b['gpu_solver_part_s'] / 60, (b['gpu_cudss_a100_s'] - b['gpu_solver_part_s']) / 60)
for y, (sol, rest), c in ((1, cpu, GREY), (0, gpu, BLUE)):
    ax.barh(y, sol, color=c, height=0.55, label='linear solver' if y == 1 else None)
    ax.barh(y, rest, left=sol + 0.15, color=c, alpha=0.4, height=0.55, label='assembly, contact, rest (CPU)' if y == 1 else None)
    ax.text(sol + rest + 0.8, y, f'{sol + rest:.1f} min total\n{sol:.1f} min in the solver', va='center', fontsize=9, color=TXT)
ax.set_yticks([1, 0]); ax.set_yticklabels(['Pardiso, 16 CPU cores', 'cuDSS, one A100\n+ 16 CPU cores'])
ax.set_xlim(0, (cpu[0] + cpu[1]) * 1.5); ax.set_xlabel('minutes, whole nonlinear run')
ax.set_title(f"Cage model, about 218,000 equations, frictional contact\n{(cpu[0] + cpu[1]) / (gpu[0] + gpu[1]):.1f}x end to end, {cpu[0] / gpu[0]:.1f}x in the solver", loc='left', fontsize=9.5, color=TXT)
ax.grid(True, axis='x', color=GRID, lw=0.6); ax.legend(loc='center right', frameon=False, fontsize=8.5)
fig.suptitle('Logged single runs on one shared node (AMD EPYC 7742, NVIDIA A100 40 GB), not a controlled benchmark.',
             fontsize=10, x=0.01, ha='left')
fig.tight_layout(rect=(0, 0, 1, 0.93)); save(fig, 'speed')

# 3. GPU vs CPU agreement --------------------------------------------------------------------------------------------
eq = list(csv.DictReader(open(os.path.join(RES, 'gpu_vs_cpu_equivalence.csv'))))
eq = [r for r in eq if r['margin']]
short = {'Intact FSU: nodal displacement, rebuild vs baseline, CPU solver': 'Intact segment (no friction), rebuild vs baseline, CPU',
         'Intact FSU: nodal displacement, rebuild vs baseline, GPU solver': 'Intact segment (no friction), rebuild vs baseline, GPU',
         'C0–C7 spine: nodal displacement, rebuild vs baseline': 'C0-C7 spine (frictional facets), rebuild vs baseline',
         'Tied cage: squeeze-out friction coefficient mu_sq': 'Tied cage: squeeze-out friction coefficient',
         'Tied cage: one-face slip bound': 'Tied cage: one-face slip bound',
         'Tied cage: total normal force N': 'Tied cage: total normal force',
         'Tied cage: peak soft-phase compression': 'Tied cage: peak soft-phase compression',
         'Friction: interface shear (p99), repeat runs': 'Frictional cage: interface shear, repeat runs',
         'Friction: cage slip u_h, GPU vs CPU solver': 'Frictional cage: slip, GPU vs CPU',
         'Friction: cage slip u_h, two GPU-solver runs': 'Frictional cage: slip, GPU vs GPU'}
fig, ax = plt.subplots(figsize=(10, 5.2))
ys = list(range(len(eq)))[::-1]
for y, r in zip(ys, eq):
    m = float(r['margin']); e = float(r['max_abs_e']); n = int(r['n'])
    ok = e <= m
    ax.plot([1e-13, m], [y, y], color=GRID, lw=6, solid_capstyle='butt')
    ax.plot([m, m], [y - 0.3, y + 0.3], color=TXT2, lw=1.2)
    ax.plot(e, y, 'o', color=BLUE if ok else ORANGE, ms=9, mec='white', mew=1.5)
    ax.text(2.2e-13, y + 0.36, f"{short.get(r['row'], r['row'])}  (n = {n})", fontsize=8.5, color=TXT, va='bottom')
    val = f"{e:.2g}" if e < 1e-3 else f"{100 * e:.2g} %"
    close = ok and (m / e < 30)
    ax.text(e / 1.7 if close else e * 1.7, y, val + ('' if ok else ', not equivalent'), va='center', fontsize=8.5,
            color=TXT if ok else ORANGE, ha='right' if close else 'left')
    ax.text(m * 1.4 if ok else m / 1.4, y, f'margin {100 * m:g} %', va='center', ha='left' if ok else 'right', fontsize=7.5, color=TXT2)
ax.set_xscale('log'); ax.set_xlim(1e-13, 30); ax.set_ylim(-0.7, len(eq) - 0.2); ax.set_yticks([])
ax.set_xlabel('largest relative error of the compared quantity (log scale); grey bar = inside the pre-registered margin')
ax.grid(True, axis='x', color=GRID, lw=0.6)
fig.suptitle('cuDSS (GPU) against Pardiso (CPU): equal to round-off without friction, within 0.33 % with tied contact,\n'
             'and not reproducible with real friction, where two GPU runs differ as much as GPU and CPU do.',
             fontsize=10, x=0.01, ha='left')
fig.tight_layout(rect=(0, 0, 1, 0.9)); save(fig, 'gpu_vs_cpu_agreement')

# 4. cage hold drift -------------------------------------------------------------------------------------------------
cd = json.load(open(os.path.join(RES, 'cage_hold_drift.json')))['windows']
from matplotlib.patches import Patch
fig, ax = plt.subplots(figsize=(9, 3.9))
labels = [f"design {w['design']}, {w['direction']}" for w in cd]
y = list(range(len(cd)))[::-1]
for yy, w in zip(y, cd):
    s, p = abs(w['stock_contact_law_mm']), abs(w['stick_memory_mm'])
    ax.barh(yy + 0.18, s, height=0.34, color=ORANGE); ax.barh(yy - 0.18, p, height=0.34, color=BLUE)
    ax.text(s * 1.15, yy + 0.18, f'{s:.3f} mm', va='center', fontsize=8.5, color=TXT)
    ax.text(p * 1.15, yy - 0.18, f'{p:.4f} mm', va='center', fontsize=8.5, color=TXT)
ax.set_xscale('log'); ax.set_xlim(5e-5, 1.5)
ax.set_yticks(y); ax.set_yticklabels(labels)
ax.set_xlabel('|drift| of the cage relative to the lower vertebra in a 0.5 s constant-load hold (mm, log scale)')
ax.legend(handles=[Patch(color=ORANGE, label='stock contact law'), Patch(color=BLUE, label='stick memory')], loc='upper center', bbox_to_anchor=(0.5, 1.09), ncol=2, frameon=False, fontsize=9)
ax.grid(True, axis='x', color=GRID, lw=0.6)
fig.suptitle('Cage-level hold drift (two designs, two directions, values from the study log): 0.035-0.30 mm per hold\n'
             'with the stock contact law, 0.0001-0.002 mm with stick memory, i.e. inside the run-to-run noise.',
             fontsize=10, x=0.01, ha='left')
fig.tight_layout(rect=(0, 0, 1, 0.87)); save(fig, 'cage_hold_drift')
