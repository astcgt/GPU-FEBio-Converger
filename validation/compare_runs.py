#!/usr/bin/env python3
"""Compare two FEBio runs of the same model (for example Pardiso on the CPU against cuDSS on the GPU).

Reads FEBio logfile data files (the <logfile> output: node_data, rigid_body_data, element_data; '*Time = ' blocks with
comma-separated rows) from two run directories and reports, for every file present in both and for the last common time:
    max |a - b|, the scale max |a|, and rel = max |a - b| / scale.
Also prints whether both logs ended with N O R M A L   T E R M I N A T I O N and how many time states each run has.

Usage: python compare_runs.py run_dir_A run_dir_B [--files rb.txt,nodes.txt] [--time 2.0] [--threshold 1e-4]
Exit code 0 when every compared file is within the threshold, 1 otherwise.
"""
import argparse, glob, os, sys


def read_log(path):
    out, t = {}, None
    for line in open(path, errors='ignore'):
        if line.startswith('*Time'):
            t = round(float(line.split('=')[1]), 9); out[t] = []
        elif line[:1].isdigit() and t is not None:
            out[t].append([float(v) for v in line.split(',')[1:]])
    return out


def ended_normally(d):
    logs = glob.glob(os.path.join(d, '*.log'))
    return any('N O R M A L   T E R M I N A T I O N' in open(f, errors='ignore').read()[-4000:] for f in logs)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('a'); ap.add_argument('b')
    ap.add_argument('--files', default=None, help='comma-separated data file names; default: every *.txt present in both')
    ap.add_argument('--time', type=float, default=None, help='time to compare (default: last common time)')
    ap.add_argument('--threshold', type=float, default=1e-4, help='relative threshold for the exit code')
    o = ap.parse_args()
    names = o.files.split(',') if o.files else sorted(set(os.listdir(o.a)) & set(os.listdir(o.b)))
    names = [n for n in names if n.endswith('.txt')]
    print(f"A: {o.a}  normal termination {ended_normally(o.a)}")
    print(f"B: {o.b}  normal termination {ended_normally(o.b)}")
    worst = 0.0
    for n in names:
        A, B = read_log(os.path.join(o.a, n)), read_log(os.path.join(o.b, n))
        common = sorted(set(A) & set(B))
        if not common:
            print(f"{n}: no common time (A {len(A)} states, B {len(B)} states)"); continue
        t = o.time if o.time is not None else common[-1]
        if t not in A or t not in B:
            print(f"{n}: time {t} not in both runs"); continue
        ra, rb = A[t], B[t]
        if len(ra) != len(rb) or any(len(x) != len(y) for x, y in zip(ra, rb)):
            print(f"{n}: shape differs at t {t}"); worst = float('inf'); continue
        diff = max(abs(x - y) for p, q in zip(ra, rb) for x, y in zip(p, q))
        scale = max(abs(x) for p in ra for x in p) or 1.0
        rel = diff / scale; worst = max(worst, rel)
        print(f"{n}: t {t}  states A {len(A)} / B {len(B)}  max|a-b| {diff:.3e}  scale {scale:.3e}  rel {rel:.3e}")
    print(f"worst rel {worst:.3e}  threshold {o.threshold:g}  -> {'PASS' if worst <= o.threshold else 'FAIL'}")
    sys.exit(0 if worst <= o.threshold else 1)


if __name__ == '__main__':
    main()
