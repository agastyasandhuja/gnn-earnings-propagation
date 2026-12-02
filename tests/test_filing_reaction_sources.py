import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from prepare_filing_reaction_sources import schedule

SESSIONS=['2018-12-27','2018-12-28','2018-12-31','2019-01-02','2019-01-03','2019-01-04',
          '2019-01-07','2019-01-08','2019-01-09','2019-01-10','2019-01-11','2019-01-14','2019-01-15','2019-01-16']


def row(filed,acceptance):
    return dict(cik='0000001750',accessionNumber='0000001750-19-000001',filingDate=filed,acceptanceDateTime=acceptance)


def test_after_hours_and_weekend_use_strictly_later_session():
    result=schedule(row('2019-01-04','2019-01-05T01:00:00Z'),SESSIONS)
    assert result['effective_filing_date']=='2019-01-04'
    assert result['signal_date']=='2019-01-07' and result['entry_date']=='2019-01-08'
    assert result['exit_date']=='2019-01-15' and result['exit_index']-result['entry_index']==5
    assert result['graph_date']=='2018-12-31'


def test_later_acceptance_date_overrides_official_filing_date():
    result=schedule(row('2019-01-04','2019-01-08T02:00:00Z'),SESSIONS)
    assert result['effective_filing_date']=='2019-01-07' and result['signal_date']=='2019-01-08'


def test_graph_snapshot_precedes_entire_three_return_window():
    result=schedule(row('2019-01-02','2019-01-02T12:00:00Z'),SESSIONS)
    assert result['first_signal_return_date']=='2018-12-31'
    assert result['graph_date']=='2018-11-30' and result['entry_date']=='2019-01-04'
    assert result['exit_date']=='2019-01-11'


def test_final_phase_sessions_and_naive_clocks_remain_unusable():
    result=schedule(row('2025-12-29','2025-12-29T12:00:00Z'),['2025-12-26','2025-12-29','2025-12-30','2025-12-31'])
    assert result['status']=='final_five_session_entry_prohibited'
    with pytest.raises(ValueError,match='offset'):schedule(row('2019-01-04','2019-01-04T12:00:00'),SESSIONS)
