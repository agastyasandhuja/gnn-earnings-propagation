"""Synthetic source-snapshot round trip; no actual data or network requests."""
import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT=Path(__file__).resolve().parents[1]
CODE=('merge_sec_submissions_recovery.py','audit_sec_resolved_metadata.py',
      'audit_sec_reported_earnings_v3.py','sec_filing_history_large.py','sec_earnings_reference.py')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2)+'\n')


def write_rows(path,values):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(''.join(json.dumps(value,sort_keys=True)+'\n' for value in values))


def block(cik,has_report=False):
    if not has_report:return dict(accessionNumber=[],filingDate=[],reportDate=[],form=[])
    return dict(accessionNumber=[cik+'-23-000001'],filingDate=['2023-05-01'],reportDate=['2023-03-31'],form=['10-Q'])


def raw_record(root,directory,name,value,provenance='synthetic_fixture'):
    path=directory / 'raw' / name;write_json(path,value)
    return dict(name=name,url='https://data.sec.gov/submissions/'+name,status='acquired',
                path=str(path.relative_to(root)),bytes=path.stat().st_size,sha256=sha(path),
                provenance=provenance,synthetic_test_data=True)


def extracted(root,directory,cik,archives):
    name='CIK'+cik+'_filings.json';path=directory / name
    write_json(path,dict(cik=cik,filings=[dict(accession=cik+'-23-000001',filed='2023-05-01',report_date='2023-03-31',form='10-Q')],
                         root_source='CIK'+cik+'.json',required_archives=archives))
    return dict(cik=cik,status='complete',path=str(path.relative_to(root)),sha256=sha(path),
                original_10q_rows=1,amendment_rows=0,synthetic_test_data=True)


def attest(directory,issuers,sources):
    write_rows(directory / 'issuer_journal.jsonl',issuers.values());write_rows(directory / 'source_journal.jsonl',sources.values())
    write_json(directory / 'acquisition_status.json',dict(state='completed_with_history_exceptions' if any(r['status']!='complete' for r in issuers.values()) else 'completed',
               issuers_scheduled=len(issuers),issuers_completed=len(issuers),source_files_attempted=len(sources),synthetic_test_data=True))
    write_json(directory / 'terminal_execution_verification.json',dict(actual_execution_terminal_verified=True,observed_execution_exit_code=0,
        acquisition_status_sha256=sha(directory / 'acquisition_status.json'),source_journal_sha256=sha(directory / 'source_journal.jsonl'),
        issuer_journal_sha256=sha(directory / 'issuer_journal.jsonl'),synthetic_test_data=True))


