from src.archive_eps_source_agreement import TAGS, classify


def target(form='10-Q'):
    return {'ticker':'TEST','archive_actual_eps':'0.20',
            'original_periodic':{'form':form,'accession':'0000000001-25-000001',
                                 'filing_date':'2025-04-30','report_date':'2025-03-31'}}


def fact(value, **changes):
    return {'accn':'0000000001-25-000001','filed':'2025-04-30','form':'10-Q',
            'start':'2025-01-01','end':'2025-03-31','val':value,**changes}


def sources(diluted, alternate=()):
    return {TAGS[0]:{'units':{'USD/shares':diluted}},
            TAGS[1]:{'units':{'USD/shares':list(alternate)}}}


def test_later_comparative_does_not_replace_original_eps():
    docs=sources([fact(.20),fact(.45,accn='0000000001-26-000002',filed='2026-04-30')])
    row=classify(target(),dict.fromkeys(TAGS,'acquired'),docs)
    assert row['status']=='numeric_agreement_only'
    assert row['source_quarter_eps']=='0.2'
    assert len(row['fact_evidence'])==1
    assert not row['consensus_eps_basis_approved']
    assert not row['exhaustive_first_release_approved']


def test_annual_eps_is_not_a_fourth_quarter_fact():
    t=target('10-K')
    t['original_periodic'].update(report_date='2024-12-31',filing_date='2025-02-28')
    annual=fact(4.2,form='10-K',start='2024-01-01',end='2024-12-31',filed='2025-02-28')
    row=classify(t,dict.fromkeys(TAGS,'acquired'),sources([annual]))
    assert row['status']=='annual_without_direct_quarter_eps'
    quarter=fact(.2,form='10-K',start='2024-10-01',end='2024-12-31',filed='2025-02-28')
    row=classify(t,dict.fromkeys(TAGS,'acquired'),sources([annual,quarter]))
    assert row['status']=='numeric_agreement_only'
    assert len(row['fact_evidence'])==1


def test_conflict_cannot_choose_value_that_matches_archive():
    row=classify(target(),dict.fromkeys(TAGS,'acquired'),sources([fact(.2)],[fact(.35)]))
    assert row['status']=='conflicting_quarter_context_or_value'
    assert 'source_quarter_eps' not in row


def test_unresolved_alternate_lookup_cannot_certify_positive_match():
    row=classify(target(),{TAGS[0]:'acquired'},sources([fact(.2)]))
    assert row['status']=='unresolved_concept_lookup'


def test_other_currency_is_not_silently_treated_as_usd():
    docs=sources([])
    docs[TAGS[0]]={'units':{'CAD/shares':[fact(.2)]}}
    row=classify(target(),dict.fromkeys(TAGS,'acquired'),docs)
    assert row['status']=='no_direct_current_quarter_eps'
    assert 'source_quarter_eps' not in row
