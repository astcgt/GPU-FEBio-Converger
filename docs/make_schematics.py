#!/usr/bin/env python3
"""Schematics for the README (drawn with matplotlib, no data): what each change does.

  docs/figures/overview.png            the four failure modes and the fix for each
  docs/figures/stick_memory.png        anchor reset per increment (stock) vs anchor kept (stick memory)
  docs/figures/line_search_flow.png    the stall in the quasi-Newton loop and where patch 2 intervenes
  docs/figures/plugin_architecture.png what moves to the GPU with the cuDSS plugin
"""
import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle, Polygon, Circle

HERE = os.path.dirname(os.path.abspath(__file__)); FIG = os.path.join(HERE, 'figures'); os.makedirs(FIG, exist_ok=True)
ORANGE, BLUE, GREY, LIGHT, TXT, TXT2 = '#f47230', '#257de0', '#9c9c9c', '#e3e3e3', '#191919', '#666666'
plt.rcParams.update({'font.size': 10, 'text.color': TXT})


def box(ax, x, y, w, h, text, fc='white', ec=GREY, fs=9.5, lw=1.4, color=TXT, weight='normal'):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.02,rounding_size=0.12', fc=fc, ec=ec, lw=lw))
    ax.text(x + w / 2, y + h / 2, text, ha='center', va='center', fontsize=fs, color=color, weight=weight, linespacing=1.35)


def arrow(ax, p, q, color=TXT2, lw=1.4, style='-|>', rad=0.0):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=12, color=color, lw=lw, connectionstyle=f'arc3,rad={rad}'))


def save(fig, name):
    fig.savefig(os.path.join(FIG, name + '.png'), dpi=160, facecolor='white'); fig.savefig(os.path.join(FIG, name + '.svg'), facecolor='white')
    plt.close(fig); print('wrote', name)


# 1. overview ----------------------------------------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(11.5, 5.4)); ax.set_xlim(0, 11.5); ax.set_ylim(-0.35, 5.2); ax.axis('off')
rows = [
    ('Linear solver dominates\nthe wall time',
     'Pardiso on 16 CPU cores:\n34 of 42 min in the solver\n(218k-equation cage model)',
     'cuDSS plugin: factorise and\nsolve on the GPU, same matrix\nformats, assembly unchanged',
     '18.7 min end to end (2.2x);\nresults equal to the CPU solver\nto 1e-11 without friction'),
    ('Stall: converged state\nrejected',
     'Residual down by 1e6, line search\nfinds nothing to improve (step 0)\n-> "not converged", reform, repeat',
     'Patch 2: a zero line step is\naccepted once |R| < 1e-6 |R0|',
     'Spine extension that stopped at\n99.9 % load now finishes;\nconverged results unchanged'),
    ('Crash on NaN /\nhang on a profile miss',
     'NaN spring length -> size_t\nwrap in binarySearch -> segfault;\nabsent matrix entry -> endless loop',
     'Patch 1: throw FEBio\'s own retry\nexception.  Patch 7c: report the\nentry on stderr, drop it',
     'The step is retried with a\nsmaller increment instead of\nkilling the run'),
    ('Artificial creep of a\nsticking body',
     'Stick anchor reset every\nincrement -> drift proportional to\nthe number of increments',
     'Patch 6-7 "stick memory": keep the\nanchor, return-map slipped points\n(env switch, off by default)',
     'Block drift 0.076-0.604 mm\n-> < 2e-6 mm; cage hold drift\n0.04-0.30 -> 0.0001-0.002 mm'),
]
heads = ['Problem in FEBio 4.13', 'What happens', 'Change', 'Measured effect']
xs = [0.1, 2.9, 5.7, 8.5]; w = 2.6
for x, h in zip(xs, heads):
    ax.text(x + w / 2, 4.95, h, ha='center', va='center', fontsize=10.5, weight='bold', color=TXT)
for i, row in enumerate(rows):
    y = 3.65 - i * 1.2
    for j, (x, t) in enumerate(zip(xs, row)):
        fc = ['#fff1ea', 'white', '#e9f2fc', 'white'][j]; ec = [ORANGE, GREY, BLUE, GREY][j]
        box(ax, x, y, w, 1.0, t, fc=fc, ec=ec, fs=8.0, lw=1.3)
    for x in xs[:-1]:
        arrow(ax, (x + w + 0.02, y + 0.5), (x + w + 0.28, y + 0.5), color=TXT2)
ax.text(0.1, -0.22, 'Every number comes from validation/VALIDATION.md; the two solver speeds are single logged runs.', fontsize=8, color=TXT2)
save(fig, 'overview')

