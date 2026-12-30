"""Generate the source project and a path-bound private Desktop instance."""
from pathlib import Path
import json
import os
from report_metrics import CHOICES, COLORS, STATES, extend
import uuid
import argparse
from bi_contract import FIELDS, EDGES

INT='#,0'
CASH='"$"#,0.00;("$"#,0.00);"$"0.00'
PCT='0.0%'
M={}


def add(table,name,dax,fmt=INT):
    assert name not in M
    # DAX reserves Totals and Cases even when TMDL accepts them as table names.
    for reserved in ('Totals','Cases'):
        dax=dax.replace(reserved, "'"+reserved+"'")
    M[name]=(table,dax,fmt)


def metrics():
    def trade(name,expr,fmt=INT):
        add('Trade',name,expr,fmt)
    trade('Panel receipts','SUM(Trade[receipts])',CASH)
    for name,col in [('Active households','buyers'),('Shopping baskets','baskets')]:
        trade(name,f"""VAR s = IF(NOT ISFILTERED(Trade[Segment]), "Entire panel", IF(HASONEFILTER(Trade[Segment]),SELECTEDVALUE(Trade[Segment])))
VAR w = IF(NOT ISFILTERED(Trade[Week]), 0, IF(HASONEFILTER(Trade[Week]),SELECTEDVALUE(Trade[Week])))
RETURN IF(NOT ISBLANK(s) && NOT ISBLANK(w), LOOKUPVALUE(Totals[{col}], Totals[Segment], s, Totals[Week], w))""")
    trade('Per basket','DIVIDE([Panel receipts],[Shopping baskets])',CASH)
    trade('Merch share','DIVIDE(SUM(Trade[supported]),SUM(Trade[covered_receipts]))',PCT)
    trade('Discount share','DIVIDE(SUM(Trade[discount_receipts]),[Panel receipts])',PCT)
    trade('Mix','DIVIDE([Panel receipts],CALCULATE([Panel receipts],ALLSELECTED(Trade[Segment])))',PCT)
    trade('Panel scope','SELECTEDVALUE(Trade[Segment],"Panel selection") & "   /   " & IF(ISFILTERED(Trade[Week]),"Selected weeks","All weeks")',None)
    add('Flow','Support runs','SUM(Flow[events])')
    add('Episodes','Complete events','COUNTROWS(Episodes)')
    add('Episodes','Possible shifts','COALESCE(CALCULATE([Complete events],KEEPFILTERS(Episodes[Signal]="possible displacement")),0)')
    for name,col in [('Observed receipts','actual'),('Historical baseline','baseline'),('Four weeks after','post_gap'),('Window gap','net')]:
        add('Episodes',name,f'SUM(Episodes[{col}])',CASH)
    add('Episodes','Immediate gap','[Observed receipts]-[Historical baseline]',CASH)
    add('Profile','Offset receipts','SUM(Profile[observed])',CASH)
    for table,cols in [
        ('Mechanisms', [('N events','estimated',INT),('Store count','stores',INT),('Gap rate','uplift',PCT),
                        ('Store low','store_lo',PCT),('Store high','store_hi',PCT),('Top SKU','leading_sku_share',PCT)]),
        ('Robustness',[('Sample','events',INT),('Gap ratio','ratio_gap',PCT)]),
        ('Offers',[('Eligible HH','eligible',INT),('Controls','available_controls',INT),('Pairs matched','pairs',INT),
                   ('Retained','retention',PCT),('Max SMD','max_after','0.000'),('Weekly gap','diagnostic_gap',CASH),
                   ('CI low','diagnostic_low',CASH),('CI high','diagnostic_high',CASH),
                   ('Days seen','observed_days',INT),('Run days','duration',INT)]),
        ('Products',[('SKU receipts','receipts',CASH),('Households','buyers',INT),('Follow up','eligible_buyers',INT),
                     ('Penetration HH','penetration',PCT),('Repeat 56d','repeat_rate',PCT),('Share in category','share','0.000%'),
                     ('Largest buyer','top_buyer_share',PCT),('Switch HH','switchers',INT),('Weeks ago','weeks_since',INT),
                     ('Percentile','receipt_pct',PCT),('Alternative','Peer',None),('Size','Pack',None)])
    ]:
        key={'Mechanisms':'Channel','Robustness':'Category','Offers':'Campaign','Products':'SKU'}[table]
        for name,col,fmt in cols:
            guard=f'HASONEVALUE({table}[{key}])' if table!='Robustness' else 'COUNTROWS(Robustness)=1'
            add(table,name,f'IF({guard},SELECTEDVALUE({table}[{col}]))',fmt)
    for name,col in [('Assignments','recipients'),('Redeemed pairs','redeeming'),('Coupon uses','redemptions'),('Overlaps','overlap')]:
        add('Offers',name,f'SUM(Offers[{col}])')
    add('Offers','Participation','DIVIDE([Redeemed pairs],[Assignments])',PCT)
    add('Products','Active SKUs','COUNTROWS(Products)')
    add('Products','Pareto','IF(HASONEVALUE(Products[Category]),MAX(Products[cumulative]))',PCT)
    defaults=dict(Cut=50,Minimum=10,Weak=20,Peers=3,Loyal=40)
    params=', '.join(f'Settings[{k}], IF(ISFILTERED(Settings[{k}]),SELECTEDVALUE(Settings[{k}]),{v})' for k,v in defaults.items())
    add('Settings','Scenario key',f'LOOKUPVALUE(Settings[scenario], {params})')
    add('Settings','Current rules','VAR n = [Scenario key] RETURN IF(ISBLANK(n),"Choose one value per control",'+
        ' & "    /    " & '.join(f'LOOKUPVALUE(Settings[{k}],Settings[scenario],n)' for k in defaults)+')',None)
    for name,cond in [('Flagged SKUs',' IN {"Review","Rationalisation candidate"}'),('Candidates','="Rationalisation candidate"'),
                      ('Protected','="Protect"'),('Kept','="Retain"'),('Sparse SKUs','="Insufficient evidence"'),('To review','="Review"')]:
        add('Cases',name,'VAR n = [Scenario key] RETURN IF(NOT ISBLANK(n),COALESCE(CALCULATE(COUNTROWS(Cases),Cases[scenario]=n,KEEPFILTERS(Cases[Result]'+cond+')),0))')
    add('Cases','Exposed receipts','VAR n = [Scenario key] RETURN CALCULATE(SUM(Cases[exposure]),Cases[scenario]=n)',CASH)
    add('Reach','Unique exposed HH','VAR n = [Scenario key] VAR mask = SUM(Focus[bit]) RETURN IF(NOT ISFILTERED(Products) && NOT ISFILTERED(Cases),LOOKUPVALUE(Reach[affected],Reach[scenario],n,Reach[bits],mask))')
    for name,col in [('Recommendation','Result'),('Rule','Reason')]:
        add('Cases',name,f'VAR n = [Scenario key] RETURN IF(HASONEVALUE(Products[SKU]),CALCULATE(SELECTEDVALUE(Cases[{col}]),Cases[scenario]=n))',None)

