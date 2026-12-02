# Reported customer earnings growth

Replace customer momentum with original-filing GAAP EPS growth. The verified recent account prefix trails the market.

[Research report](docs/sec-reported-earnings-graph-results.md).

## Code to read

- [sec_reported_earnings.py](src/sec_reported_earnings.py)
- [run_sec_income_screened_graph_v5.py](src/run_sec_income_screened_graph_v5.py)
- [evaluate_sec_earnings_graph.py](src/evaluate_sec_earnings_graph.py)

## Tests introduced here

- [test_acquire_sec_graph_earnings.py](tests/test_acquire_sec_graph_earnings.py)
- [test_sec_concept_schema_quarantine.py](tests/test_sec_concept_schema_quarantine.py)
- [test_sec_earnings_account_audit.py](tests/test_sec_earnings_account_audit.py)
- [test_sec_earnings_graph_formation.py](tests/test_sec_earnings_graph_formation.py)
- [test_sec_earnings_graph_screen.py](tests/test_sec_earnings_graph_screen.py)
- [test_sec_earnings_identity.py](tests/test_sec_earnings_identity.py)
- [test_sec_earnings_reference.py](tests/test_sec_earnings_reference.py)
- [test_sec_eps_income_signs.py](tests/test_sec_eps_income_signs.py)
- [test_sec_eps_vintage_preflight.py](tests/test_sec_eps_vintage_preflight.py)
- [test_sec_filing_history.py](tests/test_sec_filing_history.py)
- [test_sec_graph_audit.py](tests/test_sec_graph_audit.py)
- [test_sec_graph_export.py](tests/test_sec_graph_export.py)
- [test_sec_graph_ordered_averages.py](tests/test_sec_graph_ordered_averages.py)
- [test_sec_income_screen.py](tests/test_sec_income_screen.py)
- [test_sec_income_screen_integration.py](tests/test_sec_income_screen_integration.py)
- [test_sec_income_screen_integration_v2.py](tests/test_sec_income_screen_integration_v2.py)
- [test_sec_income_screen_multiple_originals.py](tests/test_sec_income_screen_multiple_originals.py)
- [test_sec_metadata_integration.py](tests/test_sec_metadata_integration.py)
- [test_sec_metadata_merge.py](tests/test_sec_metadata_merge.py)
- [test_sec_metadata_source_recovery.py](tests/test_sec_metadata_source_recovery.py)
- [test_sec_report_assembly.py](tests/test_sec_report_assembly.py)
- [test_sec_report_source_audit.py](tests/test_sec_report_source_audit.py)
- [test_sec_reported_earnings.py](tests/test_sec_reported_earnings.py)
- [test_sec_security_earnings.py](tests/test_sec_security_earnings.py)
- [test_sec_stock_feature_audit.py](tests/test_sec_stock_feature_audit.py)
- [test_wrds_sec_identity.py](tests/test_wrds_sec_identity.py)

[All research pivots](https://github.com/agastyasandhuja/gnn-earnings-propagation/blob/research/overview/docs/pivots.md).
