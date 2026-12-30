"""Independent, in-memory buyer union check. No row-level exports."""
import pandas as pd
from assortment import extract, P, H
from reporting import OUT, check


def main():
    purchases=extract()
    x=purchases[[P,H]].drop_duplicates().copy()
    src=pd.read_csv(OUT/'phase6/scanner.csv', dtype={P:str})
    labels=src.commodity+' #'+src['rank'].astype(str).str.zfill(4)
    member=dict(zip(src[P],labels))
    x['sku']=x[P].map(member)
    check(x.sku.notna().all(),'mapping')
    # Work from distinct purchase dates so same-day baskets cannot count as repeat visits.
    days=purchases[[P,H,'day']].drop_duplicates().sort_values([P,H,'day'])
    first=days.groupby([P,H]).day.transform('min')
    eligible=days.loc[first<=655,[P,H]].drop_duplicates().groupby(P).size()
    repeat=days.loc[(first<=655)&(days.day-first).between(1,56),[P,H]].drop_duplicates().groupby(P).size()
    for key,expected in [('eligible_buyers',eligible),('repeaters',repeat)]:
        check((src[key].to_numpy()==expected.reindex(src[P],fill_value=0).to_numpy()).all(),key)
    print('First purchase and 56-day repeat counts matched for all products')
    owner=pd.factorize(x[H])[0]
    # A bit represents one panel household. Bitwise union counts a buyer once across all products.
    masks={key:0 for key in labels}
    for sku,i in zip(x.sku,owner):
        masks[sku]|=1<<int(i)
    check(all(masks[k].bit_count()==n for k,n in zip(labels,src.buyers)), 'buyer grain')
    groups=dict(zip(labels,src.category_bit))
    v=pd.read_csv(OUT/'phase6/reach.csv').set_index(['scenario','bits'])
    live=pd.read_csv(OUT/'phase7/Reach.csv').set_index(['scenario','bits'])
    check(v.affected.equals(live.affected),'reach import')
    count=0
    for n,part in enumerate(pd.read_csv(OUT/'phase7/Cases.csv',chunksize=len(src)),1):
        check((part.scenario==n).all(),'ordering')
        union={1:0,2:0,4:0,8:0}
        candidate=union.copy()
        for sku,state in zip(part.SKU,part.Result):
            if state in ('Review','Rationalisation candidate'):
                union[groups[sku]]|=masks[sku]
            if state=='Rationalisation candidate':
                candidate[groups[sku]]|=masks[sku]
        for b in range(1,16):
            flagged=selected=0
            for bit in union:
                if b & bit:
                    flagged|=union[bit]
                    selected|=candidate[bit]
            check(flagged.bit_count()==v.at[(n,b),'affected'] and selected.bit_count()==v.at[(n,b),'candidate_buyers'],'portfolio reach')
            count+=1
    check(count==3645,'all sets')
    print('Independent buyer unions matched for all 3645 portfolios and candidate subsets')


if __name__=='__main__':
    main()
