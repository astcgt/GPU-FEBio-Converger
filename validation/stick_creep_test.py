#!/usr/bin/env python3
"""Stick-creep benchmark for FEBio's sliding-elastic frictional contact.

A soft or stiff elastic block sits on a clamped block (Coulomb friction, mu 0.3). A rigid plate presses it down
(Fn = 4 N) and then pushes it sideways with a tangential force BELOW the friction limit (Ft = ratio * mu * Fn).
From t = 0.5 to t = 1.0 every load is constant: the block is in STICK and, by Coulomb's law, must not move.

FEBio 4.13's sliding-elastic contact re-anchors every sticking integration point at the start of each increment, so the
block creeps by a fixed amount per increment: the "creep" grows with the number of increments although nothing physical
changes. With the stick-memory patch (env BIOCAGE_STICK_MEMORY=1) the stick point is kept and the creep vanishes.

Arms: 'stock'   = the --stock binary (a build without the friction patch set; the core patch set does not touch the
                  sliding-elastic contact code, so a core-patched build shows the stock contact law)
      'patched' = the --patched binary with BIOCAGE_STICK_MEMORY=1
      'patched_off' (--off) = the --patched binary with the variable unset: must reproduce 'stock' (default-off check)
      'patched_auto' (--auto) = 'patched' with FEBio's automatic time stepper

Usage:
    python stick_creep_test.py --stock /path/to/stock/febio4 --patched /path/to/patched/febio4 [--out results/dir]
                               [--ratio 0.5] [--E 10,400] [--n 10,40] [--threads 1]

Both binaries must find their shared libraries (set LD_LIBRARY_PATH to the MKL / iomp5 directory if needed).
Reported per case: plate x at the start of the hold (first output state with t >= 0.5), at t = 1.0, and the
difference "hold creep" (mm). A result is 'normal' when FEBio terminated normally. Output: JSON and a Markdown table.
"""
import argparse, json, os, subprocess, sys, time


def bar(nx, ny, nz, L):
    """Structured hex8 block: node coordinates and 0-based connectivity."""
    gx = [L[0] * i / nx for i in range(nx + 1)]; gy = [L[1] * j / ny for j in range(ny + 1)]; gz = [L[2] * k / nz for k in range(nz + 1)]
    X = [[x, y, z] for z in gz for y in gy for x in gx]
    idx = lambda i, j, k: k * (ny + 1) * (nx + 1) + j * (nx + 1) + i
    H = [[idx(i, j, k), idx(i + 1, j, k), idx(i + 1, j + 1, k), idx(i, j + 1, k), idx(i, j, k + 1), idx(i + 1, j, k + 1),
          idx(i + 1, j + 1, k + 1), idx(i, j + 1, k + 1)] for k in range(nz) for j in range(ny) for i in range(nx)]
    return X, H


MU, FN = 0.3, 4.0