# 2. stick memory --------------------------------------------------------------------------------------------------------
fig, axes = plt.subplots(2, 1, figsize=(11, 6.8))
for ax in axes: ax.set_xlim(0, 11); ax.set_ylim(-0.45, 2.6); ax.axis('off')
titles = ['Stock contact law: the anchor is moved to the current position at the start of every increment',
          'Stick memory: the anchor of a sticking point is kept, so the elastic offset and the holding traction survive']
for ax, title, keep in zip(axes, titles, (False, True)):
    ax.text(0, 2.45, title, fontsize=10.5, weight='bold', color=TXT, va='center')
    ax.add_patch(Rectangle((0.2, 0.55), 10.6, 0.28, fc=LIGHT, ec='none'))
    ax.text(10.75, 0.45, 'lower body (fixed)', ha='right', va='top', fontsize=8, color=TXT2)
    for k in range(4):
        x0 = 0.6 + k * 2.65
        drift = 0 if keep else 0.35 * k                      # accumulated slip (schematic, not to scale)
        anchor = x0 + 0.1 + drift; cur = anchor + 0.7
        if k == 0:
            label = 'push applied:\nelastic offset builds up'
        elif keep:
            label = 'hold: anchor kept,\noffset = traction / stiffness,\nbody stays'
        else:
            label = 'hold: anchor reset to the\ncurrent position, traction\nzero, body slips again'
        if k > 0 and not keep:
            ax.plot([x0 + 0.1, anchor], [1.75, 1.75], color=ORANGE, lw=1.2); ax.plot([x0 + 0.1, x0 + 0.1], [1.7, 1.8], color=ORANGE, lw=1.2)
            ax.text((x0 + 0.1 + anchor) / 2, 1.8, 'drift', ha='center', va='bottom', fontsize=7.5, color=ORANGE)
        # block
        ax.add_patch(Rectangle((cur - 0.45, 0.85), 0.9, 0.75, fc='#e9f2fc' if keep else '#fff1ea', ec=BLUE if keep else ORANGE, lw=1.5))
        ax.text(cur, 1.22, 'block', ha='center', va='center', fontsize=8, color=TXT)
        # anchor marker and spring
        ax.plot([anchor], [0.69], marker='v', ms=8, color=TXT, zorder=5)
        xs_ = [anchor + (cur - anchor) * i / 12 for i in range(13)]
        ys_ = [0.69 + (0.09 if i % 2 else -0.09) * (0 < i < 12) for i in range(13)]
        ax.plot(xs_, ys_, color=TXT, lw=1.2)
        ax.plot([cur, cur], [0.6, 0.85], color=TXT, lw=1.2)
        ax.text(x0 + 0.9, 2.15, f'increment {k + 1}', ha='center', fontsize=9, color=TXT2)
        if k == 0: ax.text(anchor, 0.42, 'anchor', ha='center', va='top', fontsize=7.5, color=TXT2)
        ax.text(x0 + 0.9, 0.3 if k else 0.22, label, ha='center', va='top', fontsize=7.8, color=TXT)
        if k < 3:
            arrow(ax, (x0 + 2.15, 1.25), (x0 + 2.55, 1.25), color=TXT2)
axes[1].text(0, -0.42, 'Measured on the block test: with the stock law the hold drift is a fixed amount per increment (0.0755 mm per 10 increments at E 10 MPa); '
             'with stick memory it is below 2e-6 mm.', fontsize=8, color=TXT2, va='bottom')
fig.tight_layout(); save(fig, 'stick_memory')

