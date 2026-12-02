"""Full synthetic screening programs, with network disabled and real data absent."""
import datetime as dt
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
CODE = ('diagnose_sec_eps_income_signs_v2.py', 'build_sec_income_screened_features_v2.py',
        'audit_sec_income_screened_features_v2.py')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + '\n')


def rows(path, values):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = ''.join(json.dumps(value) + '\n' for value in values)
    if path.suffix == '.gz':
        with gzip.open(path, 'wt') as stream:
            stream.write(text)
    else:
        path.write_text(text)


def fixture():
    with tempfile.TemporaryDirectory(prefix='sec-income-screen-synthetic-') as tmp:
        root = Path(tmp).resolve()
        source = root / 'data/acquired/sec_income_sign_controls_20261126'
        original = root / 'output/sec_stock_earnings_features_v1'
        reports = root / 'output/sec_reported_earnings_v1'
        screened = root / 'output/sec_stock_earnings_income_screen_v1'
        src = root / 'src'
        src.mkdir()
        for name in CODE:
            shutil.copyfile(PROJECT / 'src' / name, src / name)
        (src / 'sitecustomize.py').write_text("import os,socket\ndef denied(*a,**k):\n    raise RuntimeError('No networking in synthetic EPS screen fixture')\nsocket.socket=denied\nsocket.create_connection=denied\nos.environ['SEC_SCREEN_SYNTHETIC_NETWORK_DISABLED']='1'\n")
        ciks = [f'{n:010d}' for n in range(1, 4183)]
        write(source / 'plan.json', dict(ciks=ciks, synthetic_test_only=True))
        income_records = {c: dict(cik=c, tag='NetIncomeLoss', status='concept_absent', http_status=404,
                                  synthetic_test_only=True) for c in ciks}
        eps_records = []
        report_rows = []
        features = []

        def fact(cik, side, value):
            year = '2023' if side == 'current' else '2022'
            return dict(form='10-Q', accn=cik + '-23-000001', filed='2023-05-01',
                        start=year + '-01-01', end=year + '-03-31', val=value)

        def concept(directory, cik, tag, unit, facts):
            path = directory / 'concepts' / f'CIK{cik}_{tag}.json'
            write(path, dict(cik=int(cik), taxonomy='us-gaap', tag=tag, units={unit: facts}, synthetic_test_only=True))
            return dict(cik=cik, tag=tag, status='acquired', path=str(path.relative_to(root)),
                        sha256=sha(path), bytes=path.stat().st_size, synthetic_test_only=True)

        for number, cik in enumerate(ciks[:7], 1):
            state = 'missing_valid_same_accession_pair' if number == 5 else 'usable'
            report = dict(cik=cik, period_end='2023-03-31', filed='2023-05-01',
                          accessions=[cik + '-23-000001'], status=state,
                          concept='EarningsPerShareDiluted', current_start='2023-01-01', current_end='2023-03-31',
                          prior_start='2022-01-01', prior_end='2022-03-31', current_eps='0' if number == 6 else '1', prior_eps='.5')
            if number == 1:
                report['accessions'] += [cik + '-23-000002', cik + '-23-000003']
            report_rows.append(report)
            feature = dict(cik=cik, permno=number, signal_period=24280, holding_period=24281,
                           report_period_end=report['period_end'], filed=report['filed'],
                           accessions=report['accessions'], status=state)
            if state == 'usable':
                feature.update(growth=.333, decimal_growth='.333')
            features.append(feature)
            directory = root / 'data/acquired/sec_graph_earnings_20261126'
            eps_facts = [fact(cik, side, report[side + '_eps']) for side in ('current', 'prior')]
            if number == 1:
                eps_facts += [dict(f, accn=accn) for accn in report['accessions'][1:] for f in eps_facts[:2]]
            eps_records.append(concept(directory, cik, 'EarningsPerShareDiluted', 'USD/shares', eps_facts))
            if number == 3:
                eps_records.append(concept(directory, cik, 'EarningsPerShareBasicAndDiluted', 'USD/shares', [fact(cik, 'current', 2)]))
            else:
                eps_records.append(dict(cik=cik, tag='EarningsPerShareBasicAndDiluted', status='concept_absent', http_status=404))
            if number != 4:
                income_facts = [fact(cik, side, -100 if number == 2 else 100) for side in ('current', 'prior')]
                if number == 1:
                    income_facts += [dict(f, accn=accn) for accn in report['accessions'][1:] for f in income_facts[:2]]
                if number == 7:
                    income_facts.append(fact(cik, 'current', 200))
                income_records[cik] = concept(source, cik, 'NetIncomeLoss', 'USD', income_facts)
        features.append(dict(features[0], signal_period=24281, holding_period=24282))
        features.append(dict(permno=8, status='stale_report', signal_period=24280))
        rows(reports / 'reports.jsonl.gz', report_rows)
        write(reports / 'manifest.json', dict(report_count=len(report_rows), reports_sha256=sha(reports / 'reports.jsonl.gz'), synthetic_test_only=True))
        rows(original / 'stock_features.jsonl.gz', features)
        write(original / 'manifest.json', dict(stock_month_rows=len(features), features_sha256=sha(original / 'stock_features.jsonl.gz'), synthetic_test_only=True))
        write(original / 'independent_stock_feature_audit.json', dict(passed=True, synthetic_test_only=True,
              hashes={str((original / 'manifest.json').relative_to(root)): sha(original / 'manifest.json')}))
        rows(root / 'data/acquired/sec_graph_earnings_20261126/acquisition_journal.jsonl', eps_records)
        rows(root / 'data/acquired/sec_earnings_industry_controls_20261126/acquisition_journal.jsonl', [])
        rows(source / 'acquisition_journal.jsonl', income_records.values())
        write(source / 'acquisition_status.json', dict(state='completed', completed_jobs=4182, synthetic_test_only=True))
        write(source / 'terminal_execution_verification.json', dict(exit_code=0, journal_sha256=sha(source / 'acquisition_journal.jsonl'), synthetic_test_only=True))
        write(root / 'output/sec_eps_income_sign_diagnostic_v2/manifest.json', dict(prefix_only=False, source_records=4182,
              journal_prefix_sha256=sha(source / 'acquisition_journal.jsonl'), synthetic_test_only=True))
        write(source / 'screen_multiple_originals_correction_pre_payoff_freeze.json', dict(synthetic_test_only=True,
              hashes={str((src / name).relative_to(root)): sha(src / name) for name in CODE}))
        before = {str(p.relative_to(root)): sha(p) for folder in (root / 'data', original, reports)
                  for p in folder.rglob('*') if p.is_file()}
        env = dict(os.environ, PYTHONPATH=str(src))
        env.pop('SEC_SCREEN_V2_FIXTURE_REPORT', None)

        def run(command):
            driver = "import os,runpy,sys; assert os.environ.get('SEC_SCREEN_SYNTHETIC_NETWORK_DISABLED')=='1'; target=sys.argv.pop(1); runpy.run_path(target,run_name='__main__')"
            return subprocess.run([sys.executable, '-c', driver, str(src / command)], cwd=root, env=env,
                                  capture_output=True, text=True, timeout=30)

        for command in CODE[1:]:
            result = run(command)
            if result.returncode:
                raise AssertionError(command + ' failed:\n' + result.stderr[-6000:])
        manifest = json.loads((screened / 'manifest.json').read_text())
        audit = json.loads((screened / 'independent_stock_feature_audit.json').read_text())
        if (not audit['passed'] or audit['stock_month_rows_verified'] != 9 or
                audit['usable_stock_months_verified'] != 2 or audit['masked_original_usable_features'] != 5 or
                manifest['report_screen_counts'] != {'accepted': 1, 'unsupported_income_sign': 4, 'competing_alternate_eps': 1}):
            raise AssertionError('Synthetic full-program screening inventory differs')
        for path, expected in before.items():
            if sha(root / path) != expected:
                raise AssertionError('Synthetic original source/panel was changed')
        # An independently audited key with an altered accepted value must fail,
        # even if the generated manifest is rehashed to match the tampered file.
        audit_bytes = (screened / 'independent_stock_feature_audit.json').read_bytes()
        (screened / 'independent_stock_feature_audit.json').unlink()
        with gzip.open(screened / 'stock_features.jsonl.gz', 'rt') as stream:
            altered = [json.loads(line) for line in stream]
        altered[0]['growth'] = .9
        rows(screened / 'stock_features.jsonl.gz', altered)
        manifest['features_sha256'] = sha(screened / 'stock_features.jsonl.gz')
        write(screened / 'manifest.json', manifest)
        rejected = run('audit_sec_income_screened_features_v2.py')
        if rejected.returncode == 0 or 'Incorrect mask' not in rejected.stderr:
            raise AssertionError('Independent auditor failed to reject an altered accepted EPS growth')
        result = dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), passed=True, synthetic_test_only=True,
                      actual_historical_data_used=False, network_forbidden_in_child_processes=True,
                      synthetic_control_inventory=4182, synthetic_reports=7, synthetic_stock_keys=9, matching_original_accessions_in_one_report=3,
                      accepted_stock_keys=2, masked_stock_keys=5, original_unknown_keys_preserved=2,
                      original_sources_and_features_unchanged=True,
                      altered_accepted_growth_rejected_even_after_manifest_rehash=True,
                      independent_audit_sha256_before_tamper=hashlib.sha256(audit_bytes).hexdigest(),
                      new_strategy_payoffs_scored=False,
                      tested_implementation_hashes={str(Path('src') / name): sha(PROJECT / 'src' / name) for name in CODE})
    return result


class ScreenIntegrationV2Tests(unittest.TestCase):
    def test_full_screen_and_independent_audit_without_network(self):
        result = fixture()
        self.assertTrue(result['passed'])
        output = os.environ.get('SEC_SCREEN_V2_FIXTURE_REPORT')
        if output:
            with Path(output).open('x') as stream:
                json.dump(result, stream, indent=2)
                stream.write('\n')


if __name__ == '__main__':
    unittest.main()
