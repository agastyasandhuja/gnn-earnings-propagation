#!/usr/bin/env python3
"""Build an explicitly incomplete evidence-backed graph and time snapshots."""
import argparse
import csv
import datetime as dt
import html
import math
from pathlib import Path


def read(path, fields):
    with open(path, newline='', encoding='utf-8-sig') as f:
        r=csv.DictReader(f)
        missing=set(fields)-set(r.fieldnames or [])
        if missing: raise ValueError(f'{path}: missing columns {sorted(missing)}')
        return list(r)


def write(path, fields, rows):
    with open(path,'w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore'); w.writeheader(); w.writerows(rows)


def build(evidence, names, out):
    types={'SUPPLY','MANUFACTURING','COMPETITOR','JOINT_OPERATION','OPERATIONAL','PARTNERSHIP'}
    for r in evidence:
        if r['relationship'] not in types or r['source'] not in names or r['target'] not in names or r['source']==r['target']:
            raise ValueError(f'invalid relationship or entity: {r}')
        start=dt.date.fromisoformat(r['start_date']); available=dt.date.fromisoformat(r['available_date'])
        if r['publication_date'] and available < dt.date.fromisoformat(r['publication_date']):
            raise ValueError('availability precedes public evidence')
        if r['end_date'] and dt.date.fromisoformat(r['end_date']) < start:
            raise ValueError('end date precedes start')
        if not r['source_url'] or not r['evidence'] or not r['confidence'] or not r['history_coverage']:
            raise ValueError('every relationship needs a source URL, evidence, confidence, and history coverage')
    out.mkdir(parents=True,exist_ok=True)
    write(out/'nodes.csv',['ticker'],[{'ticker':x} for x in sorted(names)])
    write(out/'claims.csv',['source','target','relationship','start_date','end_date','publication_date','available_date','source_url','evidence','confidence','history_coverage'],evidence)
    directed=[{'supplier':r['source'],'customer':r['target'],'start_date':r['start_date'],'end_date':r['end_date'],'available_date':r['available_date']} for r in evidence if r['relationship'] in ('SUPPLY','MANUFACTURING')]
    write(out/'supply_edges.csv',['supplier','customer','start_date','end_date','available_date'],directed)
    snapshots=[]
    for year in range(2018,2026):
        date=f'{year}-12-31'
        for r in evidence:
            if max(r['start_date'],r['available_date']) <= date and (not r['end_date'] or date <= r['end_date']):
                snapshots.append({'snapshot_date':date,**r})
    write(out/'year_end_snapshots.csv',['snapshot_date','source','target','relationship','start_date','end_date','publication_date','available_date','source_url','evidence','confidence','history_coverage'],snapshots)
    # Draw all study firms including isolates; arrows show economic supplier -> customer.
    order=sorted(names); n=len(order); points={t:(500+370*math.cos(2*math.pi*i/n-math.pi/2),440+340*math.sin(2*math.pi*i/n-math.pi/2)) for i,t in enumerate(order)}
    latest=[r for r in snapshots if r['snapshot_date']=='2025-12-31']
    directed_pairs = {frozenset((r['source'], r['target'])) for r in latest if r['relationship'] in ('SUPPLY','MANUFACTURING')}
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="940" viewBox="0 0 1000 940">','<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0 L8 4 L0 8 Z" fill="#355c7d"/></marker></defs>','<rect width="100%" height="100%" fill="#f8fafc"/>','<text x="500" y="32" text-anchor="middle" font-family="sans-serif" font-size="20">Public relationship evidence as of 2025-12-31</text>','<text x="500" y="57" text-anchor="middle" font-family="sans-serif" font-size="13">Incomplete observed claims; empty end dates are open assumptions, not proof of persistence.</text>']
    seen=set()
    for r in latest:
        key=(r['source'],r['target'],r['relationship'])
        if key in seen: continue
        seen.add(key); x1,y1=points[r['source']]; x2,y2=points[r['target']]; dx=x2-x1; dy=y2-y1; distance=math.hypot(dx,dy); ux=dx/distance; uy=dy/distance
        color={'COMPETITOR':'#a55b20','JOINT_OPERATION':'#2e7b54','OPERATIONAL':'#2e7b54','PARTNERSHIP':'#804d9f'}.get(r['relationship'],'#355c7d')
        marker=' marker-end="url(#arrow)"' if r['relationship'] in ('SUPPLY','MANUFACTURING') else ''
        label=html.escape(f"{r['source']} → {r['target']} ({r['relationship']}); published {r['publication_date']}; {r['evidence']} Source: {r['source_url']}")
        start_x, start_y = x1 + ux * 24, y1 + uy * 24
        end_x, end_y = x2 - ux * 25, y2 - uy * 25
        if r['relationship'] == 'COMPETITOR' and frozenset((r['source'], r['target'])) in directed_pairs:
            control_x = (start_x + end_x) / 2 - uy * 36
            control_y = (start_y + end_y) / 2 + ux * 36
            path = f'M {start_x:.1f} {start_y:.1f} Q {control_x:.1f} {control_y:.1f} {end_x:.1f} {end_y:.1f}'
            svg.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="1.5" stroke-dasharray="5 3"><title>{label}</title></path>')
        else:
            svg.append(f'<line x1="{start_x:.1f}" y1="{start_y:.1f}" x2="{end_x:.1f}" y2="{end_y:.1f}" stroke="{color}" stroke-width="1.5"{marker}><title>{label}</title></line>')
    for name,(x,y) in points.items():
        svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="23" fill="#e5f0f6" stroke="#355c7d"/><text x="{x:.1f}" y="{y+4:.1f}" text-anchor="middle" font-family="sans-serif" font-size="11">{html.escape(name)}</text>')
    svg.append('<text x="500" y="900" text-anchor="middle" font-family="sans-serif" font-size="13">Blue: supplier → customer; orange: competitor; green: joint operation; purple: partnership. Isolates visible.</text></svg>')
    (out/'graph_2025.svg').write_text('\n'.join(svg)+'\n',encoding='utf-8')


def main():
    p=argparse.ArgumentParser(); p.add_argument('--evidence',type=Path,default=Path('data/curated/relationship_evidence.csv')); p.add_argument('--universe',type=Path,default=Path('data/universe.csv')); p.add_argument('--output',type=Path,default=Path('data/public_graph')); a=p.parse_args()
    fields=['source','target','relationship','start_date','end_date','publication_date','available_date','source_url','evidence','confidence','history_coverage']
    try: build(read(a.evidence,fields),{r['ticker'] for r in read(a.universe,['ticker'])},a.output)
    except (ValueError,OSError) as e: p.exit(2,f'Cannot build public graph: {e}\n')

if __name__=='__main__': main()