# 3. line-search flow -------------------------------------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(11, 5.4)); ax.set_xlim(0, 11); ax.set_ylim(-0.6, 5); ax.axis('off')
box(ax, 0.3, 3.7, 2.2, 0.9, 'Newton / BFGS\niteration', fc='white')
box(ax, 3.1, 3.7, 2.4, 0.9, 'line search along\nthe update direction', fc='white')
box(ax, 6.1, 3.7, 2.2, 0.9, 'step s found?', fc='white')
box(ax, 8.9, 3.7, 1.9, 0.9, 'convergence\nchecks', fc='white')
arrow(ax, (2.5, 4.15), (3.1, 4.15)); arrow(ax, (5.5, 4.15), (6.1, 4.15)); arrow(ax, (8.3, 4.15), (8.9, 4.15))
ax.text(8.6, 4.3, 's > 0', fontsize=8.5, color=TXT2, ha='center')
# stock path
box(ax, 5.6, 1.9, 3.2, 0.95, 'stock 4.13: s < lsmin\n= "not converged"', fc='#fff1ea', ec=ORANGE)
arrow(ax, (7.2, 3.7), (7.2, 2.85), color=ORANGE)
ax.text(7.35, 3.25, 's = 0: nothing\nto improve', fontsize=8.5, color=TXT2, va='center')
box(ax, 0.3, 1.9, 3.2, 0.95, 'reform stiffness,\nrepeat the iteration', fc='white')
arrow(ax, (5.6, 2.37), (3.5, 2.37), color=ORANGE)
arrow(ax, (1.9, 2.85), (1.9, 3.7), color=ORANGE)
ax.text(0.3, 1.55, 'with frictional contact |R| is already below 1e-6 |R0|:\nthe loop repeats until the iteration limit -> stall', fontsize=8.5, color=ORANGE, ha='left', va='top')
# patched path
box(ax, 5.6, 0.3, 3.2, 0.95, 'patch 2: s = 0 AND |R| < 1e-6 |R0|\n-> accept as converged', fc='#e9f2fc', ec=BLUE)
arrow(ax, (7.2, 1.9), (7.2, 1.25), color=BLUE)
arrow(ax, (8.8, 0.77), (9.85, 0.77), color=BLUE); arrow(ax, (9.85, 0.77), (9.85, 3.7), color=BLUE)
ax.text(9.95, 2.2, 'converged state\nkept, next\nincrement', fontsize=8.5, color=BLUE, va='center')
ax.text(0.3, -0.55, 'Patch 1 (NaN) and patch 7c (profile miss) act in the same loop: a NaN in a load-curve lookup raises FEBio\'s retry exception; an entry outside the\n'
        'sparse profile is reported and dropped instead of looping for ever. Converged results are unchanged (validation section 1).', fontsize=8, color=TXT2, va='bottom')
save(fig, 'line_search_flow')

# 4. plugin architecture --------------------------------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(11, 4.6)); ax.set_xlim(0, 11); ax.set_ylim(0, 4.6); ax.axis('off')
ax.add_patch(FancyBboxPatch((0.2, 0.5), 6.0, 3.7, boxstyle='round,pad=0.02,rounding_size=0.15', fc='#f7f7f7', ec=GREY, lw=1, ls='--'))
ax.text(0.4, 4.0, 'CPU: FEBio 4.13, unchanged', fontsize=10, weight='bold', color=TXT)
ax.add_patch(FancyBboxPatch((6.9, 0.5), 3.9, 3.7, boxstyle='round,pad=0.02,rounding_size=0.15', fc='#e9f2fc', ec=BLUE, lw=1.2))
ax.text(7.1, 4.0, 'GPU: cuDSS plugin (141 lines)', fontsize=10, weight='bold', color=BLUE)
box(ax, 0.5, 2.6, 2.4, 0.9, 'element assembly,\ncontact search\n(OpenMP)', fs=8.8)
box(ax, 3.4, 2.6, 2.5, 0.9, 'sparse matrix K, residual R\n(CompactSymm / CRS,\n1-based, as for Pardiso)', fs=8.3)
box(ax, 0.5, 1.0, 2.4, 0.9, 'Newton update,\nline search,\ntime stepping', fs=8.8)
box(ax, 3.4, 1.0, 2.5, 0.9, 'LinearSolver interface\nPreProcess / Factor /\nBackSolve', fs=8.3)
arrow(ax, (2.9, 3.05), (3.4, 3.05)); arrow(ax, (4.65, 2.6), (4.65, 1.9)); arrow(ax, (3.4, 1.45), (2.9, 1.45)); arrow(ax, (1.7, 1.9), (1.7, 2.6))
box(ax, 7.2, 2.6, 3.3, 0.9, 'pattern + values uploaded once per\nreform; analysis once per pattern', fc='white', ec=BLUE, fs=8.3)
box(ax, 7.2, 1.0, 3.3, 0.9, 'cudssExecute: factorisation,\nsolve, 1 refinement step', fc='white', ec=BLUE, fs=8.3)
arrow(ax, (5.9, 1.6), (7.2, 3.0), color=BLUE, rad=-0.25); arrow(ax, (7.2, 1.3), (5.9, 1.3), color=BLUE)
ax.text(6.3, 2.75, 'K, R', fontsize=8.5, color=BLUE, ha='center'); ax.text(6.55, 1.05, 'u', fontsize=8.5, color=BLUE, ha='center')
ax.text(0.2, 0.12, 'Only the factorise-and-solve step moves to the GPU; FEBio keeps its assembly, contact search and Newton loop. Pardiso remains available as the default.',
        fontsize=8.3, color=TXT2, va='bottom')
save(fig, 'plugin_architecture')
