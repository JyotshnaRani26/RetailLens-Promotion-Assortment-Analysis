"""Observed panel productivity and switch evidence. No sales-transfer assumption."""
import itertools
import numpy as np
import pandas as pd
from reporting import begin,finish,check,connect,query,queries,verify_service,OUT,bars

H='household_key'
P='product_id'
C='commodity'
LABELS=['Protect','Retain','Review','Rationalisation candidate','Insufficient evidence']
DEFAULT=(50,10,20,3,40)
# Percentile of receipt contribution, minimum buyers, weak repeat %, switchers, loyalty %.
GRID=([35,50,65],[8,10,15],[15,20,25],[2,3,5],[35,40,50])


def profile(x,end=711):
    last_week=1+(end+1)//7
    g=x.groupby(P)
    t=g.agg(commodity=(C,'first'),subcommodity=('subcommodity','first'),pack_size=('pack_size','first'),
            brand=('brand','first'),manufacturer=('manufacturer','first'),receipts=('receipts','sum'),
            lines=('basket_id','size'),buyers=(H,'nunique'),stores=('store_id','nunique'),
            observed_weeks=('week_no','nunique'),first_week=('week_no','min'),last_week=('week_no','max'),
            discounted_share=('deal','mean'),covered_lines=('covered','sum'),supported_lines=('supported','sum'))
    t['support_rate']=t.supported_lines/t.covered_lines.replace(0,np.nan)
    t['coverage']=t.covered_lines/t.lines
    t['recent_trips']=x[x.week_no>last_week-13].groupby(P).size().reindex(t.index,fill_value=0)
    t['weeks_since']=last_week-t.last_week
    t['span']=1+t.last_week-t.first_week
    t['observed_fraction']=t.observed_weeks/t.span
    a=x.groupby([P,H]).agg(amount=('receipts','sum'),n=('day','size'),first=('day','min'),days=('day','nunique'))
    # Only first purchases with at least 56 days of panel follow-up enter the repeat rate.
    cohort=a[a['first']<=end-56]
    again=x.join(cohort['first'],on=[P,H])
    again=again[(again.day>again['first']) & (again.day<=again['first']+56)]
    t['eligible_buyers']=cohort.groupby(level=0).size().reindex(t.index,fill_value=0)
    t['repeaters']=again.groupby(P)[H].nunique().reindex(t.index,fill_value=0)
    t['repeat_rate']=t.repeaters/t.eligible_buyers.replace(0,np.nan)
    t['frequent']=a.days.ge(3).groupby(level=0).sum()
    t['top_buyer_share']=a.amount.groupby(level=0).max()/t.receipts.replace(0,np.nan)
    weekly=x.groupby([P,'week_no']).receipts.sum().groupby(level=0)
    t['week_cv']=weekly.std()/weekly.mean().replace(0,np.nan)
    t['trips_per_buyer']=t.lines/t.buyers
    t['basket_penetration']=t.lines/t.commodity.map(x.groupby(C).basket_id.nunique())
    t['penetration']=t.buyers/t.commodity.map(x.groupby(C)[H].nunique())
    t['unit_median']=x[(x.units>0)&(x.receipts>0)].assign(unit=lambda z:z.receipts/z.units).groupby(P).unit.median()
    t=t.sort_values('receipts',ascending=False,kind='stable')
    cat=t.groupby(C)
    t['share']=t.receipts/cat.receipts.transform('sum')
    t['rank']=cat.cumcount()+1
    t['cumulative']=cat.share.cumsum()
    t['core']=((t.cumulative-t.share)<.8-1e-10)
    # Freeze the reference population so moving evidence floors does not move the ranks.
    reference=(t.eligible_buyers>=10)&(t.observed_weeks>=6)&(t.span>=13)
    for col,rank in [('receipts','receipt_pct'),('buyers','buyer_pct')]:
        for category,part in t.groupby(C):
            ref=np.sort(part.loc[reference.loc[part.index],col])
            check(len(ref)>0,'reference cohort')
            t.loc[part.index,rank]=np.searchsorted(ref,part[col],side='right')/len(ref)
    return t


