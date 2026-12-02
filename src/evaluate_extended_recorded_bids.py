"""Preserve the first run and record an exit-rule compliance correction."""
import datetime as dt
import hashlib
import json
from pathlib import Path
import shutil
import extended_options_screen as screen
from options_recorded_bid_engine import simulate_recorded_bids


if __name__ == '__main__':
    original = screen.OUT
    target = screen.ROOT / 'output/extended_options_recorded_bids'
    target.mkdir(exist_ok=False, parents=True)
    for name in ('prepared.json', 'quotes.json'):
        shutil.copyfile(original / name, target / name)
    freeze = json.loads((original / 'freeze.json').read_text())
    for path in (Path(__file__), screen.ROOT / 'src/options_recorded_bid_engine.py'):
        with path.open('rb') as source:
            freeze['hashes'][str(path.relative_to(screen.ROOT))] = hashlib.file_digest(source, 'sha256').hexdigest()
    freeze['correction_frozen_utc'] = dt.datetime.now(dt.timezone.utc).isoformat()
    freeze['correction'] = 'Sell at recorded positive bids as the protocol states; do not additionally require a valid ask at exit. Record ask caveats. Missing bids still fail.'
    freeze['prior_run'] = str((original / 'results.json').relative_to(screen.ROOT))
    freeze['first_run_already_inspected'] = True
    (target / 'freeze.json').write_text(json.dumps(freeze, indent=2))
    screen.OUT = target
    screen.simulate = simulate_recorded_bids
    screen.evaluate()
