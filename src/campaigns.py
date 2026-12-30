"""Campaign participation, receipt changes and pre-period matched diagnostics."""
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from reporting import begin,finish,check,query,queries,connect,verify_service,bars

FEATURES=['pre_receipts','pre_trips','recency','focus_share','discount_share','pool_receipts','prior_assignments','pre_trend']
MEASURES=['receipts','trips','focus_receipts','milk','eggs','drinks','fruit']


def match(x,treat,control,stores,strict=True):
    # Nearest pre-period profile, one use per control. Process scarce options first.
    ids=np.flatnonzero(treat)
    others=np.flatnonzero(control)
    if not len(ids) or not len(others):
        return np.array([],int),np.array([],int),0
    a=x[ids]
    b=x[others]
    scale=x[treat|control].std(axis=0)
    scale[scale==0]=1
    d=cdist(a/scale,b/scale)/np.sqrt(x.shape[1])
    strata=np.digitize(x[:,1],[8,16,32])
    d[strata[ids,None]!=strata[others]]=np.inf
    if strict:
        d[stores[ids,None]!=stores[others]]=np.inf
    d[d>.75]=np.inf
    counts=np.isfinite(d).sum(axis=1)
    left,right=[],[]
    for k in np.lexsort((ids,counts)):
        j=d[k].argmin()
        if np.isfinite(d[k,j]):
            left.append(ids[k])
            right.append(others[j])
            d[:,j]=np.inf
    return np.array(left,int),np.array(right,int),int((counts>0).sum())


def balance(x,t,c,i,j):
    scale=np.sqrt((x[t].var(0)+x[c].var(0))/2)
    def gap(a,b):
        delta=x[a].mean(0)-x[b].mean(0)
        return delta/np.where(scale>0,scale,np.where(delta==0,1,np.nan))
    return gap(t,c),gap(i,j)


def trim(x,t,c,i,j):
    """Balance sensitivity only. No outcome or redemption data enter this routine."""
    if len(i)<30:
        return i,j
    scale=np.sqrt((x[t].var(0)+x[c].var(0))/2)
    diff=(x[i]-x[j])/np.where(scale>0,scale,1)
    selected=np.arange(len(i))
    floor=max(30,int(np.ceil(.8*len(i))))
    while len(selected)>floor:
        values=diff[selected]
        score=np.abs(values.mean(0)).max()
        if score<=.10:
            break
        candidates=np.abs((values.sum(0)-values)/(len(selected)-1)).max(1)
        if candidates.min()>=score:
            break
        selected=np.delete(selected,candidates.argmin())
    return i[selected],j[selected]


def bootstrap(values,seed):
    if len(values)<30:
        return np.nan,np.nan
    rng=np.random.default_rng(seed)
    draws=np.concatenate([rng.choice(values,size=(200,len(values))).mean(1) for _ in range(15)])
    return np.quantile(draws,[.025,.975])