metrics()
extend(add)


def write(path,content):
    path.parent.mkdir(parents=True,exist_ok=True)
    if not isinstance(content,str):
        content=json.dumps(content,indent=2,ensure_ascii=False)
    encoded=(content+'\n').replace('\r\n','\n').replace('\n','\r\n').encode('utf-8')
    if path.exists() and path.read_bytes()==encoded:
        return
    # Readers must never see half-written report JSON during a regeneration.
    stage=path.with_suffix('.'+uuid.uuid4().hex[:8]+'.tmp')
    stage.write_bytes(encoded)
    stage.replace(path)


def model(root,data):
    dest=root/'RetailLens.SemanticModel'
    write(dest/'definition.pbism',{'version':'4.0','settings':{}})
    d=dest/'definition'
    write(d/'database.tmdl','database\n\tcompatibilityLevel: 1601')
    write(d/'model.tmdl','model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tsourceQueryCulture: en-US\n\n'+
          '\n'.join(f"ref table \'{k}\'" for k in [*FIELDS,*CHOICES]))
    write(d/'expressions.tmdl',f'expression DataRoot = "{data}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n\tkind: m')
    write(d/'relationships.tmdl','\n\n'.join(
        f"relationship {uuid.uuid5(uuid.NAMESPACE_DNS,a+x+b+y)}\n\tfromColumn: '{a}'.'{x}'\n\ttoColumn: '{b}'.'{y}'"
        for a,x,b,y in EDGES))
    for name,(col,values) in CHOICES.items():
        rows=','.join('{"'+v+'"}' for v in values)
        write(d/'tables'/(name+'.tmdl'),f"""table '{name}'

\tcolumn '{col}'
\t\tdataType: string
\t\tsummarizeBy: none
\t\tsourceColumn: {col}

\tpartition '{name}' = m
\t\tmode: import
\t\tsource = #table(type table [{col}=text], {{{rows}}})""")
    for name,groups in FIELDS.items():
        lines=[f"table '{name}'"]
        for measure,(table,dax,fmt) in M.items():
            if table==name:
                lines+=['',f"\tmeasure '{measure}' =",*['\t\t\t'+s for s in dax.splitlines()]]
                if measure in ['Pair plot','Gap plot']:
                    lines+=['\t\tdataCategory: ImageUrl']
                if fmt:
                    lines+=['\t\tformatString: '+fmt]
        casts=[]
        for group,dt,cast in zip(groups,['string','int64','double'],['type text','Int64.Type','type number']):
            for col in group.split():
                lines+=['',f"\tcolumn '{col}'",'\t\tdataType: '+dt,'\t\tsummarizeBy: none','\t\tsourceColumn: '+col]
                casts.append('{"'+col+'", '+cast+'}')
        lines+=['',f"\tpartition '{name}' = m",'\t\tmode: import','\t\tsource =','\t\t\t\tlet',
                f'\t\t\t\t    Csv = Csv.Document(File.Contents(DataRoot & "\\{name}.csv"),[Delimiter=",",Encoding=65001,QuoteStyle=QuoteStyle.Csv]),',
                '\t\t\t\t    Headers = Table.PromoteHeaders(Csv,[PromoteAllScalars=true]),',
                '\t\t\t\t    Filled = Table.ReplaceValue(Headers,"",null,Replacer.ReplaceValue,Table.ColumnNames(Headers)),',
                '\t\t\t\t    Types = Table.TransformColumnTypes(Filled,{'+','.join(casts)+'},"en-US")',
                '\t\t\t\tin Types']
        write(d/'tables'/(name+'.tmdl'),'\n'.join(lines))

