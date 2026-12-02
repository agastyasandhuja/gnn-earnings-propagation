import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from wrds_customer_endpoint_recovery import endpoint_case


class EndpointRecoveryTests(unittest.TestCase):
    def fixture(self):
        days=['2020-01-31','2020-02-03','2020-02-04'];data={}
        for day,price in zip(days,['60','','66']):
            data[7,day]={'PERMCO':'2','CUSIP':'123456789','SecurityType':'EQTY','SecuritySubType':'COM','ShareType':'NS',
              'DlyPrc':price,'DlyPrcFlg':'TR' if price else 'MP','TradingStatusFlg':'A' if price else 'H',
              'ConditionalType':'RW','DlyOrdDivAmt':'0','DlyNonOrdDivAmt':'0','DlyDistRetFlg':'NO',
              'DlyDelFlg':'N','DlyFacPrc':'1','DlyCumFacPr':'2','DlyCumFacShr':'3','DlyRetI':'0'}
        return days,data

    def test_intermediate_halt_needs_no_invented_price_when_endpoint_return_is_provable(self):
        days,data=self.fixture();value,error=endpoint_case(7,2020*12+1,data,days,60.,66.)
        self.assertIsNone(error);self.assertAlmostEqual(value['return'],.1)
        self.assertEqual(value['daily_source_observations'][1]['DlyPrc'],'')

    def test_distribution_split_identity_gap_or_missing_endpoint_rejects_price_only_formula(self):
        days,data=self.fixture()
        for field,value in [('DlyOrdDivAmt','0.01'),('DlyNonOrdDivAmt',''),('DlyCumFacShr','6'),('CUSIP','987654321')]:
            changed=copy.deepcopy(data);changed[7,days[1]][field]=value
            result,error=endpoint_case(7,2020*12+1,changed,days,60.,66.)
            self.assertIsNone(result);self.assertIsNotNone(error)
        data[7,days[-1]]['DlyPrcFlg']='BA'
        self.assertIsNone(endpoint_case(7,2020*12+1,data,days,60.,66.)[0])


if __name__=='__main__':unittest.main()