def alternatives(x,t):
    keys=[C,'subcommodity','pack_size']
    # Only adjacent category baskets containing one SKU each, on distinct days.
    y=x.copy()
    y['single']=y.groupby([H,C,'basket_id'])[P].transform('size').eq(1)
    prev=y.groupby([H,C])[[P,'day','single','store_id']+keys[1:]].shift()
    valid=(y.single & prev.single.eq(True) & (prev[P]!=y[P]) &
           (y.day-prev.day).between(1,56) & y.store_id.eq(prev.store_id) &
           y.pack_size.ne('') & y.subcommodity.ne('') & y.pack_size.eq(prev.pack_size) &
           y.subcommodity.eq(prev.subcommodity))
    z=pd.DataFrame({'origin':prev.loc[valid,P],'peer':y.loc[valid,P],'buyer':y.loc[valid,H]})
    edges=z.groupby(['origin','peer']).buyer.nunique().rename('switchers').reset_index()
    buyers=x.groupby(P)[H].agg(set).to_dict()
    occasions=x.groupby(P).basket_id.agg(set).to_dict()
    def describe(a,b):
        both=len(buyers[a]&buyers[b])
        common=len(occasions[a]&occasions[b])
        return both,common,both/len(buyers[a]|buyers[b])
    edges[['shared_buyers','joint_trips','jaccard']]=[describe(a,b) for a,b in zip(edges.origin,edges.peer)]
    for col in ['brand','manufacturer']:
        edges['same_'+col]=edges.origin.map(t[col])==edges.peer.map(t[col])
    edges['relative_price']=edges.peer.map(t.unit_median)/edges.origin.map(t.unit_median)
    edges['peer_buyers']=edges.peer.map(t.buyers)
    edges['peer_recent']=edges.peer.map(t.recent_trips)
    edges['credible']=(edges.relative_price.between(.67,1.5)&(edges.peer_buyers>=10)&
                       (edges.peer_recent>0)&(edges.joint_trips<edges.switchers))
    top=edges[edges.credible].sort_values(['switchers','jaccard','peer'],ascending=[False,False,True])
    top=top.drop_duplicates('origin').set_index('origin')
    t=t.join(top[['peer','switchers','shared_buyers','joint_trips','relative_price']])
    t['switchers']=t.switchers.fillna(0).astype(int)
    return t,edges,buyers


def decide(t,cut=50,minimum=10,weak=20,peers=3,loyal=40):
    sparse=(t.buyers<minimum)|(t.eligible_buyers<minimum)|(t.observed_weeks<6)|(t.span<13)
    niche=(t.repeat_rate>=loyal/100)&(t.repeaters>=4)
    thin=(t.receipt_pct<=cut/100)&(t.buyer_pct<=.65)
    conditions=[sparse,niche,t.core,(t.weeks_since>12),t.top_buyer_share.gt(.35),t.frequent.ge(3),
                ~thin & (t.buyer_pct>.5),~thin,t.repeat_rate.ge(weak/100),t.pack_size.eq(''),
                t.switchers.lt(peers),~t.stable_tail]
    reasons=['SPARSE','LOYAL_REPEAT','CORE_80','STALE','CONCENTRATED','LOYAL_GROUP',
             'ESTABLISHED','MIXED','REPEAT_RISK','SIZE_UNKNOWN','WEAK_ALTERNATIVE','UNSTABLE_TAIL']
    reason=np.select(conditions,reasons,default='LOW_REACH_SWITCHING')
    label=np.select(conditions,[4,0,0,2,2,1,1,2,2,2,2,2],default=3)
    return label,reason

def extract():
    with connect() as conn:
        audit=verify_service(conn)
        x=query(conn,queries('assortment.sql')['focus'],dtype={P:str,H:str,'basket_id':str,'store_id':str,'manufacturer':str})
    check(len(x)==audit["checks"]["joined grain"][2] and not x.duplicated([P,'basket_id']).any(),'focus grain')
    return x


