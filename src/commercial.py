"""Commercial qualification. Keep household keys in memory only."""
from reporting import (OUT, begin, finish, bars, connect, query, queries, verify_service, check)
import numpy as np
import pandas as pd
import time


def main():
    d=begin(3)
    files=[]
    def write(name,df):
        files.append(name+'.csv')
        df.to_csv(d/files[-1],index=False)
    frames={}
    with connect() as c:
        audit=verify_service(c)
        controls=audit["controls"]
        for name,stmt in queries('commercial.sql').items():
            start=time.monotonic()
            frame=query(c,stmt,dtype={'product_id':str,'store_id':str,'household_key':str})
            # A filtered SUM can be null even when other purchases exist in the group.
            for col in ['covered_receipts','discount_receipts','discounted_receipts']:
                if col in frame:
                    frame[col]=pd.to_numeric(frame[col].replace('',np.nan))
            print(name,len(frame),round(time.monotonic()-start,2))
            if name!='households':
                write(name,frame)
            frames[name]=frame

    w,cat,h,prod,signals,stores,basket,focus,runs = [frames[k] for k in
        ('weeks','categories','households','products','signals','stores','basket_mix','focus_buyers','support_runs')]
    total=w.receipts.sum()
    for name in ('weeks','periods','categories','households','products','signals','stores','basket_mix','departments'):
        check(abs(frames[name].receipts.sum()-round(float(controls["receipts"]),2))<.00001,name)
    check(len(h)==2500 and len(stores)==audit["checks"]["dimensions"][0] and len(w)==102 and len(cat)==360 and
          len(prod)==92339 and h.demo.sum()==801 and h.redemptions.sum()==2318 and
          h.memberships.sum()==7208,'coverage')
    check(w.baskets.sum()==h.trips.sum()==basket.baskets.sum()==int(controls["baskets"]),'basket scope')
    check(w.lines.sum()==signals.lines.sum()==h.lines.sum()==prod.lines.sum()==2595732,'line scope')
    check((runs.end_week-runs.start_week+1==runs.weeks).all() and
          (runs.displays+runs.mailers-runs.joint==runs.weeks).all(),'run integrity')
    check(not runs.duplicated(['store_id','product_id','start_week']).any(),'unique episodes')
    h['support_rate']=h.support_lines/h.covered_lines.replace(0,np.nan)
    h['discount_rate']=h.discount_lines/h.lines
    h['per_trip']=h.receipts/h.trips
    cols=['trips','receipts','recency','breadth','per_trip','support_rate','discount_rate']
    summary=h[cols].describe(percentiles=[.1,.25,.5,.75,.9]).T
    write('buyer_distribution',summary.reset_index())
    demo=h.groupby('demo').agg(buyers=('trips','size'),avg_trips=('trips','mean'),
        mean_receipts=('receipts','mean'),median_receipts=('receipts','median'),
        mean_recency=('recency','mean'),redeemers=('redemptions',lambda x:(x>0).sum())).reset_index()
    write('demographic_selection',demo)
    brand=prod.groupby('brand').agg(receipts=('receipts','sum'),skus=('product_id','size')).reset_index()
    write('brand_class',brand)
    sg=signals.groupby('signal')[['lines','receipts']].sum()
    check(abs(sg.loc[['display','mailer','both'],'receipts'].sum()-w.supported.sum())<.01,'support')
    selected=cat.merge(focus,on=['commodity','buyers'],validate='many_to_one')
    check(len(selected)==4 and selected.lines.sum()==audit["checks"]["joined grain"][2],'focus grain')
    check(frames['item_weeks'].lines.sum()==audit["checks"]["joined grain"][2] and
          abs(selected.receipts.sum()-frames['focus_weeks'].receipts.sum())<.01,'weekly aggregation')
    seasonal=[]
    fw=frames['focus_weeks']
    for i,row in selected.iterrows():
        key=row.commodity
        items=prod[(prod.department==row.department)&(prod.commodity==key)]
        packs=items[items.pack_size.ne('')].groupby(['subcommodity','pack_size']).size()
        selected.loc[i,'peer_groups']=int((packs>1).sum())
        selected.loc[i,'top5_share']=items.receipts.nlargest(5).sum()/row.receipts
        selected.loc[i,'penetration']=row.buyers/len(h)
        selected.loc[i,'support_share']=row.supported/row.covered_receipts
        selected.loc[i,'discount_share']=row.discounted_receipts/row.receipts
        a=fw[fw.commodity==key].merge(w[['week_no','buyers']],on='week_no',suffixes=('','_panel'))
        s=a.set_index('week_no').eval('receipts / buyers_panel').reindex(range(2,102))
        seasonal.append([key,s.mean(),s.std()/s.mean(),s.autocorr(lag=52),s.idxmax(),s.max()])
    write('season_check',pd.DataFrame(seasonal,columns=['commodity','mean_per_panel_buyer','cv','lag52','peak_week','peak']))
    write('focus_comparison',selected)
    durations=runs.merge(frames['focus_products'][['product_id','commodity']],on='product_id',validate='many_to_one')
    check(len(durations)==len(runs),'run mapping')
    duration=durations.groupby('commodity').agg(events=('weeks','size'),support_weeks=('weeks','sum'),
        single=('weeks',lambda v:(v==1).sum()),max_weeks=('weeks','max'),mean_weeks=('weeks','mean')).reset_index()
    write('run_lengths',duration)
    stats=dict(receipts=round(total,2),per_basket=total/w.baskets.sum(),avg_trips=h.trips.mean(),
        households_without_coverage=int(h.support_rate.isna().sum()),top10_store_share=stores.head(10).receipts.sum()/total,
        top100_sku_share=prod.head(100).receipts.sum()/total,avg_lines=h.lines.sum()/w.baskets.sum(),
        avg_categories=(basket.categories*basket.baskets).sum()/basket.baskets.sum(),one_item_share=basket.loc[basket['items']==1,'baskets'].sum()/w.baskets.sum(),
        supported_share=w.supported.sum()/w.covered_receipts.sum(),covered_share=w.covered_receipts.sum()/total,
        discount_share=w.discount_receipts.sum()/total,redeemers=int((h.redemptions>0).sum()),
        recipient_count=int((h.memberships>0).sum()),signals=sg.round(2).to_dict('index'),
        episodes=len(runs),single=int((runs.weeks==1).sum()),covered_stores=int((stores.covered_weeks>0).sum()),
        overlap_discount=signals.loc[signals.signal.isin(['both','display','mailer']) & signals.loyalty.eq(1),'receipts'].sum(),
        coupon_receipts=signals.loc[signals.coupon.eq(1),'receipts'].sum())
    def chart(name,title,note,rows):
        files.append(name+'.svg')
        bars(d/files[-1],title,note,rows)
    chart('coverage','Where is promotion support recorded?',
        'Share of covered category receipts with a display or mailer (%)',
        [(r.commodity.title(),100*r.support_share) for r in selected.itertuples()])
    periods=frames['periods']
    chart('trend','Do receipts per active household change?',
          'Consecutive complete 28-day blocks from day 1 · USD per active buyer · relative time',
          [(f'Days {r.first_day}–{r.last_day}',r.receipts/r.buyers) for r in periods.itertuples() if r.last_day-r.first_day==27])
    finish(d,stats,files)
    print('Phase 3 reconciled',len(files))


if __name__=='__main__':
    main()