def main():
    d=begin(5)
    with connect() as conn:
        audit=verify_service(conn)
        controls=audit["controls"]
        data={}
        for name,stmt in queries('campaigns.sql').items():
            data[name]=query(conn,stmt,dtype={'household_key':str,'coupon_upc':str,'store_id':str})
            print(name,len(data[name]))
    schedule,members,uses,offers,daily,pool,home=[data[k] for k in
        ['campaigns','members','uses','offer_detail','daily','pool','home']]
    ids=pd.Index(sorted(daily.household_key.unique()))
    check(len(ids)==2500 and len(schedule)==30 and len(members)==7208 and
          len(uses)==offers.uses.sum()==2318 and len(offers)==audit["checks"]["dimensions"][1],'input totals')
    check(not members.duplicated().any() and not daily.duplicated(['household_key','day']).any(),'input keys')
    check(abs(daily.receipts.sum()-round(float(controls["receipts"]),2))<.01 and daily.trips.sum()==int(controls["baskets"]),'daily reconciliation')
    check(len(uses.merge(members,on=['campaign','household_key'],validate='many_to_one'))==len(uses),'assignments')
    starts=schedule.start_day.to_numpy()
    ends=schedule.end_day.to_numpy()
    membership=np.zeros((len(ids),len(schedule)),bool)
    membership[ids.get_indexer(members.household_key),pd.Index(schedule.campaign).get_indexer(members.campaign)]=1
    daily['index']=ids.get_indexer(daily.household_key)
    def window(start,end):
        days=end-start+1
        a=daily[daily.day.between(start,end)]
        sums=a.groupby('index')[MEASURES+['lines','discounted_lines']].sum().reindex(range(len(ids)),fill_value=0)
        sums['last_day']=a.groupby('index').day.max()
        sums['rate']=sums.receipts*7/days
        return sums
    campaigns=[]
    comparisons=[]
    diagnostics=[]
    changes=[]
    for idx,row in enumerate(schedule.itertuples()):
        k=row.campaign
        target=membership[:,idx]
        start,end=row.start_day,row.end_day
        duration=end-start+1
        observed=min(711,end)-start+1
        days_after=max(0,min(28,711-end))
        overlaps=(starts<=end)&(ends>=start)
        overlaps[idx]=False
        concurrent=membership[:,overlaps].any(1)
        prior=membership[:,(starts<start)&(ends>=start-56)].sum(1)
        red=uses[uses.campaign==k]
        timing=red.day-start
        check(timing.between(0,duration-1).all(),'redemption timing')
        o=offers[offers.campaign==k]
        earlier=window(start-84,start-57)
        base=window(start-56,start-1)
        first=window(start-56,start-29)
        last=window(start-28,start-1)
        during=window(start,min(711,end))
        post=window(end+1,end+days_after) if days_after else None
        baskets=during.trips.to_numpy()
        active=(base.trips.ge(4)&first.trips.gt(0)&last.trips.gt(0)).to_numpy()
        catalog=pool[pool.campaign==k].set_index('household_key').reindex(ids,fill_value=0)
        check((catalog.during_pool.to_numpy()<=during.receipts.to_numpy()+.00001).all(),'pool duplication')
        t=target & active & ~concurrent
        c=~target & active & ~concurrent
        home_store=home[home.campaign==k].set_index('household_key').store_id.reindex(ids,fill_value='').to_numpy()
        check((home_store[active]!='').all(),'pre-store')
        stats=dict(campaign=k,kind=row.campaign_type,start_day=start,end_day=end,duration=duration,
            observed_days=observed,post_days=days_after,recipients=target.sum(),
            redeeming=red.household_key.nunique(),redemptions=len(red),coupon_pool=len(o),
            used_offers=o.uses.gt(0).sum(),participation=red.household_key.nunique()/target.sum(),
            median_days_to_use=timing.median(),overlap=(target&concurrent).sum(),
            active_pre=(target&active).sum(),eligible=t.sum(),available_controls=c.sum(),
            active_during=(target&(baskets>0)).sum(),pre_rate=base.rate[target].mean(),
            during_rate=during.rate[target].mean(),receipts=during.receipts[target].sum(),
            during_trips=baskets[target].sum(),pool_rate=catalog.during_pool.to_numpy()[target].mean()*7/observed,
            post_rate=post.rate[target].mean() if post is not None else np.nan,
            post_buyers=(post.trips[target]>0).sum() if post is not None else np.nan)
        campaigns.append(stats)
        for field in MEASURES:
            changes.append([k,field,base[field][target].mean()/8,
                during[field][target].mean()*7/observed,
                post[field][target].mean()*7/days_after if post is not None else np.nan])
        x=np.column_stack([base.rate,base.trips,start-base.last_day.fillna(0),
            base.focus_receipts/base.receipts.replace(0,np.nan),base.discounted_lines/base.lines.replace(0,np.nan),
            catalog.pre_pool.to_numpy()/8,prior,last.rate-first.rate])
        x=np.nan_to_num(x)
        primary=match(x,t,c,home_store,True)
        for method in ['same_store','balanced_subset','any_store']:
            strict=method!='any_store'
            i,j,support=primary if strict else match(x,t,c,home_store,False)
            if method=='balanced_subset':
                i,j=trim(x,t,c,i,j)
            n=len(i)
            check(len(np.unique(j))==n and not np.intersect1d(i,j).size and t[i].all() and c[j].all(),'pair identity')
            if strict:
                check((home_store[i]==home_store[j]).all(),'store match')
            item=dict(campaign=k,method=method,pairs=n,support=support,
                      retention=n/max(1,t.sum()),decision='insufficient evidence')
            if n:
                pre,after=balance(x,t,c,i,j)
                for field,b,a in zip(FEATURES,pre,after):
                    diagnostics.append([k,method,field,b,a])
                item.update(max_before=np.max(np.abs(pre)),max_after=np.max(np.abs(after)),
                    pretrend_gap=(x[i,-1]-x[j,-1]).mean(),same_store=(home_store[i]==home_store[j]).mean(),
                    pre_difference=(base.rate.to_numpy()[i]-base.rate.to_numpy()[j]).mean())
                # No campaign cut short by the end of the panel enters a comparison.
                if duration==observed and n>=30:
                    def did(change):
                        v=np.asarray(change)
                        return v[i]-v[j]
                    diffs=did(during.rate-base.rate)
                    lo,hi=bootstrap(diffs,51700+k)
                    pool_delta=did(catalog.during_pool*7/duration-catalog.pre_pool/8)
                    item.update(diagnostic_gap=diffs.mean(),diagnostic_low=lo,diagnostic_high=hi,
                        trip_gap=did(during.trips*7/duration-base.trips/8).mean(),
                        pool_gap=pool_delta.mean(),pretrend_low=bootstrap(did(last.rate-first.rate),k)[0],
                        pretrend_high=bootstrap(did(last.rate-first.rate),k)[1])
                    if days_after==28:
                        postclean=~membership[:,(starts<=end+28)&(ends>end)].any(axis=1)
                        keep=postclean[i]&postclean[j]
                        item['post_pairs']=keep.sum()
                        if keep.sum()>=30:
                            item['post_gap']=did(post.rate-base.rate)[keep].mean()
                    lead=did(first.rate-earlier.rate)
                    item['holdout_pre_gap']=lead.mean()
                    item['lead_low'],item['lead_high']=bootstrap(lead,301+k)
                    if method=='same_store' and item['retention']>=.5 and item['max_after']<=.10 and item['pretrend_low']<=0<=item['pretrend_high'] and item['lead_low']<=0<=item['lead_high']:
                        item.update(estimate=diffs.mean(),lower=lo,upper=hi,
                            decision='promising association' if lo>0 else 'negative association' if hi<0 else 'inconclusive')
            comparisons.append(item)
    results=pd.DataFrame(campaigns)
    matched=pd.DataFrame(comparisons)
    for col in ['estimate','lower','upper']:
        if col not in matched:
            matched[col]=np.nan
    types=results.groupby('kind').agg(campaigns=('campaign','size'),assignments=('recipients','sum'),
        redeemer_pairs=('redeeming','sum'),redemptions=('redemptions','sum'),overlap=('overlap','sum')).reset_index()
    types['participation']=types.redeemer_pairs/types.assignments
    check(results.recipients.sum()==7208 and results.redemptions.sum()==2318 and len(matched)==90,'campaign reconciliation')
    check(matched.loc[matched.estimate.notna(),'max_after'].le(.10).all(),'valid estimates')
    exports={'campaigns':results,'types':types,'comparisons':matched,'balance':pd.DataFrame(diagnostics,
             columns=['campaign','method','feature','smd_before','smd_after']),'offers':offers,
             'purchasing':pd.DataFrame(changes,columns=['campaign','metric','pre_weekly','during_weekly','post_weekly'])}
    for name,df in exports.items():
        df.to_csv(d/(name+'.csv'),index=False)
    bars(d/'participation.svg','Who used at least one coupon?',
         'Redeeming household–campaign pairs per 100 assignments · includes partial observation',
         [(row.kind,100*row.participation) for row in types.itertuples()])
    from balance_plot import draw
    draw(d)
    finish(d,dict(campaigns=len(results),passed=matched.estimate.notna().sum(),
        observed_redeemers=uses.household_key.nunique(),assignments=results.recipients.sum()),
        [k+'.csv' for k in exports]+['participation.svg','balance.svg'])
    print('Phase 5 checks passed',len(results))


if __name__=='__main__':
    main()