def main():
    d=begin(6)
    x=extract()
    t,e,buyers=alternatives(x,profile(x))
    old=x[x.day<=620]
    prior=alternatives(old,profile(old,620))[0]
    prior['stable_tail']=True
    prior_labels,_=decide(prior)
    t['prior_status']=pd.Series(np.array(LABELS)[prior_labels],index=prior.index).reindex(t.index,fill_value='Not observed')
    t['stable_tail']=t.prior_status.isin(['Review','Rationalisation candidate'])
    label,reason=decide(t)
    t['reason']=reason
    t['status']=np.array(LABELS)[label]
    t['stable']=t.status==t.prior_status
    check(len(t)==x[P].nunique() and t.index.is_unique and t.lines.sum()==len(x),'sku grain')
    base=pd.read_csv(OUT/'phase3/focus_comparison.csv').set_index(C)
    counts=t.groupby(C).agg(receipts=('receipts','sum'),skus=('lines','size'),core_skus=('core','sum'),
              top5=('share',lambda v:v.nlargest(5).sum()),median_receipts=('receipts','median'),
              median_buyers=('buyers','median'),tail_buyers=('buyers','sum'))
    counts=counts.drop(columns='tail_buyers')
    for col in ['receipts','skus']:
        check(np.allclose(counts[col],base.loc[counts.index,col],rtol=0,atol=.0001),col)
    check(t.buyers.sum()==len(x[[P,H]].drop_duplicates()),'unique buyers per SKU')
    check(t.repeat_rate.dropna().between(0,1).all() and t.repeaters.le(t.eligible_buyers).all(),'repeat denominator')
    check(t[t.reason=='SPARSE'].status.eq(LABELS[4]).all(),'sparse')
    check(t.groupby(C).share.sum().sub(1).abs().max()<1e-10,'category shares')
    for key in [C,'subcommodity','pack_size']:
        check((e.origin.map(t[key])==e.peer.map(t[key])).all() and e.origin.map(t[key]).ne('').all(),'alternative metadata')
    check((e.origin!=e.peer).all() and (e.shared_buyers>=e.switchers).all(),'switching scope')
    check(e[e.credible].relative_price.between(.67,1.5).all(),'price scope')
    check(set(t.loc[t.reason=='LOYAL_REPEAT','status'])=={'Protect'},'loyalty')
    # Record only affected-set sizes. Names and buyer membership never leave memory.
    runs=[]
    portfolios=[]
    category_names=sorted(counts.index)
    t['category_bit']=t.commodity.map({k:2**j for j,k in enumerate(category_names)})
    states=[]
    for run,params in enumerate(itertools.product(*GRID),1):
        code,why=decide(t,*params)
        mask=(code==2)|(code==3)
        check((t.switchers[code==3]>=params[3]).all() and t.stable_tail[code==3].all() and
              (t.repeat_rate[code==3]<params[2]/100).all(),'candidate guard')
        check(not ((code==3)&(t.core|t.pack_size.eq('')|t.frequent.ge(3))).any(),'protection')
        states.append(code)
        runs.append([run,*params,*np.bincount(code,minlength=5),int(mask.sum()),round(t.receipts[mask].sum(),2)])
        groups={}
        for bit in [1,2,4,8]:
            for flag,which in [('review',mask),('candidate',code==3)]:
                part=t[(t.category_bit==bit)&which]
                groups[bit,flag]=set().union(*(buyers[k] for k in part.index))
        for bits in range(1,16):
            union=lambda flag:set().union(*(groups[b,flag] for b in [1,2,4,8] if bits&b))
            portfolios.append([run,bits,len(union('review')),len(union('candidate'))])
        if params==DEFAULT:
            check(np.array_equal(code,label),'default')
            check(len(union('review'))==x[x[P].isin(t.index[mask])][H].nunique(),'portfolio buyers')
            default_run=run
    codes=np.array(states)
    t['scenario_agreement']=(codes==label).mean(axis=0)
    t['candidate_runs']=(codes==3).sum(axis=0)
    grid=pd.DataFrame(runs,columns=['scenario','cut','minimum','weak','peers','loyal',*LABELS,'flagged','exposure'])
    reach=pd.DataFrame(portfolios,columns=['scenario','bits','affected','candidate_buyers'])
    check(len(grid)==243 and (grid[LABELS].sum(axis=1)==len(t)).all(),'grid')
    check((reach.affected>=reach.candidate_buyers).all() and reach.affected.max()<=2500,'reach')
    check(np.array_equal(codes[default_run-1],label),'default stability')
    by=t.groupby([C,'status']).agg(skus=('receipts','size'),receipts=('receipts','sum')).reset_index()
    concentration=t.groupby([C,'brand']).agg(skus=('receipts','size'),receipts=('receipts','sum')).reset_index()
    transitions=t.groupby(['prior_status','status']).size().rename('skus').reset_index()
    default=grid[grid.scenario==default_run].merge(reach[reach.bits==15],on='scenario')
    stats=dict(default=default.to_dict('records')[0],niche=int((~t.core&t.reason.eq('LOYAL_REPEAT')).sum()),
        stable=int(t.stable.sum()),observed_prior=int(t.prior_status.ne('Not observed').sum()),
        unanimous=int(t.scenario_agreement.eq(1).sum()),switch_pairs=len(e),eligible_pairs=int(e.credible.sum()),
        reach_min=reach[reach.bits==15].affected.min(),reach_max=reach[reach.bits==15].affected.max())
    exports={'scanner':t.reset_index(),'switches':e,'categories':counts.reset_index(),'brand_mix':concentration,
             'classifications':by,'scenarios':grid,'reach':reach,'transitions':transitions}
    for name,frame in exports.items():
        frame.to_csv(d/(name+'.csv'),index=False)
    bars(d/'concentration.svg','How much of the range generates 80% of receipts?',
        'Minimum share of observed products by category (%) · highest receipts first',
        [(name.title(),100*r.core_skus/r.skus) for name,r in counts.iterrows()])
    finish(d,stats,[k+'.csv' for k in exports]+['concentration.svg'])
    print(stats)
    print(counts.round(3).to_string())
    print(pd.crosstab(t.commodity,t.status).to_string())
    print(grid[['flagged','exposure','Rationalisation candidate']].agg(['min','max']))
    print(t.reason.value_counts())


if __name__=='__main__':
    main()
