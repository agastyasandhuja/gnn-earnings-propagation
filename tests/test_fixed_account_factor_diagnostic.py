import io
import sys
import zipfile
from pathlib import Path
import numpy as np
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from fixed_account_factor_diagnostic import fit,parse_archive,analyze


def test_hac_against_explicit_bartlett_time_matrix():
    rng=np.random.default_rng(11);f=rng.normal(size=(84,6))*.03
    y=.002+f@np.arange(6)/6+rng.normal(size=84)*.01
    result=fit(y,f);x=np.column_stack((np.ones(84),f))
    beta=np.linalg.solve(x.T@x,x.T@y);scores=x*(y-x@beta)[:,None];bread=np.linalg.inv(x.T@x)
    assert np.allclose(result['coefficients'],beta,atol=1e-12,rtol=0)
    for lag in (6,12):
        distance=np.abs(np.arange(84)[:,None]-np.arange(84))
        kernel=np.maximum(1-distance/(lag+1),0)
        covariance=bread@(scores.T@kernel@scores)@bread
        assert result['hac'][str(lag)]['alpha_se']==pytest.approx(np.sqrt(covariance[0,0]),rel=1e-10)


def test_archive_units_month_keys_and_sentinel(tmp_path):
    path=tmp_path/'data.zip'
    def write(text):
        with zipfile.ZipFile(path,'w') as archive: archive.writestr('factor.csv',text)
    write('notes\n,Mom\n201901,2.50\n201902,-1.20\n\n2019,7.1\n')
    values,_=parse_archive(path,('Mom',));assert values[2019*12]['Mom']==.025
    assert values[2019*12+1]['Mom']==-.012
    write(',Mom\n201901,-99.99\n')
    with pytest.raises(ValueError,match='Missing'):parse_archive(path,('Mom',))
    write(',Mom\n201901,1\n201901,2\n')
    with pytest.raises(ValueError,match='duplicate'):parse_archive(path,('Mom',))


def test_incomplete_account_cannot_be_candidate():
    rng=np.random.default_rng(4);start=2019*12
    factors={start+i:dict(zip(('Mkt-RF','SMB','HML','RMW','CMA','RF'),list(rng.normal(0,.01,5))+[.001])) for i in range(84)}
    mom={start+i:{'Mom':float(rng.normal(0,.01))} for i in range(84)}
    book=dict(complete_account=False,monthly=[dict(period=start+i,monthly_return=.01 if i<82 else None) for i in range(84)])
    result=analyze(book,factors,mom,start,start+83)
    assert result['months']==82 and not result['candidate'] and not result['complete_fixed_period']
    book['monthly'][1]['period']+=1
    with pytest.raises(ValueError,match='contiguous'):analyze(book,factors,mom,start,start+83)
