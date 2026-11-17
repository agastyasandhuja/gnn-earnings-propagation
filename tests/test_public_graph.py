import csv
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from build_public_graph import build

class GraphTests(unittest.TestCase):
    def test_claim_availability_direction_and_isolates(self):
        claim={'source':'A','target':'B','relationship':'SUPPLY','start_date':'2020-01-01','end_date':'',
               'publication_date':'2021-01-01','available_date':'2021-01-02',
               'source_url':'https://example.com','evidence':'Disclosure.', 'confidence':'direct', 'history_coverage':'single disclosure'}
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            build([claim],{'A','B','C'},out)
            with (out/'nodes.csv').open() as f: self.assertEqual(len(list(csv.DictReader(f))),3)
            with (out/'supply_edges.csv').open() as f: self.assertEqual(next(csv.DictReader(f))['supplier'],'A')
            with (out/'year_end_snapshots.csv').open() as f:
                snapshots=list(csv.DictReader(f))
            self.assertEqual(snapshots[0]['snapshot_date'],'2021-12-31')
            self.assertIn('>C</text>', (out/'graph_2025.svg').read_text())

if __name__ == '__main__': unittest.main()
