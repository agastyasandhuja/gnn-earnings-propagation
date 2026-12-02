"""Reuse unchanged frozen graph/account stages with explicit screened paths."""
import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'data/acquired/sec_income_sign_controls_20261126'
FEATURES = ROOT / 'output/sec_stock_earnings_income_screen_v1'
FORM = ROOT / 'output/sec_earnings_graph_income_screen_v3'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('formation', 'repeat-formation', 'audit-formation', 'accounts', 'audit-accounts'))
    args = parser.parse_args()
    freeze_path = SOURCE / 'screen_graph_aggregation_order_pre_payoff_freeze.json'
    for name, expected in json.loads(freeze_path.read_text())['hashes'].items():
        if sha(ROOT / name) != expected:
            raise ValueError('Changed screened-stage implementation/context')
    quality = json.loads((FEATURES / 'independent_stock_feature_audit.json').read_text())
    if quality.get('passed') is not True:
        raise ValueError('Independent screened-feature audit required')
    for name, expected in quality['hashes'].items():
        if sha(ROOT / name) != expected:
            raise ValueError('Changed screened audited dependency')
    if args.stage in ('accounts', 'audit-accounts'):
        replay = json.loads((FORM / 'deterministic_replay_audit.json').read_text())
        if replay.get('passed') is not True:
            raise ValueError('Exact repeated formation verification required')
        for name, expected in replay['hashes'].items():
            if sha(ROOT / name) != expected:
                raise ValueError('Changed deterministic replay input')
        graph = json.loads((FORM / 'independent_formation_audit.json').read_text())
        if graph.get('passed') is not True:
            raise ValueError('Independent screened graph audit required')
        for name, expected in graph['hashes'].items():
            if sha(ROOT / name) != expected:
                raise ValueError('Changed independently audited graph dependency')
    if args.stage in ('formation', 'repeat-formation'):
        import prepare_sec_earnings_graph_v3 as stage
        stage.FEATURES, stage.OUT = FEATURES, (FORM if args.stage == 'formation' else FORM.with_name(FORM.name + '_repeatcheck'))
    elif args.stage == 'audit-formation':
        import audit_sec_earnings_graph as stage
        stage.FEATURES, stage.FORM = FEATURES, FORM
    elif args.stage == 'accounts':
        import evaluate_sec_earnings_graph as stage
        stage.FORM, stage.OUT = FORM, FORM / 'accounts_v1'
    else:
        import audit_sec_earnings_accounts as stage
        stage.FORM, stage.OUT = FORM, FORM / 'accounts_v1'
    invocation = dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), stage=args.stage,
                      wrapper_sha256=sha(Path(__file__)), reused_module_sha256=sha(Path(stage.__file__)),
                      screen_freeze_sha256=sha(freeze_path), features=str(FEATURES.relative_to(ROOT)),
                      formation=str(FORM.relative_to(ROOT)), unchanged_original_modules=True)
    with (SOURCE / ('screened_' + FORM.name + '_' + args.stage + '_invocation.json')).open('x') as stream:
        json.dump(invocation, stream, indent=2)
    # Existing stage CLIs accept no positional stage argument.
    sys.argv = [stage.__file__]
    stage.main()


if __name__ == '__main__':
    main()
