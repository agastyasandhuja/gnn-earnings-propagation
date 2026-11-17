#!/usr/bin/env python3
"""Normalize supplied exports and run both event-study horizons."""
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description='Normalize CRSP/Compustat exports and run the exploratory RDQ analysis.')
    p.add_argument('--crsp', type=Path, default=ROOT/'data/raw/crsp.csv', help='CRSP CSV: date,permno,ret')
    p.add_argument('--fundq', type=Path, default=ROOT/'data/raw/fundq.csv', help='Compustat CSV: gvkey,rdq')
    p.add_argument('--id-map', type=Path, default=ROOT/'data/raw/id_map.csv')
    p.add_argument('--revere', type=Path, default=ROOT/'data/raw/nvda_revere.csv', help='Recovered vendor-format Revere CSV used for normalization')
    p.add_argument('--universe', type=Path, default=ROOT/'data/universe.csv')
    choice = p.add_mutually_exclusive_group(required=True)
    choice.add_argument('--edges', type=Path, help='Normalized graph CSV: supplier,customer,start_date,end_date,available_date')
    choice.add_argument('--use-partial-nvda-graph', action='store_true', help='Explicitly use the incomplete recovered NVIDIA-centered graph')
    p.add_argument('--output', type=Path, default=ROOT/'output/run', help='New or empty output directory')
    p.add_argument('--return-convention', choices=['simple','log'], default='simple')
    args = p.parse_args()
    for name in ('crsp', 'fundq', 'id_map', 'revere', 'universe', 'edges', 'output'):
        value = getattr(args, name)
        if value is not None: setattr(args, name, value.expanduser().resolve())
    required = [('CRSP daily return export', args.crsp), ('Compustat earnings export', args.fundq),
                ('ID map', args.id_map), ('Revere source export', args.revere), ('universe', args.universe)]
    if args.edges:
        required.append(('normalized graph', args.edges))
    missing = [(label, path) for label,path in required if not path.is_file()]
    if missing:
        for label,path in missing:
            print(f'Missing {label}: {path}', file=sys.stderr)
        print('See README.md for required columns and how to supply paths; no data were generated.', file=sys.stderr)
        return 2
    if args.output.exists() and (not args.output.is_dir() or any(args.output.iterdir())):
        print(f'Output must be a new or empty directory: {args.output}', file=sys.stderr)
        return 2
    args.output.mkdir(parents=True, exist_ok=True)
    normalized = args.output/'normalized'
    analysis = args.output/'analysis'
    normalize = [sys.executable, str(ROOT/'src/normalize_raw.py'), '--revere', str(args.revere), '--id-map', str(args.id_map), '--universe', str(args.universe), '--crsp', str(args.crsp), '--fundq', str(args.fundq), '--output', str(normalized)]
    graph = args.edges if args.edges else normalized/'revere_edges.csv'
    run_analysis = [sys.executable, str(ROOT/'src/analysis.py'), '--prices', str(normalized/'prices_from_crsp.csv'), '--events', str(normalized/'events_from_fundq.csv'), '--edges', str(graph), '--universe', str(args.universe), '--exploratory-dates', '--return-convention', args.return_convention, '--output', str(analysis)]
    for command in (normalize, run_analysis):
        result = subprocess.run(command, cwd=ROOT, check=False)
        if result.returncode:
            print('Pipeline stopped; inspect the error above. Partial files may exist in the output directory.', file=sys.stderr)
            return result.returncode
    print(f'Exploratory output written to {analysis}')
    if args.use_partial_nvda_graph:
        print('Warning: the recovered NVIDIA-centered graph is incomplete; results cannot represent the full network.')
    print('RDQ timing and relationship availability are not verified by this runner.')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
