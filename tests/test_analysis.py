"""Synthetic checks only. No project records are embedded."""
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from campaigns import match,bootstrap
from promotions import history,metrics,panel,comparisons,interval
from reporting import bars,check


def test_baseline_washout_and_no_zero_fill():
    values=np.full((1,123),np.nan)
    values[0,10:14]=[2,4,6,8]
    values[0,14:17]=99
    n,last,mid,avg,_=history(values,np.isfinite(values),np.array([0]),np.array([16]),12)
    assert (n[0],last[0],mid[0],avg[0])==(4,8,5,5)
    np.testing.assert_allclose(metrics([2,4],[3,3]),[2,1,1/3,0])


def test_partial_and_complete():
    weeks=np.arange(10,27)
    df=pd.DataFrame(dict(week_no=weeks,product_id='sku',store_id='shop',receipts=2.,units=1,adjusted=0))
    scope=df[['week_no','store_id']]
    runs=pd.DataFrame([dict(product_id='sku',store_id='shop',start_week=22,weeks=1)])
    x=panel(df,scope,runs)
    assert x.loc[x.week==22,'full'].item()
    x=panel(df[df.week_no!=24],scope,runs)
    assert x.loc[x.week==22,'partial'].item() and not x.loc[x.week==22,'full'].item()
    x=panel(df,scope[scope.week_no!=24],runs)
    assert not x.loc[x.week==22,'isolated'].item()


def test_no_self_control():
    df=pd.DataFrame(dict(product_id='x',week=8,median=10.,actual=[1.,2.,3.,200.],
                         placebo=[True,True,True,False]))
    result=comparisons(df)
    assert np.isnan(result[:3]).all() and result[3]==2


def test_cluster_suppression_and_reproducibility():
    x=pd.DataFrame(dict(store_id=np.arange(10),baseline=10.,excess=1.,net=-2.))
    assert np.isnan(interval(x.iloc[:9],'store_id')).all()
    assert interval(x,'store_id')==[.1,.1,-.04,-.04]
    assert np.array_equal(bootstrap(np.arange(100),4),bootstrap(np.arange(100),4))


def test_matching_distinct_controls_and_caliper():
    x=np.zeros((5,8))
    x[:,1]=[6,7,6,7,30]
    t=np.array([True,True,False,False,False])
    stores=np.array(['a','b','a','c','a'])
    a,b,_=match(x,t,~t,stores)
    assert a.tolist()==[0] and b.tolist()==[2]
    a,b,_=match(x,t,~t,stores,False)
    assert len(set(b))==2 and 4 not in b


def test_chart_and_guard(tmp_path):
    from xml.etree import ElementTree
    dest=tmp_path/'test.svg'
    bars(dest,'A & B','test',[('A',-1),('B',3)])
    assert len(ElementTree.parse(dest).findall('.//{*}rect'))==3
    with pytest.raises(ValueError):
        check(False,'closed')
