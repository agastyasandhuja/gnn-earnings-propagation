"""Independent event/label reconstruction and SciPy forecast/statistics check.

No imports from the new preparation or forecasting implementation. The already
verified raw EPS/income predicate is reused only for its source-screen meaning.
"""
import datetime as dt
import gzip
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
import duckdb
import numpy as np
from scipy.linalg import lstsq
from audit_sec_income_screened_features_v2 import independently_accept

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/network_next_report_growth_v1'
GRAPH = ROOT / 'output/sec_earnings_graph_income_screen_v3'
STOCK = ROOT / 'output/sec_stock_earnings_income_screen_v1'
REPORTS = ROOT / 'output/sec_reported_earnings_v1'
SOURCE = ROOT / 'data/acquired/network_next_report_growth_20261126'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def date(value):
    try:
        return dt.date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def key(row):
    return row['cik'], row['period_end'], row['filed'], tuple(row['accessions'])


def assert_close(a, b, tolerance=1e-9):
    if not math.isfinite(float(a)) or not math.isfinite(float(b)) or abs(a-b) > tolerance:
        raise ValueError('Numeric reconstruction mismatch: ' + str((a, b)))


def raw_screen():
    income = {}
    for line in (ROOT / 'data/acquired/sec_income_sign_controls_20261126/acquisition_journal.jsonl').read_text().splitlines():
        row = json.loads(line); income[row['cik']] = row
    eps = {}
    for directory in ('sec_graph_earnings_20261126', 'sec_earnings_industry_controls_20261126'):
        for line in (ROOT / 'data/acquired' / directory / 'acquisition_journal.jsonl').read_text().splitlines():
            row = json.loads(line); eps[row['cik'], row['tag']] = row
    cache = {}

    def document(cik, tag, record):
        if (cik, tag) not in cache:
            if record['status'] == 'concept_absent' and record.get('http_status') == 404:
                cache[cik, tag] = {'units': {}}
            elif record['status'] == 'acquired':
                path = ROOT / record['path']
                if path.stat().st_size > 2 * 1024**2 or sha(path) != record['sha256']:
                    raise ValueError('Source bytes changed')
                doc = json.loads(path.read_text())
                if int(doc['cik']) != int(cik) or doc['tag'] != tag or doc['taxonomy'] != 'us-gaap':
                    raise ValueError('Source identity mismatch')
                cache[cik, tag] = doc
            else:
                cache[cik, tag] = None
        return cache[cik, tag]

    decisions = {}

    def accepted(report):
        identity = key(report)
        if identity not in decisions:
            if report['status'] != 'usable':
                decisions[identity] = False
            else:
                cik = report['cik']
                other = 'EarningsPerShareBasicAndDiluted' if report['concept'] == 'EarningsPerShareDiluted' else 'EarningsPerShareDiluted'
                a, b = document(cik, 'NetIncomeLoss', income[cik]), document(cik, other, eps[cik, other])
                if b is None:
                    raise ValueError('Original usable report has unverified alternate source')
                decisions[identity] = independently_accept(report, a, b)
        return decisions[identity]
    return accepted


