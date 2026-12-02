"""Recover fresh prior-quarter snapshots for reviewed source records; no scoring."""
import argparse
import concurrent.futures
import datetime as dt
import hashlib
import json
from pathlib import Path

if __package__:
    from .acquire_broad_earnings import Archive, literal, write_new
    from .broad_forecast_provenance import choose_commit, latest_fresh_target
else:
    from acquire_broad_earnings import Archive, literal, write_new
    from broad_forecast_provenance import choose_commit, latest_fresh_target

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'data/acquired/broad_forecast_history_20261119'


def main():
    review=DEST/'first_two_actual_review.json'
    commits=DEST/'known_forecast_commit_union.json'
    records=json.loads(review.read_text())['rows']
    logs=json.loads(commits.read_text())['rows']
    write_new(DEST/'first_two_training_snapshot_freeze.json',{
        'purpose':'Prior-quarter snapshot availability, not a scored forecast or accounting waiver',
        'review_sha256':hashlib.sha256(review.read_bytes()).hexdigest(),
        'known_commits_sha256':hashlib.sha256(commits.read_bytes()).hexdigest(),
        'records':len(records),'latest_commit_scope':'Latest eligible known captured commit; older log completeness not established.'})
    def request(row):
        result=dict(row)
        chosen=choose_commit(logs,row['release_date'])
        if chosen is None:
            return {**result,'snapshot_status':'no_fresh_known_commit'}
        commit=literal(chosen['commit_hash'],'[0-9a-v]{32}')
        ticker=literal(row['ticker'],'[A-Z]{1,5}')
        release=dt.date.fromisoformat(row['release_date'])
        start=literal((release-dt.timedelta(days=14)).isoformat(),r'\d{4}-\d{2}-\d{2}')
        end=literal(row['release_date'],r'\d{4}-\d{2}-\d{2}')
        query=f"SELECT * FROM eps_estimate AS OF {commit} WHERE date>={start} AND date<{end} AND act_symbol={ticker} AND period IN ('Current Quarter','Next Quarter') ORDER BY date DESC,period"
        result.update(forecast_commit=chosen['commit_hash'],commit_at=chosen['date'],source_query=query,
                      latest_commit_scope='latest_known_captured_not_exhaustively_verified')
        try:
            rows=Archive(DEST/'responses').pages(query)
            selected=latest_fresh_target(rows,row['period_end'],row['release_date'])
            result.update(quarter_rows=rows,exact_matches=selected,
                          snapshot_status='matched' if len(selected)==1 else 'ambiguous' if selected else 'target_period_absent')
            if len(selected)==1:
                result.update(snapshot_date=selected[0]['date'],
                              snapshot_age_days=(release-dt.date.fromisoformat(selected[0]['date'])).days)
        except Exception as error:
            result.update(snapshot_status='query_error',error=f'{type(error).__name__}: {error}')
        return result
    results=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for row in pool.map(request,records):
            results.append(row)
            print(row['ticker'],row['period_end'],row['snapshot_status'],flush=True)
    write_new(DEST/'first_two_training_snapshots.json',{
        'purpose':'Source and snapshot coverage only; no EPS accuracy or trading performance',
        'rows':results,'verified_training_records':0,
        'limitations':['Consensus accounting equivalence remains unverified.',
                       'Exhaustive first-public-release and older latest-commit discovery remain unverified.',
                       'GAAP and issuer-adjusted targets must not be silently interchanged.']})


def resolve_query_errors():
    source=DEST/'first_two_training_snapshots.json'
    raw=json.loads(source.read_text())
    output=[]
    for original in raw['rows']:
        row=dict(original)
        if row['snapshot_status']!='query_error':
            output.append(row)
            continue
        row['original_query_error']=row['error']
        row['exact_date_queries']=[]
        release=dt.date.fromisoformat(row['release_date'])
        commit=literal(row['forecast_commit'],'[0-9a-v]{32}')
        ticker=literal(row['ticker'],'[A-Z]{1,5}')
        archive=Archive(DEST/'responses')
        row.update(snapshot_status='target_period_absent',exact_matches=[])
        # Descending exhaustive point lookups preserve the same latest-target
        # rule while avoiding a source date-range scan. A failed newer lookup
        # stops the search; it must never masquerade as a missing observation.
        for age in range(1,15):
            date=literal((release-dt.timedelta(days=age)).isoformat(),r'\d{4}-\d{2}-\d{2}')
            query=f"SELECT * FROM eps_estimate AS OF {commit} WHERE date={date} AND act_symbol={ticker} AND period IN ('Current Quarter','Next Quarter') ORDER BY period LIMIT 200"
            record={'query':query}
            try:
                rows=archive.query(query)
                if len(rows)>=200:
                    raise ValueError('Exact-date response completeness unproven')
                record.update(status='complete',rows=rows)
                selected=latest_fresh_target(rows,row['period_end'],row['release_date'])
                row['exact_date_queries'].append(record)
                if selected:
                    row.update(snapshot_status='matched' if len(selected)==1 else 'ambiguous',exact_matches=selected,
                               snapshot_date=selected[0]['date'],snapshot_age_days=age)
                    break
            except Exception as error:
                record.update(status='query_error',error=f'{type(error).__name__}: {error}')
                row['exact_date_queries'].append(record)
                row.update(snapshot_status='query_error',error=record['error'])
                break
        output.append(row)
        print(row['ticker'],row['period_end'],row['snapshot_status'],flush=True)
    write_new(DEST/'first_two_training_snapshots_exact_fallback.json',{
        'purpose':'Uniform query-plan fallback for failed ranges; no model performance or missingness waiver',
        'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
        'rows':output,'verified_training_records':0,'limitations':raw['limitations']})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',nargs='?',default='acquire',choices=['acquire','resolve-query-errors'])
    args=parser.parse_args()
    main() if args.stage=='acquire' else resolve_query_errors()