def write_deck(path, E_up, n_steps, ratio, auto_stepper=False):
    Xa, Ha = bar(4, 4, 2, (4.0, 4.0, 2.0))                      # lower block 4 x 4 x 2 mm, E 400 MPa, base clamped
    Xb, Hb = bar(3, 3, 3, (2.0, 2.0, 1.5))                      # upper block 2 x 2 x 1.5 mm, centred, top layer = rigid plate
    Xb = [[x + 1.0, y + 1.0, z + 2.0] for x, y, z in Xb]
    X = Xa + Xb; Hb = [[v + len(Xa) for v in h] for h in Hb]
    zc = lambda h: sum(X[v][2] for v in h) / 8.0
    Hd = [h for h in Hb if zc(h) < 3.0]; Hr = [h for h in Hb if zc(h) >= 3.0]
    base = [i for i, x in enumerate(X) if x[2] < 1e-9]
    mf = [[h[4], h[5], h[6], h[7]] for h in Ha if all(X[v][2] > 2.0 - 1e-9 for v in h[4:8])]   # top of lower block
    sf = [[h[0], h[3], h[2], h[1]] for h in Hd if all(X[v][2] < 2.0 + 1e-9 for v in h[0:4])]   # bottom of upper block
    ctrl = (f'<Control><min_residual>1e-8</min_residual><time_steps>{n_steps}</time_steps><step_size>{1.0 / n_steps:.12g}</step_size>'
            '<max_refs>50</max_refs><max_ups>0</max_ups><dtol>1e-6</dtol><etol>1e-8</etol><rtol>0</rtol><lstol>0.9</lstol>')
    if auto_stepper:
        ctrl += '<time_stepper><dtmin>0.0005</dtmin><dtmax>0.1</dtmax><max_retries>10</max_retries><opt_iter>10</opt_iter></time_stepper>'
    ctrl += '<analysis type="static"/></Control>'
    L = ['<?xml version="1.0" encoding="ISO-8859-1"?>', '<febio_spec version="2.5">', '<Module type="solid"/>', ctrl,
         '<Material>'
         '<material id="1" name="lo" type="neo-Hookean"><density>1</density><E>400</E><v>0.3</v></material>'
         f'<material id="2" name="up" type="neo-Hookean"><density>1</density><E>{E_up}</E><v>0.3</v></material>'
         '<material id="3" name="plate" type="rigid body"><density>1</density></material>'
         '</Material>', '<Geometry><Nodes>']
    L += [f'<node id="{i + 1}">{x[0]:.12g},{x[1]:.12g},{x[2]:.12g}</node>' for i, x in enumerate(X)]
    L.append('</Nodes>')
    eid = 1
    for name, mat, H in (('lower', 1, Ha), ('upper', 2, Hd), ('plate', 3, Hr)):
        L.append(f'<Elements type="hex8" mat="{mat}" name="{name}">')
        for e in H:
            L.append(f'<elem id="{eid}">' + ','.join(str(v + 1) for v in e) + '</elem>'); eid += 1
        L.append('</Elements>')
    quads = lambda F: ''.join(f'<quad4 id="{k + 1}">' + ','.join(str(v + 1) for v in f) + '</quad4>' for k, f in enumerate(F))
    L += ['<NodeSet name="base">' + ''.join(f'<node id="{i + 1}"/>' for i in base) + '</NodeSet>',
          '<Surface name="master">' + quads(mf) + '</Surface>', '<Surface name="slave">' + quads(sf) + '</Surface>',
          '<SurfacePair name="pair"><master surface="master"/><slave surface="slave"/></SurfacePair>',
          '</Geometry><Boundary>', '<fix bc="x,y,z" node_set="base"/>',
          '<rigid_body mat="3"><fixed bc="y"/><fixed bc="Rx"/><fixed bc="Ry"/><fixed bc="Rz"/>'
          f'<force bc="z" lc="1">{-FN}</force><force bc="x" lc="2">{ratio * MU * FN}</force></rigid_body>',
          '</Boundary><Contact><contact type="sliding-elastic" name="c" surface_pair="pair"><laugon>0</laugon><penalty>1</penalty>'
          '<auto_penalty>1</auto_penalty><two_pass>0</two_pass><search_tol>0.01</search_tol><search_radius>1.0</search_radius>'
          f'<symmetric_stiffness>0</symmetric_stiffness><tension>0</tension><fric_coeff>{MU}</fric_coeff></contact></Contact>',
          '<LoadData><loadcurve id="1" type="linear"><point>0,0</point><point>0.4,1</point><point>1,1</point></loadcurve>'
          '<loadcurve id="2" type="linear"><point>0,0</point><point>0.4,0</point><point>0.5,1</point><point>1,1</point></loadcurve></LoadData>',
          '<Output><logfile><rigid_body_data data="x;y;z;Fx;Fz" file="rb.txt" delim=",">3</rigid_body_data></logfile></Output></febio_spec>']
    with open(path, 'w') as f:
        f.write('\n'.join(L))


def read_rigid_log(path):
    """FEBio logfile rigid_body_data -> {time: [x, y, z, Fx, Fz]}."""
    out, t = {}, None
    for line in open(path):
        if line.startswith('*Time'):
            t = float(line.split('=')[1])
        elif line[:1].isdigit() and t is not None:
            out[t] = [float(v) for v in line.split(',')[1:]]
    return out