def main():
    destination = OUT / 'independent_forecast_audit.json'
    if destination.exists():
        raise ValueError('Preserve the original audit')
    context = SOURCE / 'forecast_audit_implementation_freeze.json'
    for name, expected in json.loads(context.read_text())['hashes'].items():
        if sha(ROOT / name) != expected:
            raise ValueError('Audit context changed')
    manifest = json.loads((OUT / 'dataset_manifest.json').read_text())
    if sha(OUT / 'events.jsonl.gz') != manifest['events_sha256']:
        raise ValueError('Prepared event data changed')
    with gzip.open(OUT / 'events.jsonl.gz', 'rt') as stream:
        events = [json.loads(line) for line in stream]
    if len(events) != len({r['event_id'] for r in events}):
        raise ValueError('Duplicate event identifier')
    original, by_cik = {}, defaultdict(list)
    with gzip.open(REPORTS / 'reports.jsonl.gz', 'rt') as stream:
        for line in stream:
            row = json.loads(line); original[key(row)] = row; by_cik[row['cik']].append(row)
    check_source = raw_screen()
    # Independent SQL window selection instead of the producer's Python loop.
    with duckdb.connect(str(GRAPH / 'formation.duckdb'), read_only=True) as db:
        cursor = db.execute('''SELECT f.cik,f.report_period_end,f.filed,f.accessions,s.signal_date,s.permno,
            s.sector,s.own_earnings_signal,s.own_price_signal,s.customer_earnings_signal,s.customer_price_signal,i.industry_growth
            FROM signals s JOIN read_json(?,format='newline_delimited',compression='gzip',columns={
            permno:'BIGINT',holding_period:'BIGINT',cik:'VARCHAR',report_period_end:'VARCHAR',filed:'VARCHAR',accessions:'VARCHAR[]'}) f
            ON f.permno=s.permno AND f.holding_period=s.holding_period
            JOIN industry_earnings i ON i.signal_period=s.holding_period-1 AND i.sector=s.sector
            QUALIFY row_number() OVER(PARTITION BY f.cik,f.report_period_end,f.filed,to_json(f.accessions)
                ORDER BY s.signal_date,s.permno)=1''', [str(STOCK / 'stock_features.jsonl.gz')])
        snapshots = {}
        for values in cursor.fetchall():
            cik, period, filed, accessions, *evidence = values
            identity = cik, period, filed, tuple(accessions)
            if identity in snapshots:
                raise ValueError('SQL source selection duplicated issuer/report')
            snapshots[identity] = evidence
    if len(snapshots) != len(events):
        raise ValueError('Candidate coverage mismatch')
    statuses = Counter()
    for event in events:
        identity = event['cik'], event['current_period_end'], event['current_filed'], tuple(event['current_accessions'])
        if hashlib.sha256(json.dumps(identity).encode()).hexdigest() != event['event_id']:
            raise ValueError('Event identity changed')
        evidence = snapshots.pop(identity)
        issue, permno, sector, own, price, customer, customer_price, industry = evidence
        if (str(issue), permno, sector) != (event['signal_date'], event['permno'], event['sector']):
            raise ValueError('Not the first eligible as-of snapshot')
        for actual, field in [(own, 'own_growth'), (price, 'own_price'), (customer, 'customer_growth'), (customer_price, 'customer_price'), (industry, 'industry_growth')]:
            assert_close(actual, event[field], 1e-12)
        current = original[identity]
        if not check_source(current):
            raise ValueError('Current issuer report fails original source screen')
        later = [r for r in by_cik[event['cik']] if date(r['period_end']) and date(r['period_end']) > date(current['period_end'])]
        next_end = min((r['period_end'] for r in later), default=None)
        next_reports = [r for r in later if r['period_end'] == next_end]
        future = next_reports[0] if next_reports else None
        if future is None:
            state = 'no_later_intended_report'
        elif len(next_reports) != 1:
            state = 'competing_next_intended_period'
        elif any(not date(r['period_end']) and current['filed'] < r['filed'] <= future['filed'] for r in by_cik[event['cik']]):
            state = 'unknown_intervening_report_period'
        elif not 0 < (date(future['period_end']) - date(current['period_end'])).days <= 120:
            state = 'no_adjacent_10q_target'
        elif not check_source(future):
            state = 'next_intended_report_unsupported'
        elif date(future.get('current_start')) != date(current['period_end']) + dt.timedelta(days=1):
            state = 'noncontiguous_next_quarter'
        elif not date(future.get('available_date')) or issue >= date(future['available_date']):
            state = 'target_already_available_or_unknown_date'
        elif issue >= date(future['period_end']):
            state = 'target_quarter_already_ended'
        else:
            state = 'usable'
        if state != event['status']:
            raise ValueError('Wrong target selection/exclusion status')
        if future:
            for actual, field in [(future['period_end'], 'target_period_end'), (future['filed'], 'target_filed'), (future.get('available_date'), 'target_available_date'), (future['accessions'], 'target_accessions')]:
                if actual != event[field]:
                    raise ValueError('Target report evidence mismatch')
        if state == 'usable':
            assert_close(event['target_growth'], future['growth'], 1e-12)
        elif 'target_growth' in event:
            raise ValueError('Unverified target was given a growth value')
        statuses[state] += 1
    if snapshots or dict(statuses) != manifest['states']:
        raise ValueError('Incomplete candidate reconstruction')
    results = json.loads((OUT / 'forecast_results.json').read_text())
    usable = [r for r in events if r['status'] == 'usable']
    phase_checks = {}
    for phase, cutoff, end, start_year, stop_year in [('stability', '2012-12-31', '2018-12-31', 2013, 2018), ('primary', '2018-12-31', '2025-12-31', 2019, 2025)]:
        train = [r for r in usable if '2010-01-01' <= r['target_available_date'] <= cutoff]
        sample = [r for r in usable if cutoff < r['target_available_date'] <= end and r['signal_date'] >= cutoff]
        counts = Counter(r['cik'] for r in sample)
        weights = np.array([1 / (len(counts) * counts[r['cik']]) for r in sample])
        y = np.array([r['target_growth'] for r in sample])
        fields = ['own_growth', 'industry_growth', 'own_price', 'customer_price']
        predictions = {}
        for mode in ('ols', 'augmented'):
            names = fields + (['customer_growth'] if mode == 'augmented' else [])
            raw = np.array([[r[k] for k in names] for r in train])
            mean = np.array([math.fsum(column) / len(train) for column in raw.T])
            scale = np.sqrt(np.mean((raw - mean)**2, axis=0)); scale[scale == 0] = 1
            sectors = sorted({r['sector'] for r in train})[1:]
            def matrix(rows, raw_values):
                return np.column_stack([np.ones(len(rows)), (raw_values - mean)/scale,
                    np.array([[int(r['sector'] == sector) for sector in sectors] for r in rows]).reshape(len(rows), len(sectors))])
            beta = lstsq(matrix(train, raw), np.array([r['target_growth'] for r in train]), cond=1e-12, lapack_driver='gelsd')[0]
            predictions[mode] = np.clip(matrix(sample, np.array([[r[k] for k in names] for r in sample])) @ beta, -1, 1)
        predictions.update(zero=np.zeros(len(sample)), persistence=np.clip([r['own_growth'] for r in sample], -1, 1), industry=np.clip([r['industry_growth'] for r in sample], -1, 1))
        with gzip.open(OUT / (phase + '_predictions.jsonl.gz'), 'rt') as stream:
            stored = [json.loads(line) for line in stream]
        if len(stored) != len(sample):
            raise ValueError('Prediction coverage mismatch')
        largest = 0.
        for index, row in enumerate(stored):
            if row['event_id'] != sample[index]['event_id']:
                raise ValueError('Prediction target order mismatch')
            for mode, values in predictions.items():
                largest = max(largest, abs(row[mode] - values[index])); assert_close(row[mode], values[index], 1e-8)
        quarter_ids = np.array([(date(r['target_available_date']).year-start_year)*4+(date(r['target_available_date']).month-1)//3 for r in sample])
        n_quarters = (stop_year-start_year+1)*4
        starts = np.random.Generator(np.random.PCG64(17)).integers(0, n_quarters-3, size=(5000, n_quarters//4))
        independent_draws = (starts[:, :, None] + np.arange(4)).reshape(5000, n_quarters)
        actual_draws = np.load(OUT / (phase+'_bootstrap_draws.npy'), allow_pickle=False)
        if not np.array_equal(independent_draws, actual_draws):
            raise ValueError('Fixed common block draws changed')
        reported = results['phases'][phase]
        excluded = sum(cutoff < r['target_available_date'] <= end and r['signal_date'] < cutoff for r in usable)
        if (reported['training_rows'], reported['evaluation_rows'], reported['issuers'], reported['scheduled_calendar_quarters'],
                reported['excluded_decisions_before_fit_cutoff']) != (len(train), len(sample), len(counts), n_quarters, excluded):
            raise ValueError('Wrong phase coverage or cutoff metadata')
        for mode, values in predictions.items():
            assert_close(float(weights @ (y-values)**2), reported['metrics'][mode]['issuer_equal_mse'])
            assert_close(float(weights @ np.abs(y-values)), reported['metrics'][mode]['issuer_equal_mae'])
        q_weights = np.bincount(quarter_ids, weights=weights, minlength=n_quarters)
        all_positive = True
        for mode in ('ols', 'zero', 'persistence', 'industry'):
            gain = (y-predictions[mode])**2 - (y-predictions['augmented'])**2
            grouped = np.bincount(quarter_ids, weights=weights*gain, minlength=n_quarters)
            distribution = grouped[independent_draws].sum(axis=1)/q_weights[independent_draws].sum(axis=1)
            lower = float(np.partition(distribution, 62)[62])
            point = float(weights @ gain)
            assert_close(lower, reported['comparisons'][mode]['lower_one_sided_98_75'])
            assert_close(point, reported['comparisons'][mode]['issuer_equal_mse_gain'])
            assert_close(point/reported['metrics'][mode]['issuer_equal_mse'], reported['comparisons'][mode]['relative_mse_improvement'])
            all_positive = all_positive and lower > 0 and point > 0
        breadth = len(sample) >= 5000 and len(counts) >= 200 and len(set(quarter_ids.tolist())) >= 20
        improvement = (reported['metrics']['ols']['issuer_equal_mse']-reported['metrics']['augmented']['issuer_equal_mse'])/reported['metrics']['ols']['issuer_equal_mse']
        passed = breadth and improvement >= .01 and all_positive and reported['metrics']['augmented']['issuer_equal_mae'] < reported['metrics']['ols']['issuer_equal_mae']
        if bool(passed) != reported['primary_style_candidate_screen_pass']:
            raise ValueError('Wrong candidate decision')
        phase_checks[phase] = dict(training_reports=len(train), verified_predictions=len(sample), maximum_prediction_difference=largest, fixed_draws_reproduced=True, candidate_pass_confirmed=bool(passed))
    files = [Path(__file__), context, OUT / 'dataset_manifest.json', OUT / 'events.jsonl.gz', OUT / 'forecast_results.json', OUT / 'evaluation_inputs_freeze.json']
    files.extend(OUT / (phase+suffix) for phase in ('stability', 'primary') for suffix in ('_predictions.jsonl.gz', '_bootstrap_draws.npy'))
    result = dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), passed=True, reconstructed_first_snapshots=len(events),
                  verified_forward_quarter_labels=statuses['usable'], source_and_coverage_states=dict(statuses), phases=phase_checks,
                  hashes={str(p.relative_to(ROOT)): sha(p) for p in files},
                  profitable_edge_verified=False, analyst_or_dollar_eps_superiority_verified=False,
                  scope='Independent SQL first-snapshot selection, raw same-filing source screen, intended target/exclusion/chronology checks, SciPy fits, every stored forecast, issuer-equal metrics, separately generated block draws and candidate decisions. No production forecast/preparation helper import. This remains retrospective bounded-growth research.')
    with destination.open('x') as stream:
        json.dump(result, stream, indent=2)
    print(json.dumps({k: v for k, v in result.items() if k != 'hashes'}, indent=2))


if __name__ == '__main__':
    main()
