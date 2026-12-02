"""Same fixed concept client for the separately frozen 29-issuer supplement."""
import datetime as dt
import json
import sys
from pathlib import Path

import acquire_sec_graph_earnings as client


if __name__ == '__main__':
    original = client.OUT
    parent = json.loads((original / 'acquisition_status.json').read_text())
    ready = parent['state'] in ('completed', 'completed_with_source_errors')
    destination = client.ROOT / 'data/acquired/sec_earnings_industry_controls_20261126'
    if '--dry-run' not in sys.argv:
        if not ready:
            raise ValueError('Finish and verify the original execution handle before supplemental requests')
        context_path = destination / 'wrapper_context_freeze.json'
        record = {'wrapper_sha256': client.sha(Path(__file__)),
                  'original_client_sha256': client.sha(client.ROOT / 'src/acquire_sec_graph_earnings.py'),
                  'supplemental_protocol_sha256': client.sha(destination / 'protocol_freeze.json')}
        if context_path.exists():
            saved = json.loads(context_path.read_text())
            for k, value in record.items(): assert saved[k] == value
        else:
            context_path.write_text(json.dumps({**record, 'at_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
                'purpose': 'Unchanged public concept client, endpoints, rate limits and CIK validation; output redirected to the frozen non-graph industry-control supplement.',
                'strategy_payoffs_scored': False}, indent=2) + '\n')
    print(json.dumps({'stage_ready': ready, 'original_source_state': parent['state'],
                      'supplemental_issuer_count': 29}), flush=True)
    client.OUT = destination
    client.main()