def run_febio(febio, d, stick_memory, threads):
    env = dict(os.environ, OMP_NUM_THREADS=str(threads))
    env.pop('BIOCAGE_STICK_MEMORY', None)
    if stick_memory:
        env['BIOCAGE_STICK_MEMORY'] = '1'
    t0 = time.time()
    subprocess.run([febio, '-i', 'case.feb', '-silent'], cwd=d, env=env, capture_output=True)
    log = open(os.path.join(d, 'case.log'), errors='ignore').read() if os.path.exists(os.path.join(d, 'case.log')) else ''
    rb = os.path.join(d, 'rb.txt')
    return 'N O R M A L   T E R M I N A T I O N' in log, (read_rigid_log(rb) if os.path.exists(rb) else {}), time.time() - t0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--stock', required=True, help='stock FEBio 4.13 binary (or the patched one without the env switch)')
    ap.add_argument('--patched', required=True, help='FEBio 4.13 binary with the stick-memory patch')
    ap.add_argument('--out', default='stick_creep_runs')
    ap.add_argument('--ratio', type=float, default=0.5, help='Ft / (mu Fn); must be < 1 for stick')
    ap.add_argument('--E', default='10,400', help='upper-block Young moduli (MPa)')
    ap.add_argument('--n', default='10,40', help='fixed increment counts')
    ap.add_argument('--auto', action='store_true', help='also run the patched binary with FEBio\'s automatic time stepper')
    ap.add_argument('--off', action='store_true', help='also run the patched binary with the stick-memory variable unset')
    ap.add_argument('--threads', type=int, default=1)
    a = ap.parse_args()
    arms = [('stock', a.stock, 0, False), ('patched', a.patched, 1, False)]
    if a.off:
        arms.append(('patched_off', a.patched, 0, False))
    if a.auto:
        arms.append(('patched_auto', a.patched, 1, True))
    rows = []
    for E in [float(v) for v in a.E.split(',')]:
        for n in [int(v) for v in a.n.split(',')]:
            for tag, febio, mem, auto in arms:
                d = os.path.join(a.out, f'r{a.ratio:g}_E{E:g}_n{n}_{tag}'); os.makedirs(d, exist_ok=True)
                write_deck(os.path.join(d, 'case.feb'), E, n, a.ratio, auto)
                ok, R, wall = run_febio(febio, d, mem, a.threads)
                ts = sorted(R)
                hold = [t for t in ts if t >= 0.5 - 1e-9]
                x_start = R[hold[0]][0] if hold else None
                x_end = R[ts[-1]][0] if ts and abs(ts[-1] - 1.0) < 1e-9 else None
                r = dict(ratio=a.ratio, E=E, n=n, arm=tag, stick_memory=bool(mem), auto_stepper=auto, normal=ok,
                         t_last=ts[-1] if ts else None, states=len(ts), t_hold_start=hold[0] if hold else None,
                         x_hold_start=x_start, x_end=x_end, hold_creep=(x_end - x_start) if (x_start is not None and x_end is not None) else None,
                         wall_s=round(wall, 2), history=[[t, R[t][0]] for t in ts])   # plate x over time, for the figures
                rows.append(r)
                print(f"E {E:5g} n {n:3d} {tag:13s} normal {ok!s:5} t_last {r['t_last']} x(hold start) {x_start} x(1.0) {x_end} creep {r['hold_creep']}", flush=True)
    rep = dict(description='stick creep during a constant-load hold; Coulomb answer is zero and independent of the increment count',
               mu=MU, Fn=FN, stock=os.path.basename(a.stock), patched=os.path.basename(a.patched), rows=rows,
               time=time.strftime('%Y-%m-%d %H:%M:%S'))
    os.makedirs(a.out, exist_ok=True)
    json.dump(rep, open(os.path.join(a.out, 'stick_creep.json'), 'w'), indent=1)
    md = ['| E (MPa) | increments | arm | finished | hold creep x(1.0) - x(hold start) (mm) |', '|---|---|---|---|---|']
    for r in rows:
        c = 'n/a' if r['hold_creep'] is None else f"{r['hold_creep']:+.2e}"
        md.append(f"| {r['E']:g} | {r['n']} | {r['arm']} | {'yes' if r['normal'] else 'NO (t ' + str(r['t_last']) + ')'} | {c} |")
    open(os.path.join(a.out, 'stick_creep.md'), 'w').write('\n'.join(md) + '\n')
    print('\n'.join(md))


if __name__ == '__main__':
    main()