def build(root,data='SET_LOCAL_FOLDER'):
    from report_pages import pages, bookmarks, schema, NAVY, PANEL, SURFACE, TEAL, BLUE, GOLD, RED, INK, MUTED
    write(root/'RetailLens.pbip',{'version':'1.0','artifacts':[{'report':{'path':'RetailLens.Report'}}],
          'settings':{'enableAutoRecovery':True}})
    model(root,data)
    dest=root/'RetailLens.Report'
    write(dest/'definition.pbir',{'version':'4.0','datasetReference':{'byPath':{'path':'../RetailLens.SemanticModel'}}})
    definition=dest/'definition'
    write(definition/'version.json',schema('versionMetadata',version='2.0.0'))
    theme=dict(name='RetailLens',dataColors=COLORS,background=PANEL,foreground=INK,
               tableAccent=TEAL,good=TEAL,neutral=GOLD,bad=RED,foregroundNeutralSecondary=INK,
               foregroundNeutralTertiary=MUTED,backgroundLight=SURFACE,backgroundNeutral=SURFACE,
               textClasses={k:{'fontFace':'Segoe UI','color':INK} for k in ['label','title','callout','header']})
    write(dest/'StaticResources/RegisteredResources/Lens.json',theme)
    themes={'baseTheme':dict(name='CY24SU10',reportVersionAtImport='5.59',type='SharedResources'),
            'customTheme':dict(name='Lens.json',reportVersionAtImport='5.59',type='RegisteredResources')}
    package=dict(name='RegisteredResources',type='RegisteredResources',items=[
                 dict(name='Lens.json',path='Lens.json',type='CustomTheme')])
    write(definition/'report.json',schema('report',themeCollection=themes,resourcePackages=[package]))
    write(definition/'pages/pages.json',schema('pagesMetadata',pageOrder=['lens'+str(i) for i in range(1,6)]+['hover'],activePageName='lens1'))
    pages(definition/'pages')
    bookmarks(definition)
    print(len(M),'measures',len(list(definition.rglob('visual.json'))),'containers')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--private',action='store_true')
    if parser.parse_args().private:
        local=Path(os.environ['LOCALAPPDATA'])/'RetailLens'
        source=local/'data/processed/phase7'
        from reporting import digest,read_json,PIN,check
        v=read_json(source/'verified.json')
        check(v['source']==PIN and all(digest(source/k)==h for k,h in v['files'].items()),'private inputs')
        root=local/'BI9'
        root.mkdir(exist_ok=False)
        build(root,str(source))
    else:
        build(Path(__file__).resolve().parents[1]/'powerbi')
