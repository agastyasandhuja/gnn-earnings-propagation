#!/usr/bin/env python3
"""Run the same own-earnings and peer-window analyses for each ecosystem."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
ECOSYSTEMS=('staples','waste','utilities','healthcare')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data-root',type=Path,required=True,help='Root containing ECOSYSTEM/prices.csv and ECOSYSTEM/events.csv')
    p.add_argument('--research-root',type=Path,default=ROOT/'data/ecosystems')
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--ecosystems',nargs='+',choices=ECOSYSTEMS,default=list(ECOSYSTEMS))
    p.add_argument('--placebo-repeats',type=int,default=20,help='Randomization draws; 20 is a coarse exploratory screen')
    args=p.parse_args()
    data=args.data_root.expanduser().resolve(); research=args.research_root.expanduser().resolve(); out=args.output.expanduser().resolve()
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        p.error(f'output must be a new or empty directory: {out}')
    out.mkdir(parents=True,exist_ok=True)
    summary={}
    for name in args.ecosystems:
        folder=data/name; study=research/name
        paths={'prices':folder/'prices.csv','events':folder/'events.csv','universe':study/'universe.csv','edges':study/'graph/supply_edges.csv'}
        missing=[f'{key}: {path}' for key,path in paths.items() if not path.is_file()]
        if missing:
            summary[name]={'status':'missing_input','missing':missing}; print(f'{name}: missing '+', '.join(missing),file=sys.stderr); continue
        root=out/name; root.mkdir()
        common=[item for k in ('prices','events','edges','universe') for item in ('--'+k,str(paths[k]))]
        results={}
        for label,script,extra in [('own_earnings','next_earnings.py',[]),('peer_windows','analysis.py',['--exploratory-dates','--return-convention','simple','--group-control','--placebo-repeats',str(args.placebo_repeats)])]:
            cmd=[sys.executable,str(ROOT/'src'/script),*common,'--output',str(root/label),*extra]
            run=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True)
            results[label]={'returncode':run.returncode,'stdout':run.stdout,'stderr':run.stderr}
            if run.returncode: print(f'{name}/{label}: failed: {run.stderr.strip()}',file=sys.stderr)
        with paths['universe'].open(newline='',encoding='utf-8-sig') as f: universe={r['ticker'] for r in csv.DictReader(f)}
        with paths['events'].open(newline='',encoding='utf-8-sig') as f: events=list(csv.DictReader(f))
        with paths['prices'].open(newline='',encoding='utf-8-sig') as f: price_tickers={r['ticker'] for r in csv.DictReader(f)}
        summary[name]={'status':'ok' if all(r['returncode']==0 for r in results.values()) else 'analysis_failed',
                       'universe_size':len(universe),'tickers_with_events':len(universe & {r['ticker'] for r in events}),
                       'tickers_with_prices':len(universe & price_tickers),'raw_event_rows':len(events),'runs':results}
    (out/'run_summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    return 0 if all(x['status']=='ok' for x in summary.values()) else 1

if __name__=='__main__': raise SystemExit(main())
