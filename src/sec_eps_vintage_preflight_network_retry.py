"""Same fixed SEC request after sandbox DNS failure; preserve the first attempt."""
import datetime as dt
import json
from pathlib import Path

import sec_eps_vintage_preflight as pilot


if __name__ == '__main__':
    previous = pilot.OUT / 'preflight_results.json'
    failed = json.loads(previous.read_text())
    assert failed['issuers']['PG']['error_type'] == 'URLError'
    assert 'nodename nor servname' in failed['issuers']['PG']['detail']
    pilot.OUT = pilot.ROOT / 'data/acquired/sec_eps_vintage_preflight_20261126_network_retry'
    pilot.OUT.mkdir(exist_ok=True)
    plan = pilot.OUT / 'network_retry_context.json'
    if plan.exists(): raise ValueError('Preserve first network retry')
    plan.write_text(json.dumps({'at_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
        'wrapper_sha256': pilot.sha(Path(__file__)), 'original_failure_sha256': pilot.sha(previous),
        'reason': 'Sandbox DNS resolution failed before any SEC response. Retry the same fixed requests with network permission; no changed endpoint, identity, user agent or source-selection rule.',
        'strategy_payoffs_scored': False}, indent=2)+'\n')
    pilot.main()
