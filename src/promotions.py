"""Conditional purchase-week comparisons. No absent sale is assigned zero."""
import numpy as np
import pandas as pd
from reporting import DATA, OUT, check, begin, finish, bars, read_json, PIN
import warnings

METHODS=['last','median','mean']
SEED=41205


def metrics(a,b):
    ok=np.isfinite(a) & np.isfinite(b)
    a,b=np.asarray(a)[ok],np.asarray(b)[ok]
    if not len(a) or not a.sum():
        return [len(a),np.nan,np.nan,np.nan]
    return [len(a),np.abs(a-b).mean(),np.abs(a-b).sum()/a.sum(),(b-a).sum()/a.sum()]


def interval(df,group):
    sums=df.groupby(group)[['excess','baseline','net']].sum().to_numpy()
    if len(sums)<10:
        return [np.nan]*4
    rng=np.random.default_rng(SEED)
    samples=sums[rng.integers(0,len(sums),size=(3000,len(sums)))].sum(axis=1)
    return [*np.quantile(samples[:,0]/samples[:,1],[.025,.975]),
            *np.quantile(samples[:,2]/(5*samples[:,1]),[.025,.975])]


def history(values,clean,i,t,span):
    lags=t[:,None]-np.arange(3,span+1)
    hist=np.where(clean[i[:,None],lags],values[i[:,None],lags],np.nan)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',RuntimeWarning)
        mean=np.nanmean(hist,axis=1)
        median=np.nanmedian(hist,axis=1)
        last=hist[np.arange(len(t)),np.argmax(np.isfinite(hist),axis=1)]
        cv=np.nanstd(hist,axis=1)/np.where(mean>0,mean,np.nan)
    return np.isfinite(hist).sum(1),last,median,mean,cv


def comparisons(g):
    # Leave the focal store out. Match on the same item, week and recent level.
    out=np.full(len(g),np.nan)
    for _,ids in g.groupby(['product_id','week']).indices.items():
        if len(ids)<4:
            continue
        ids=np.asarray(ids)
        x=g.iloc[ids]
        pre=x['median'].to_numpy()
        usable=x.placebo.to_numpy() & (pre>0)
        if usable.sum()<3:
            continue
        a=x.actual.to_numpy()
        for j in range(len(ids)):
            keep=usable & (pre>=pre[j]*.5) & (pre<=pre[j]*2)
            keep[j]=False
            if keep.sum()>=3:
                out[ids[j]]=pre[j]*a[keep].sum()/pre[keep].sum()
    return out


def assess(pool):
    scores=[]
    rules={}
    for cat,x in pool[pool.placebo].groupby('commodity'):
        for portion,mask in [('early',x.week<=65),('late',x.week>65),('matched_late',(x.week>65)&x.matched.notna()),
                             ('complete_late',(x.week>65)&x.full),('annual_late',(x.week>65)&x.annual.notna())]:
            z=x[mask]
            for method in METHODS+['matched','annual','median8','median16']:
                scores.append([cat,portion,method,*metrics(z.actual,z[method]),z.loc[z[method].notna(),'store_id'].nunique()])
    score=pd.DataFrame(scores,columns=['commodity','sample','method','n','mae','wape','bias','stores'])
    for cat,x in score.groupby('commodity'):
        early=x[(x['sample']=='early')&x.method.isin(METHODS)&(x.n>=20)]
        if early.empty:
            continue
        method=early.sort_values(['mae','method']).iloc[0].method
        v=x[(x['sample']=='late')&(x.method==method)].iloc[0]
        valid=bool(v.n>=30 and v.stores>=10 and v.wape<=.60 and abs(v.bias)<=.20)
        rules[cat]=(method,valid)
    return score,rules


