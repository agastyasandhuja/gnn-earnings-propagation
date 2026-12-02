import unittest
from src.options_source_probe import complete_rows


class SourceCompletionTests(unittest.TestCase):
    def test_rejects_truncated_api_response(self):
        with self.assertRaises(ValueError):
            complete_rows({'query_execution_status': 'RowLimit', 'rows': [{'bid': '1.00'}]})

    def test_empty_success_is_distinct_from_missing_or_failed(self):
        self.assertEqual(complete_rows({'query_execution_status': 'Success', 'rows': []}), [])
        for response in ({'query_execution_status': 'Success'}, {'query_execution_status': 'Error', 'rows': []}):
            with self.assertRaises(ValueError):
                complete_rows(response)