def run_fixture():
    with tempfile.TemporaryDirectory(prefix='sec-metadata-synthetic-') as tmp:
        root=Path(tmp).resolve();src=root / 'src';src.mkdir()
        for name in CODE:shutil.copyfile(PROJECT / 'src' / name,src / name)
        (src / 'sitecustomize.py').write_text("import os,socket\ndef denied(*args, **kwargs):\n    raise RuntimeError('Network forbidden in synthetic metadata fixture')\nsocket.socket=denied\nsocket.create_connection=denied\nos.environ['SEC_SYNTHETIC_NETWORK_DISABLED']='1'\n")
        original=root / 'data/acquired/sec_graph_submissions_20261126'
        recovery=root / 'data/acquired/sec_graph_submissions_recovery_20261126'
        original.mkdir(parents=True);recovery.mkdir(parents=True)
        controls=root / 'data/acquired/sec_earnings_industry_controls_20261126';controls.mkdir(parents=True)
        ciks=[str(n).zfill(10) for n in range(1,4183)]
        (controls / 'combined_issuer_ciks.txt').write_text('\n'.join(ciks)+'\n')
        original_sources={};original_issuers={}
        for cik in ciks:
            name='CIK'+cik+'.json'
            original_sources[name]=dict(name=name,url='https://data.sec.gov/submissions/'+name,status='source_absent',http_status=404,synthetic_test_data=True)
            original_issuers[cik]=dict(cik=cik,status='unverified_history',reason='missing_or_failed_root_history',synthetic_test_data=True)
        selected=['0000000123','0000000456'];recovered_sources={};recovered_issuers={}
        for index,cik in enumerate(selected):
            archives=[dict(name=f'CIK{cik}-submissions-{n:03}.json',filingFrom='2009-01-01',filingTo='2025-12-31') for n in range(1,26)]
            document=dict(cik=int(cik),filings=dict(recent=block(cik),files=archives))
            name='CIK'+cik+'.json'
            if index==0:
                document['padding']='x'*(4*1024**2)
                original_sources[name]=dict(name=name,url='https://data.sec.gov/submissions/'+name,status='source_error',
                    error_type='ValueError',detail='Metadata exceeds response bound',synthetic_test_data=True)
                recovered_sources[name]=raw_record(root,recovery,name,document)
            else:
                original_sources[name]=raw_record(root,original,name,document)
                original_issuers[cik]['reason']='Excessive or duplicate overlapping archive list'
                recovered_sources[name]=raw_record(root,recovery,name,document,'byte_verified_original_response')
                recovered_sources[name]['original_source_sha256']=original_sources[name]['sha256']
            for n,archive in enumerate(archives):
                recovered_sources[archive['name']]=raw_record(root,recovery,archive['name'],block(cik,n==0))
            recovered_issuers[cik]=extracted(root,recovery,cik,archives)
        preserved='0000000789';name='CIK'+preserved+'.json'
        original_sources[name]=raw_record(root,original,name,dict(cik=int(preserved),filings=dict(recent=block(preserved,True),files=[])))
        original_issuers[preserved]=extracted(root,original,preserved,[])
        attest(original,original_issuers,original_sources);attest(recovery,recovered_issuers,recovered_sources)
        write_json(original / 'acquisition_freeze.json',dict(hashes={},synthetic_test_data=True))
        implementation_hashes={str((src / name).relative_to(root)):sha(src / name) for name in CODE}
        write_json(original / 'metadata_merge_implementation_pre_feature_freeze.json',dict(hashes=implementation_hashes,synthetic_test_data=True))
        write_json(recovery / 'recovery_freeze.json',dict(selected_ciks=selected,hashes={
            str((original / 'source_journal.jsonl').relative_to(root)):sha(original / 'source_journal.jsonl'),
            str((original / 'issuer_journal.jsonl').relative_to(root)):sha(original / 'issuer_journal.jsonl')},synthetic_test_data=True))
        before={str(path.relative_to(root)):sha(path) for directory in (original,recovery) for path in directory.rglob('*') if path.is_file()}
        env=dict(os.environ,PYTHONPATH=str(src));env.pop('SEC_MERGE_FIXTURE_REPORT',None)
        for command in ('merge_sec_submissions_recovery.py','audit_sec_resolved_metadata.py'):
            driver="import os,runpy,sys; assert os.environ.get('SEC_SYNTHETIC_NETWORK_DISABLED')=='1'; target=sys.argv.pop(1); runpy.run_path(target,run_name='__main__')"
            process=subprocess.run([sys.executable,'-c',driver,str(src / command)],cwd=root,env=env,capture_output=True,text=True,timeout=60)
            if process.returncode:raise AssertionError(command+' failed:\n'+process.stderr[-6000:])
        canonical=root / 'data/acquired/sec_graph_submissions_resolved_20261126'
        manifest=json.loads((canonical / 'merge_manifest.json').read_text());audit=json.loads((canonical / 'independent_metadata_audit.json').read_text())
        if (not audit['passed'] or manifest['original_universe_issuers']!=4182
                or manifest['histories_recovered_before_feature_scoring']!=2
                or manifest['history_states']!={'complete':3,'unverified_history':4179}
                or audit['original_10q_rows_verified']!=3):raise AssertionError('Synthetic complete-universe reconstruction differs')
        for name,value in before.items():
            if sha(root / name)!=value:raise AssertionError('Synthetic original/recovery inputs were modified')
        result=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),passed=True,synthetic_test_only=True,
            actual_historical_data_used=False,network_forbidden_in_child_processes=True,synthetic_universe_issuers=4182,
            synthetic_recovered_histories=2,synthetic_preserved_complete_histories=1,
            synthetic_remaining_explicit_unknown_histories=4179,
            original_and_recovery_inputs_unchanged=True,independent_canonical_metadata_audit_passed_on_fixture=True,
            source_limit_cases=['root larger than 4 MiB','25 required archives','byte-verified original cache'],
            actual_historical_features_built=False,new_strategy_payoffs_scored=False,
            tested_implementation_hashes={str(Path('src') / name):sha(PROJECT / 'src' / name) for name in CODE})
    return result


class SyntheticMetadataIntegrationTests(unittest.TestCase):
    def test_complete_canonical_merge_and_independent_audit_without_network(self):
        result=run_fixture()
        self.assertTrue(result['passed'])
        output=os.environ.get('SEC_MERGE_FIXTURE_REPORT')
        if output:
            with Path(output).open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')


if __name__=='__main__':unittest.main()
