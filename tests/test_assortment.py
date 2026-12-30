from pathlib import Path
import sys
import pandas as pd
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from assortment import decide, LABELS, profile, alternatives


def test_cutoffs_and_overrides():
    record=dict(buyers=10,eligible_buyers=10,observed_weeks=6,span=13,repeat_rate=.1,repeaters=1,
                receipt_pct=.50,buyer_pct=.65,core=False,weeks_since=12,top_buyer_share=.35,
                frequent=2,pack_size='12 OZ',switchers=3,stable_tail=True)
    changes=[{},dict(buyers=9),dict(repeat_rate=.4,repeaters=4),dict(repeat_rate=.2),
             dict(weeks_since=13),dict(switchers=2),dict(stable_tail=False),dict(pack_size=''),
             dict(core=True),dict(frequent=3),dict(eligible_buyers=9,core=True)]
    code,reason=decide(pd.DataFrame([{**record,**delta} for delta in changes]))
    assert code.tolist()==[3,4,0,2,2,2,2,2,0,1,4]
    assert len(set(reason))==10
    assert len(LABELS)==5


def test_switch_excludes_joint_trips():
    x=pd.DataFrame(dict(commodity='c',store_id='s',pack_size='1 L',subcommodity='u',
        household_key=['a','a','b','b','b','c','c','d','d'],day=[1,10,1,1,10,1,90,4,5],
        product_id=['p','q','p','q','q','p','q','p','q'],
        basket_id=['1','2','3','3','4','5','6','7','8']))
    x.loc[8,'store_id']='z'
    t=pd.DataFrame(dict(brand='b',manufacturer='m',unit_median=1,buyers=12,recent_trips=4),index=['p','q'])
    _,edges,_=alternatives(x,t)
    assert edges.switchers.tolist()==[1]
    assert not edges.credible.any()