def panel(sales,scope,runs):
    pairs=pd.MultiIndex.from_frame(sales[['product_id','store_id']]).unique()
    codes=pairs.get_indexer(pd.MultiIndex.from_frame(sales[['product_id','store_id']]))
    shape=(len(pairs),123)  # unused high columns serve as unavailable negative lags
    values=np.full(shape,np.nan)
    t=sales.week_no.to_numpy()
    values[codes,t]=sales.receipts
    check(np.isfinite(values).sum()==len(sales),'item week grain')
    units=np.full(shape,np.nan)
    units[codes,t]=sales.units
    adj=np.zeros(shape,bool)
    adj[codes,t]=sales.adjusted.astype(bool)
    sc=pd.crosstab(scope.store_id,scope.week_no).reindex(columns=range(shape[1]),fill_value=0)
    covered=sc.reindex(pairs.get_level_values(1),fill_value=0).to_numpy(bool)
    support=np.zeros(shape,bool)
    rkeys=pd.MultiIndex.from_frame(runs[['product_id','store_id']])
    pos=pairs.get_indexer(rkeys)
    for j in range(runs.weeks.max()):
        m=(runs.weeks.to_numpy()>j)&(pos>=0)
        support[pos[m],runs.start_week.to_numpy()[m]+j]=True
    observed=np.isfinite(values)
    clean=observed & covered & ~adj & ~support
    i,w=np.nonzero(observed & covered & (support | clean))
    pool=pd.DataFrame(dict(product_id=pairs.get_level_values(0)[i],store_id=pairs.get_level_values(1)[i],
                           week=w,actual=values[i,w],placebo=clean[i,w]))
    pool['history'],pool['last'],pool['median'],pool['mean'],pool['cv']=history(values,clean,i,w,12)
    n,_,mid,avg,_=history(units,clean & (units>0),i,w,12)
    pool['unit_mean']=np.where(n>=4,avg,np.nan)
    pool['unit_median']=np.where(n>=4,mid,np.nan)
    for span in [8,16]:
        n,_,baseline,_,_=history(values,clean,i,w,span)
        pool[f'median{span}']=np.where(n>=4,baseline,np.nan)
    pool['annual']=np.where((w>52)&clean[i,w-52],values[i,w-52],np.nan)
    island=np.ones(len(i),bool)
    for k in (-4,-3,-2,-1,1,2,3,4):
        island &= covered[i,w+k] & ~support[i,w+k]
        pool[f'w{k}']=np.where(clean[i,w+k],values[i,w+k],np.nan)
    pool['isolated']=island
    before=pool[['w-4','w-3','w-2','w-1']].count(axis=1)
    after=pool[['w1','w2','w3','w4']].count(axis=1)
    pool['full']=island&(before==4)&(after==4)&(pool.history>=4)
    pool['partial']=island&(before>=2)&(after>=2)&(pool.history>=4)
    # Control weeks must themselves be isolated from recorded placements.
    validations=pool[(pool.history>=4)&pool.isolated].copy().reset_index(drop=True)
    validations['matched']=comparisons(validations)
    pool['matched']=np.nan
    pool.loc[(pool.history>=4)&pool.isolated,'matched']=validations.matched.to_numpy()
    return pool


