import sys
import unittest
import hashlib
import json
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from acquire_broad_earnings import Archive, literal, choose_candidates, new_observations


class ArchiveTests(unittest.TestCase):
    def test_sql_values_fail_closed(self):
        for value in ["A' OR 1=1", '../PG', 'A\\B', '', 'aapl']:
            with self.assertRaises(ValueError):
                literal(value, '[A-Z]{1,5}')

    def test_selection_is_stable_and_ignores_return_columns(self):
        rows = [{'act_symbol': s, 'future_return': r} for s,r in [('AAA',1),('BBB',-1),('CCC',2)]]
        self.assertEqual(choose_candidates(rows, {'CCC'}), choose_candidates(rows[::-1], {'CCC'}))
        self.assertNotIn('CCC', choose_candidates(rows, {'CCC'}))

    def test_revisions_and_readditions_do_not_manufacture_news(self):
        baseline = [{'act_symbol':'AAA','period_end_date':'2024-06-30','reported':'1','estimate':'.9'}]
        def change(symbol, period, actual, kind, time):
            return {'observed_utc':time,'commit':'c','row':{'diff_type':kind,
                'to_act_symbol':symbol,'to_period_end_date':period,'to_reported':actual,'to_estimate':'1'}}
        changes = [change('AAA','2024-06-30','1.5','modified','2024-10-01'),
                   change('AAA','2024-09-30',None,'added','2024-10-01'),
                   change('AAA','2024-09-30','1.2','modified','2024-11-01'),
                   change('AAA','2024-09-30','1.4','added','2024-11-08')]
        result = new_observations(baseline,changes)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]['reported'],'1.2')
        self.assertEqual(result[0]['observed_utc'],'2024-11-01')

    def test_truncated_cached_result_cannot_pass_as_complete(self):
        with tempfile.TemporaryDirectory() as directory:
            sql='SELECT safe_test'
            path=Path(directory)/(hashlib.sha256(sql.encode()).hexdigest()+'.json')
            path.write_text(json.dumps({'sql_query':sql,'response':{
                'query_execution_status':'RowLimit','rows':[{'value':1}]}}))
            with self.assertRaisesRegex(ValueError,'incomplete archive query'):
                Archive(directory).query(sql)

    def test_issuer_rename_does_not_create_duplicate_quarter(self):
        baseline=[{'act_symbol':'ERJ','period_end_date':'2024-06-30','reported':'1','estimate':'.9'}]
        def change(period):
            return {'observed_utc':'2025-11-10','commit':'c','row':{'diff_type':'added',
                'to_act_symbol':'EMBJ','to_period_end_date':period,'to_reported':'1','to_estimate':'.9'}}
        events=new_observations(baseline,[change('2024-06-30'),change('2025-09-30')],{'EMBJ':'ERJ'})
        self.assertEqual(len(events),1)
        self.assertEqual(events[0]['act_symbol'],'ERJ')
        self.assertEqual(events[0]['source_symbol'],'EMBJ')

    def test_pagination_checks_full_last_page_and_keeps_all_rows(self):
        archive=object.__new__(Archive)
        responses=[list(range(200)),[200]]
        calls=[]
        def query(sql):
            calls.append(sql)
            return responses[len(calls)-1]
        archive.query=query
        self.assertEqual(archive.pages('SELECT test ORDER BY id'),list(range(201)))
        self.assertTrue(calls[-1].endswith('OFFSET 200'))


if __name__ == '__main__':
    unittest.main()
