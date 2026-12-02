import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from inventory_earnings_release_candidates import extract,has_earnings_item,acceptance_state


def test_item_is_exact_not_substring():
    assert has_earnings_item('2.02,9.01') and has_earnings_item('9.01, 2.02 ')
    assert not has_earnings_item('12.02') and not has_earnings_item(None)


def test_preserve_acceptance_as_candidate_not_public_release():
    block=dict(form=['8-K','8-K/A','8-K'],filingDate=['2020-03-10']*3,
               accessionNumber=['0000001750-20-000001','0000001750-20-000002','0000001750-20-000003'],
               reportDate=['2020-03-09']*3,acceptanceDateTime=['2020-03-10T21:30:00Z']*3,
               items=['2.02,9.01','2.02',''],primaryDocument=['results.htm']*3)
    rows,counts=extract(block,'0000001750')
    assert len(rows)==1 and rows[0]['verified_earnings_release_date'] is None
    assert rows[0]['reportDate']=='2020-03-09' and rows[0]['acceptance_state']=='offset_aware'
    assert counts['amended_8k_source_rows']==1 and counts['original_8k_missing_item_source_rows']==1
    block['items'].pop()
    with pytest.raises(ValueError,match='Misaligned'):extract(block,'0000001750')


def test_missing_or_naive_clocks_are_explicit():
    assert acceptance_state('2020-01-01T09:00:00')=='invalid_or_naive'
    assert acceptance_state(None)=='missing'
    assert acceptance_state('not-a-date')=='invalid_or_naive'


def test_no_path_traversal_in_document_url():
    block=dict(form=['8-K'],filingDate=['2020-03-10'],accessionNumber=['0000001750-20-000001'],items=['2.02'],primaryDocument=['../other.htm'])
    rows,_=extract(block,'0000001750');assert rows[0]['primary_document_url'] is None
