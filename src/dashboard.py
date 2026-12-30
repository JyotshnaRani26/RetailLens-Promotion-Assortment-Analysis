from reporting import begin, finish, check, connect, query, queries, verify_service, OUT, read_json, digest, PIN
import pandas as pd
import numpy as np
import itertools
from assortment import decide, GRID, LABELS
from bi_contract import FIELDS, EDGES


def panel(d):
    with connect() as conn:
        controls=verify_service(conn)["controls"]
        a = query(conn,queries('dashboard.sql')['panel'])
    a['week_no'] = pd.to_numeric(a.week_no).fillna(0).astype(int)
    a['segment'] = a.segment.replace('', 'Entire panel')
    check(not a.duplicated(['segment','week_no']).any(),'segment grain')
    a.to_csv(d/'Panel.csv',index=False)
    print(len(a),a.loc[a.segment=='Entire panel',['buyers','baskets','receipts']].to_dict('records'))
    return controls


def build(d):
    def read(phase,name,**kw):
        return pd.read_csv(OUT/f'phase{phase}/{name}.csv',**kw)

    for phase in range(3,7):
        folder=OUT/f'phase{phase}'
        v=read_json(folder/'verified.json')
        check(v['source']==PIN and all(digest(folder/k)==h for k,h in v['files'].items()),'phase integrity')

    controls=panel(d)
    a=pd.read_csv(d/'Panel.csv')
    w=read(3,'weeks')
    # No covered receipts in weeks 1–8 and 102. Zero denominator keeps ratios blank.
    check(w.covered_receipts.isna().equals(w.week_no.le(8) | w.week_no.eq(102)),'coverage boundary')
    w['covered_receipts']=w.covered_receipts.fillna(0)
    by_week=a.query('week_no>0').groupby('week_no')
    cols=['receipts','supported','covered_receipts','discount_receipts']
    check(np.allclose(by_week[cols].sum(),w.set_index('week_no')[cols],atol=.001,rtol=0),'weekly reconciliation')
    overall=a.query("segment=='Entire panel'").iloc[0]
    check(overall.buyers==2500 and overall.baskets==w.baskets.sum()==int(controls["baskets"]),'unique counts')
    check(abs(overall.receipts-round(float(controls["receipts"]),2))<.001,'receipts')
    a=a.rename(columns={'week_no':'Week','segment':'Segment'})
    w['Segment']='Entire panel'
    facts={'Trade':a[a.Week>0],'Totals':pd.concat([a,w.rename(columns={'week_no':'Week'})])}
    check(not facts['Totals'].duplicated(['Week','Segment']).any(),'lookup keys')
    def promo(k):
        return read(4,k).rename(columns={'commodity':'Category','mechanism':'Mechanism','event_id':'Event',
                 'start_week':'Week','eligibility':'Eligibility','status':'Signal','screen':'Screen','method':'Method'})
    episodes=promo('autopsy')
    flow=promo('event_flow')
    check(len(episodes)==flow.loc[flow.Eligibility.eq('complete'),'events'].sum() and episodes.Event.is_unique and
          np.allclose(episodes.actual,episodes.receipts,atol=.001,rtol=0),'complete episodes')
    facts['Episodes']=episodes
    facts['Profile']=pd.concat([episodes[['Event']].assign(Offset=i,observed=episodes[f'w{i}' if i else 'actual'])
                                for i in range(-4,5)])
    check(facts['Profile'].observed.notna().all(),'offset coverage')
    facts['Flow']=flow
    me=promo('mechanisms')
    me['Channel']=me.Category+' / '+me.Mechanism
    facts['Mechanisms']=me
    facts['Robustness']=promo('sensitivity')
    comp=read(5,'comparisons').query("method=='same_store'")
    check(comp.estimate.isna().all(),'reassess evidence')
    facts['Offers']=read(5,'campaigns').merge(comp,on='campaign',validate='1:1').rename(
        columns={'campaign':'Campaign','kind':'Type'})
    t=read(6,'scanner',dtype={'pack_size':'string'})
    t['pack_size']=t.pack_size.fillna('')
    t['SKU']=t.commodity+' #'+t['rank'].astype(str).str.zfill(4)
    t['Peer']=t.peer.map(t.set_index('product_id').SKU)
    facts['Products']=t.rename(columns={'commodity':'Category','rank':'Rank','status':'DefaultState','pack_size':'Pack'})
    facts['Focus']=t[['commodity','category_bit']].drop_duplicates().rename(columns={'commodity':'Category','category_bit':'bit'})
    settings=read(6,'scenarios')
    checks=[]
    for n,params in enumerate(itertools.product(*GRID),1):
        code,reason=decide(t,*params)
        flag=np.isin(code,[2,3])
        row=settings.iloc[n-1]
        check(tuple(row['cut minimum weak peers loyal'.split()])==params and row.scenario==n,'setting order')
        check((np.bincount(code,minlength=5)==row[list(LABELS)].values).all() and
              abs(t.receipts[flag].sum()-row.exposure)<.001,'scenario parity')
        if n==122:
            check((reason==t.reason).all(),'default reason parity')
        checks.append(pd.DataFrame(dict(scenario=n,SKU=t.SKU,Result=np.array(LABELS)[code],
                        Reason=reason,exposure=np.where(flag,t.receipts,0))))
    facts['Cases']=pd.concat(checks)
    facts['Reach']=read(6,'reach')
    facts['Settings']=settings.rename(columns={k:k.title() for k in 'cut minimum weak peers loyal'.split()})
    for f,x,g,y in EDGES:
        check(facts[g][y].is_unique and facts[f][x].isin(facts[g][y]).all(),f+' relationship')
    for name,groups in FIELDS.items():
        fields=' '.join(groups).split()
        facts[name][fields].to_csv(d/(name+'.csv'),index=False)
    stats={k:len(v) for k,v in facts.items()}
    finish(d,stats,[k+'.csv' for k in [*facts,'Panel']])
    print(stats)


if __name__=='__main__':
    build(begin(7))
