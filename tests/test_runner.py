import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class RunnerTests(unittest.TestCase):
    def test_missing_data_has_actionable_message_and_no_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'results'
            run = subprocess.run([sys.executable, str(ROOT/'run.py'), '--use-partial-nvda-graph', '--crsp', str(Path(tmp)/'missing-crsp.csv'), '--fundq', str(Path(tmp)/'missing-fundq.csv'), '--output', str(out)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 2)
            self.assertIn('Missing CRSP daily return export', run.stderr)
            self.assertIn('Missing Compustat earnings export', run.stderr)
            self.assertFalse(out.exists())

if __name__ == '__main__': unittest.main()