def diagnostic_windows(events,sales,items,runs):
    # Peer receipts are observed only when at least one other same-pack item sells.
    cat=['commodity','store_id','week_no']
    peer=cat+['subcommodity','pack_size']
    details=sales.merge(items,on='product_id',validate='many_to_one')
    details['category_total']=details.groupby(cat).receipts.transform('sum')
    details['peer_total']=details.groupby(peer).receipts.transform('sum')-details.receipts
    details.loc[(details.groupby(peer).product_id.transform('size')<2)|
                details.pack_size.eq('')|details.subcommodity.eq(''),'peer_total']=np.nan
    # Count placements including products without recorded purchases.
    r=runs.merge(items,on='product_id',validate='many_to_one')
    # Add at the start and subtract after the end, avoiding an expanded weekly panel.
    for keys,name in [(cat,'category_support'),(peer,'peer_support')]:
        dims=[key for key in keys if key!='week_no']
        unique=pd.MultiIndex.from_frame(details[dims]).unique()
        k=unique.get_indexer(pd.MultiIndex.from_frame(r[dims]))
        active=k>=0
        grid=np.zeros((len(unique),104),dtype=np.int32)
        np.add.at(grid,(k[active],r.start_week.to_numpy()[active]),1)
        np.add.at(grid,(k[active],r.end_week.to_numpy()[active]+1),-1)
        np.cumsum(grid,axis=1,out=grid)
        details[name]=grid[unique.get_indexer(pd.MultiIndex.from_frame(details[dims])),details.week_no]
    # An overlapping placement for another item makes the peer comparison ambiguous.
    details=details.set_index(['product_id','store_id','week_no'])
    out=[]
    for row in events.itertuples():
        cols=['receipts','category_total','peer_total','category_support','peer_support','adjusted','units']
        ids=[(row.product_id,row.store_id,row.start_week+d) for d in range(-12,5)]
        a=details[cols].reindex(pd.MultiIndex.from_tuples(ids))
        a.index=range(-12,5)
        pre=a.loc[-4:-1]
        peer_ok=bool(a.loc[0,'peer_support']==1 and (pre.peer_support==0).all() and
                     pre.peer_total.count()>=3 and pd.notna(a.loc[0,'peer_total']))
        out.append([row.event_id,a.loc[0,'category_total']-pre.category_total.mean(),
                    a.loc[0,'category_support']>1,peer_ok,
                    a.loc[0,'peer_total']-pre.peer_total.mean() if peer_ok else np.nan,
                    pre.units.mean(),a.loc[0,'units'],a.loc[1:4].units.mean()])
    return pd.DataFrame(out,columns=['event_id','category_change','concurrent_category','peer_eligible',
                                     'peer_change','units_pre','units_event','units_post'])

def run():
    d=begin(4)
    def get(name):
        return pd.read_csv(OUT/'phase3'/(name+'.csv'),dtype={'store_id':str,'product_id':str},keep_default_na=False)
    sales,items,runs,scope=map(get,['item_weeks','focus_products','support_runs','week_scope'])
    runs['event_id']=np.arange(1,len(runs)+1)
    runs['mechanism']=np.select([runs.displays.eq(0),runs.mailers.eq(0),runs.joint.eq(runs.weeks)],
                                ['mailer','display','both'],default='changing')
    pool=panel(sales,scope,runs).merge(items,on='product_id',validate='many_to_one')
    q=pool[(pool.history>=4)&pool.isolated]
    scores,rules=assess(q)
    # Link observed weeks to their latest event start, rejecting purchases outside that run.
    keys=['product_id','store_id']
    observed=pd.merge_asof(sales.sort_values('week_no'),runs.sort_values('start_week'),
                           left_on='week_no',right_on='start_week',by=keys)
    observed=observed[observed.week_no<=observed.end_week]
    check(len(observed)==int((~pool.placebo).sum()),'support join')
    fields=['receipts','retailer_adjustment','manufacturer_adjustment','lines','adjusted']
    sums=observed.groupby('event_id')[fields].sum()
    sums['observed_weeks']=observed.groupby('event_id').size()
    sums['retail_depth']=-sums.retailer_adjustment/(sums.receipts-sums.retailer_adjustment).replace(0,np.nan)
    catalog=runs.merge(items[['product_id','commodity']],on='product_id',validate='many_to_one')
    catalog=catalog.join(sums,on='event_id')
    catalog['observed_weeks']=catalog.observed_weeks.fillna(0).astype(int)
    catalog['eligibility']=np.select([catalog.observed_weeks.eq(0),catalog.weeks.gt(1)],
                                    ['no observed purchase','multiweek'],default='adjacent support or coverage gap')
    single=catalog[(catalog.weeks==1)&(catalog.observed_weeks==1)]
    event=single.merge(pool[~pool.placebo].drop(columns='commodity'),left_on=keys+['start_week'],
                       right_on=keys+['week'],validate='one_to_one')
    check(len(event)==len(single),'single week')
    for flag,label in [('isolated','sparse'),('partial','partial only'),('full','complete')]:
        catalog.loc[catalog.event_id.isin(event.loc[event[flag],'event_id']),'eligibility']=label
    # Compare against the independent raw-file coverage scan for the same input edition.
    scan=read_json(DATA/'interim/coverage.local.json')
    check(scan['sha256']==PIN,'coverage edition')
    departments={'FLUID MILK PRODUCTS': 'GROCERY', 'EGGS': 'GROCERY', 'SOFT DRINKS': 'GROCERY', 'TROPICAL FRUIT': 'PRODUCE'}
    expected={}
    for cat in departments:
        window,=[r for r in scan['categories'] if r['COMMODITY_DESC']==cat and r['DEPARTMENT']==departments[cat]]
        expected[cat]=(window['eligible'],window['partial'])
    for cat,pair in expected.items():
        z=event[event.commodity==cat]
        check((z.full.sum(),z.partial.sum())==pair,cat+' windows')
        check(abs(catalog.loc[catalog.commodity==cat,'receipts'].sum()-
                  get('focus_comparison').set_index('commodity').loc[cat,'supported'])<.01,'receipt match')
    trials=event[event.partial].copy()
    trials['method']=trials.commodity.map({k:v[0] for k,v in rules.items()})
    trials['validated']=trials.commodity.map({k:v[1] for k,v in rules.items()}).fillna(False)
    trials['forecast']=np.select([trials.method.eq(k) for k in METHODS],[trials[k] for k in METHODS],default=np.nan)
    trials['stable']=trials.cv.le(1)&trials.forecast.gt(0)
    sensitivity=[]
    for cat,group in trials.groupby('commodity'):
        for tag,mask in [('complete',group.full),('partial_or_better',group.partial),
                         ('low_variation',group.full&group.cv.le(.5)),('late',group.full&(group.week>65)),
                         ('early',group.full&(group.week<=65)),('drop_leading_sku',group.full&
                         (group.product_id!=group[group.full].product_id.value_counts().idxmax()))]:
            for method in METHODS+['matched','median8','median16','forecast','annual']:
                z=group[mask&group[method].gt(0)]
                sensitivity.append([cat,tag,method,len(z),z.actual.sum(),z[method].sum(),
                    z.actual.sum()/z[method].sum()-1 if len(z) else np.nan])
    sens=pd.DataFrame(sensitivity,columns=['commodity','screen','method','events','observed','counterfactual','ratio_gap'])
    a=trials[trials.full].copy()
    a=a.merge(diagnostic_windows(a,sales,items,runs),on='event_id',validate='one_to_one')
    a['baseline']=a.forecast.where(a.stable & a.validated)
    # Empirical placebo gaps are descriptive residual ranges, not effect intervals.
    for name in ['placebo_p10','placebo_p90']:
        a[name]=np.nan
    for cat,(method,valid) in rules.items():
        v=q[q.placebo & q.commodity.eq(cat)&(q.week>65)&q[method].gt(0)]
        if valid and len(v)>=30:
            errors=(v.actual-v[method])/v[method]
            a.loc[a.commodity.eq(cat),'placebo_p10']=errors.quantile(.10)
            a.loc[a.commodity.eq(cat),'placebo_p90']=errors.quantile(.90)
    a['excess']=a.actual-a.baseline
    a['uplift']=a.excess/a.baseline
    a['post']=a[['w1','w2','w3','w4']].sum(axis=1)
    a['post_gap']=a.post-4*a.baseline
    a['net']=a.excess+a.post_gap
    a['pre_mean']=a[['w-4','w-3','w-2','w-1']].mean(axis=1)
    a['pre_gap']=a.pre_mean-a.baseline
    a['status']=np.select([a.baseline.isna(),a.excess.le(0),a.net.le(0)],
        ['insufficient evidence','no positive gap','possible displacement'],default='positive descriptive gap')
    packaged=a.commodity.isin(['EGGS','FLUID MILK PRODUCTS','SOFT DRINKS']) & a.pack_size.ne('') & a.baseline.notna() & a.units_event.gt(0)
    a['unit_baseline']=a.unit_mean.where(a.method.eq('mean'),a.unit_median).where(packaged)
    a['same_sku_unit_gap']=a.units_event-a.unit_baseline
    check(np.allclose(a.actual,a.receipts) and np.allclose(a.net,a.actual+a.post-5*a.baseline,equal_nan=True),'net')
    catalog=catalog.merge(a[['event_id','baseline','excess','uplift','net','status']],on='event_id',how='left',validate='one_to_one')
    catalog['status']=catalog.status.fillna('insufficient evidence')
    summary=[]
    for key,z in a.groupby(['commodity','mechanism']):
        g=z[z.baseline.notna()]
        n=len(g)
        stores=g.store_id.nunique()
        weeks=g.week.nunique()
        ratio=g.excess.sum()/g.baseline.sum() if n else np.nan
        largest=g.product_id.value_counts().max()/n if n else np.nan
        drop=g.drop(index=g.excess.abs().idxmax()) if n else g
        ci=interval(g,'store_id')
        tw=interval(g,'week')
        decision='insufficient evidence'
        if n>=20 and min(stores,weeks)>=10 and largest<=.5:
            decision='limited incremental evidence'
            if min(ci[0],tw[0])>0:
                decision='possible displacement' if g.net.sum()<=0 else 'promising association'
        summary.append([*key,len(z),n,stores,weeks,largest,g.actual.sum() if n else np.nan,
                    g.baseline.sum() if n else np.nan,g.excess.sum() if n else np.nan,ratio,
                    g.post_gap.sum() if n else np.nan,g.net.sum() if n else np.nan,
                    g.pre_gap.mean(),drop.excess.sum()/drop.baseline.sum() if len(drop) else np.nan,
                    *ci,*tw,decision])
    groups=pd.DataFrame(summary,columns=['commodity','mechanism','complete','estimated','stores','weeks','leading_sku_share',
           'actual','baseline','excess','uplift','post_gap','net','mean_pre_gap','omit_extreme',
           'store_lo','store_hi','store_net_lo','store_net_hi','week_lo','week_hi','week_net_lo','week_net_hi','decision'])
    # Keep the descriptive sign separate from the decision. Never rank noisy events.
    evidence=groups.set_index(['commodity','mechanism']).decision
    a['decision']=evidence.reindex(pd.MultiIndex.from_frame(a[['commodity','mechanism']])).to_numpy()
    catalog['decision']=catalog.event_id.map(a.set_index('event_id').decision).fillna('insufficient evidence')
    catalog['decision_grade_increment']=catalog.excess.where(catalog.decision.ne('insufficient evidence'))
    check(np.allclose(groups.excess,groups.actual-groups.baseline,equal_nan=True),'group identity')
    for name in ['store','week']:
        check((groups[name+'_lo'].isna() | groups[name+'_lo'].le(groups[name+'_hi'])).all(),'bounds')
    check(len(a)==sum(pair[0] for pair in expected.values()) and groups.estimated.sum()==a.baseline.notna().sum(),'autopsy count')
    output={'events':catalog,'autopsy':a,'validation':scores,'sensitivity':sens,'mechanisms':groups,
            'event_flow':catalog.groupby(['commodity','eligibility']).size().rename('events').reset_index()}
    files=[]
    for name,frame in output.items():
        files.append(name+'.csv')
        frame.to_csv(d/files[-1],index=False)
    bars(d/'attrition.svg','How many windows survive the full screen?',
         'Complete histories as % of partial-or-better histories · observed purchase weeks only',
         [(k.title(),100*x/y) for k,(x,y) in expected.items()])
    files.append('attrition.svg')
    stats=dict(full=len(a),partial=len(trials),observed_runs=int((catalog.observed_weeks>0).sum()),
               total_runs=len(catalog),estimated=int(a.baseline.notna().sum()),validated=rules,
               peers=int(a.peer_eligible.sum()),concurrent=int(a.concurrent_category.sum()),
               statuses=a.status.value_counts().to_dict())
    bars(d/'gap.svg','Does the immediate gap persist?',
         'Observed minus historical receipts per event in USD · exploratory only · preceding four weeks shown as a check',
         [(cat.title()+' '+stage, val) for cat,z in a.groupby('commodity')
            for stage,val in [('pre',z.pre_gap.mean()),('event',z.excess.mean()),('post/wk',z.post_gap.mean()/4)]])
    files.append('gap.svg')
    finish(d,stats,files)
    print('Phase 4 checks passed',stats)


if __name__=='__main__':
    run()
