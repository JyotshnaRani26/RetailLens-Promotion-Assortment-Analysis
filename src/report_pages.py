"""Five visible pages, with a compact report tooltip."""
import json

from bi_project import M, FIELDS, CHOICES, STATES, COLORS, write


SCHEMA='https://developer.microsoft.com/json-schemas/fabric/item/report/definition/'
NAVY,PANEL,SURFACE,TEAL,BLUE,GOLD,RED,INK,MUTED='#0B1220 #142238 #233955 #54D6C7 #7B9CF5 #E9B65D #E57373 #F1F5F9 #94A3B8'.split()
VERSIONS={'pagesMetadata':'1.0.0','versionMetadata':'1.0.0','visualContainer':'2.1.0','page':'2.0.0','report':'2.1.0'}


def schema(key,**props):
    return {'$schema':SCHEMA+key+'/'+VERSIONS[key]+'/schema.json',**props}


def lit(value):
    if isinstance(value,str):
        value="'"+value.replace("'","''")+"'"
    elif isinstance(value,bool):
        value=str(value).lower()
    else:
        value=str(value)+'D'
    return {'expr':{'Literal':{'Value':value}}}


def fmt(**props):
    return [{'properties':{k:({'solid':{'color':lit(v)}} if isinstance(v,str) and v.startswith('#') else lit(v))
                           for k,v in props.items()}}]


def field(s):
    if s in M:
        table,prop,kind=M[s][0],s,'Measure'
    else:
        table,prop=s.split('.')
        assert (table in CHOICES and prop==CHOICES[table][0]) or (table in FIELDS and prop in ' '.join(FIELDS[table]).split()),s
        kind='Column'
    return {kind:{'Expression':{'SourceRef':{'Entity':table}},'Property':prop}}


def projection(s):
    name=M[s][0]+'.'+s if s in M else s
    labels={'SKU receipts':'Receipts','Run label':'Runs','Products.SKU':'Category rank','Recommendation':'Decision',
            'Event gap':'Week 0','Window gap':'Weeks 0–4','Households':'Buyers','Follow up':'Eligible',
            'Repeat 56d':'Repeat','Switch HH':'Switchers','Alternative':'Possible match','Revenue rank USD':'Receipts',
            'Products.DefaultState':'Default','Change label':'Change','Change flag':'Flag','Niche guard':'Evidence',
            'Eligible HH':'Eligible','Pairs matched':'Pairs','Match check':'Evidence','Pair plot':'95% interval',
            'Gap plot':'95% interval','N events':'Events','Detail revenue':'Receipts','Leading share':'Share',
            'Change reason':'Reason','Gap ratio':'Gap','Robustness.Screen':'Screen','Robustness.Method':'Baseline',
            'To review':'Review','Sparse SKUs':'Sparse','Protected':'Protect','Kept':'Retain','Candidates':'Candidates'}
    # Native references identify calculations. Only displayName changes a rendered heading.
    col=dict(field=field(s),queryRef=name,nativeQueryRef=name.split('.')[1])
    if s in labels:
        col['displayName']=labels[s]
    return col


def states(**props):
    return [dict(selector=dict(id='default'),**fmt(**props)[0])]


def link(kind,**props):
    return fmt(show=True,type=kind,**props)


def selection(col,value):
    table,prop=col.split('.')
    ref={'Column':{'Expression':{'SourceRef':{'Source':'s'}},'Property':prop}}
    scalar=str(value)+'L' if isinstance(value,int) else "'"+value+"'"
    return {'filter':{'Version':2,'From':[{'Name':'s','Entity':table,'Type':0}],
            'Where':[{'Condition':{'In':{'Expressions':[ref],'Values':[[{'Literal':{'Value':scalar}}]]}}}]}}


def category_colors(col,values):
    return [{'selector':{'data':[{'scopeId':{'Comparison':{'ComparisonKind':0,'Left':field(col),
              'Right':{'Literal':{'Value':"'"+v+"'"}}}}}]},'properties':fmt(fill=c)[0]['properties']}
            for v,c in values]


def bookmarks(definition):
    directory=definition/'bookmarks'
    VERSIONS.update(bookmarksMetadata='1.0.0',bookmark='1.0.0')
    write(directory/'bookmarks.json',schema('bookmarksMetadata',items=[{'name':'resetLens'}]))
    targets={}
    for f in (definition/'pages/lens5/visuals').glob('*/visual.json'):
        obj=json.loads(f.read_bytes())
        vis=obj['visual']
        if vis['visualType']!='slicer':
            continue
        merge=vis['objects'].get('general',[])
        updates={'merge':{'general':merge}}
        if not merge:
            continue
        targets[obj['name']]={'singleVisual':{'visualType':'slicer','objects':updates}}
    write(directory/'resetLens.bookmark.json',schema('bookmark',name='resetLens',displayName='Restore base rules',
        options=dict(suppressDisplay=True,suppressActiveSection=True,applyOnlyToTargetVisuals=True,targetVisualNames=list(targets)),
        explorationState=dict(version='1.3',activeSection='lens5',sections={'lens5':dict(visualContainers=targets)})))


class Page:
    def __init__(self,root,number,title,note='',binding=None):
        self.name='lens'+str(number) if number<=5 else 'hover'
        self.path=root/self.name
        self.z=0
        self.width,self.height=(1440,810) if number!=8 else (480,222)
        settings={}
        if binding:
            assert number==8 and binding=='Trade.Week'
            kind='Tooltip'
            settings=dict(type=kind,visibility='HiddenInViewMode',pageBinding=dict(name=self.name+'Binding',type=kind,acceptsFilterContext='Default',
                parameters=[dict(name=self.name+'Key',boundFilter=self.name+'Scope',asAggregation=False,fieldExpr=field(binding))]),
                filterConfig=dict(filters=[dict(name=self.name+'Scope',field=field(binding),type='Categorical',howCreated='User')]))
        write(self.path/'page.json',schema('page',name=self.name,displayName=title,
            displayOption='ActualSize' if binding else 'FitToPage',width=self.width,height=self.height,objects={'background':fmt(color=NAVY,transparency=0)},**settings))
        if number==8:
            return
        self.text(24,8,222,56,'◉  RetailLens',22,TEAL)
        if number<=5:
            for i,label in enumerate(['Overview','Promotions','Campaigns','Assortment','Simulator'],1):
                self.button(254+(i-1)*234,12,226,42,label,link('PageNavigation',navigationSection='lens'+str(i)),i==number)
        self.text(24,66,409,48,title,19,INK)
        self.text(442,70,974,44,note,12,MUTED)

    def text(self,x,y,w,h,value,size,color):
        style={'fontFamily':'Segoe UI Semibold' if size>12 else 'Segoe UI','fontSize':str(size)+'pt','color':color}
        self.visual('textbox',x,y,w,h,'',objects={'general':[{'properties':{'paragraphs':[
            {'textRuns':[{'value':value,'textStyle':style}]}]}}]})

    def button(self,x,y,w,h,label,action,active=False):
        self.visual('actionButton',x,y,w,h,'',extras={'visualLink':action,
                 'background':fmt(show=True,color=TEAL if active else SURFACE,transparency=0)},objects={
                 'text':fmt(show=True)+states(text=label,fontFamily='Segoe UI Semibold',fontSize=12,fontColor=NAVY if active else INK),
                 'icon':fmt(show=False),'outline':fmt(show=False),'fill':fmt(show=False)})

    def visual(self,kind,x,y,w,h,title,objects=None,sort=None,extras=None,sync=None,**roles):
        self.z+=1
        vid=f'{self.name}v{self.z:02d}'
        assert x+w<=self.width and y+h<=self.height,(vid,x,y)
        plain=kind in ['textbox','actionButton']
        container=dict(background=fmt(show=not plain,color=PANEL,transparency=0),
                       border=fmt(show=False,color=SURFACE,radius=8))
        if title:
            container['title']=fmt(show=True,text=title,fontColor=INK,fontSize=12,fontFamily='Segoe UI Semibold',alignment='left')
            if title.startswith('@'):
                container['title'][0]['properties']['text']={'expr':field(title[1:])}
        container.update(extras or {})
        config=dict(visualType=kind,visualContainerObjects=container,drillFilterOtherVisuals=True)
        if sync:
            config['syncGroup']=dict(groupName=sync,fieldChanges=False,filterChanges=True)
        if objects:
            config['objects']=objects
        if roles:
            config['query']={'queryState':{role:{'projections':[projection(v) for v in fields.split('|')]}
                                           for role,fields in roles.items()}}
            if sort:
                config['query']['sortDefinition']={'sort':[{'field':field(sort.lstrip('-')),
                    'direction':'Descending' if sort.startswith('-') else 'Ascending'}]}
        write(self.path/'visuals'/vid/'visual.json',schema('visualContainer',name=vid,
              position=dict(x=x,y=y,z=self.z*1000,width=w,height=h,tabOrder=self.z*1000),visual=config))

    def slicer(self,x,w,label,col,default=None,sync=None,single=False,y=120,h=80):
        objects={'data':fmt(mode='List' if default is not None else 'Dropdown'),
                 'header':fmt(show=False),'selection':fmt(strictSingleSelect=default is not None,singleSelect=single or default is not None,
                                                       selectAllCheckboxEnabled=False),
                 'items':fmt(fontColor=INK,background=SURFACE,textSize=11)}
        if default is not None:
            objects['general']=[dict(properties={'filter':selection(col,default)})]
            objects['orientation']=fmt(orientation=1)
            objects['data'][0]['properties']['mode']=lit('Tile')
            objects['general'][0]['properties']['orientation']=lit(1)
        self.visual('slicer',x,y,w,h,label,Values=col,objects=objects,sync=sync)

    def card(self,x,y,w,h,title,metric,color=TEAL,size=23):
        self.visual('card',x,y,w,h,title,Values=metric,objects={'categoryLabels':fmt(show=False),
            'labels':fmt(color=color,fontSize=size,labelDisplayUnits=1,fontFamily='Segoe UI Semibold')})

    def cards(self,items,y=212):
        step=1404//len(items)
        for i,(label,metric,*color) in enumerate(items):
            self.card(24+i*step,y,step-12,94,label,('KPI '+metric if 'KPI '+metric in M else metric),
                     color[0] if color else (TEAL if i<2 else INK))

    def table(self,x,y,w,h,title,fields,sort=None,paint=False,images=False,columns=None):
        values=fmt(fontColorPrimary=INK,fontColorSecondary=INK,backColorPrimary=PANEL,backColorSecondary=PANEL,fontSize=10)
        if paint:
            values.append(dict(selector={'metadata':'Cases.Recommendation','data':[{'dataViewWildcard':{'matchingOption':1}}]},
                properties={'fontColor':{'solid':{'color':{'expr':field('Decision color')}}}}))
        grid=fmt(gridVertical=False,gridHorizontal=True,gridHorizontalColor=SURFACE,rowPadding=3,imageHeight=24)
        sizes={'Pair plot':225,'Gap plot':150,'Robustness.Category':98,'Robustness.Screen':106,
               'Robustness.Method':88,'Sample':57,'Gap ratio':75,'Trade.Segment':236,'Detail revenue':122,'Leading share':106}
        if columns:
            assert len(columns)==len(fields.split('|')) and sum(columns)<=w-12
            sizes.update(zip(fields.split('|'),columns))
        widths=[dict(selector={'metadata':projection(s)['queryRef']},properties={'value':lit(sizes[s])})
                for s in fields.split('|') if s in sizes]
        if ' plot' in fields:
            grid[0]['properties'].update(imageWidth=lit(210 if 'Pair plot' in fields else 144),imageHeight=lit(23))
        self.visual('tableEx',x,y,w,h,title,Values=fields,sort=sort,objects={'grid':grid,'columnWidth':widths,
            'columnHeaders':fmt(fontColor=TEAL,backColor=SURFACE,fontSize=10,wordWrap=True),
            'values':values,'total':fmt(totals=False)})

    def plot(self,x,y,w,h,title,category,metric,group=None,kind='lineChart',sort=None,tip=False,colors=None,**extra):
        roles=dict(Category=category,Y=metric,**extra)
        if group:
            roles['Series']=group
        cfg={'categoryAxis':fmt(labelColor=INK,showAxisTitle=False,fontSize=10),
             'valueAxis':fmt(labelColor=INK,showAxisTitle=False,gridlineColor=SURFACE,fontSize=10),
             'legend':fmt(show=bool(group or '|' in metric),labelColor=INK,showTitle=False,fontSize=10)}
        if colors:
            cfg['dataPoint']=category_colors(group or category,colors)
        if kind=='clusteredBarChart':
            cfg['categoryAxis'][0]['properties'].update(maximumSize=lit(50))
            cfg['valueAxis'][0]['properties'].update(labelDisplayUnits=lit(1))
        if kind=='scatterChart':
            cfg['bubbles']=fmt(bubbleSize=-15)
            cfg['categoryAxis']=fmt(labelColor=INK,showAxisTitle=True,start=0,end=1)
            cfg['valueAxis']=fmt(labelColor=INK,showAxisTitle=True,start=0,end=1)
        if kind in ('clusteredBarChart','waterfallChart'):
            cfg['labels']=fmt(show=True,color=INK,fontSize=10,labelDisplayUnits=1)
        # Desktop calls the option Report page but persists the Canvas enum in PBIR.
        self.visual(kind,x,y,w,h,title,sort=sort,**roles,objects=cfg,
                    extras={'visualTooltip':fmt(show=True,type='Canvas',section='hover')} if tip else None)

    def footer(self,note):
        self.text(24,764,1392,43,note,11,GOLD)

def pages(dest):
    p=Page(dest,1,'Commercial Overview','Observed panel   /   711 days   /   Coupon-coded receipts stay in totals. They do not measure redemptions.')
    p.slicer(24,425,'Department and category','Trade.Segment',single=True)
    p.slicer(461,200,'Week','Trade.Week',single=True)
    p.slicer(673,440,'Weekly trend','TrendChoice.Metric','Receipts')
    p.card(1125,120,291,80,'Receipts per active buyer','Buyer receipt label',BLUE,17)
    p.cards([('Panel receipts','Panel receipts'),('Shopping baskets','Shopping baskets'),('Active households','Active households'),
             ('Per basket','Per basket'),('Placement share','Merch share',BLUE),('Discount share','Discount share',GOLD)])
    p.plot(24,318,751,253,'@Weekly title','Trade.Week','Weekly value',sort='Trade.Week',tip=True)
    p.plot(787,318,629,253,'Seven leading segments   /   Share of receipts','Trade.Segment','Leading share',
           kind='clusteredBarChart',sort='-Leading share',Tooltips='Panel receipts|Segment label')
    p.plot(24,583,405,170,'Placement   /   Covered receipts','Placement.Coverage','Placement mix',
           kind='clusteredBarChart',sort='-Placement mix',colors=[('With placement',TEAL),('No recorded placement',BLUE)])
    p.table(441,583,499,170,'Segment detail   /   USD','Trade.Segment|Detail revenue|Leading share','-Leading share')
    p.card(952,583,464,79,'Selection   /   Total receipts','Panel detail',INK,11)
    p.card(952,674,464,79,'Included in total','Coupon label',GOLD,12)
    p.footer('Early weeks reflect rising participation. Use a single category and week or clear each filter. Placement uses covered receipts only. Discounts can overlap placement.')

    p=Page(dest,2,'Promotion Intelligence','Historical gaps only   /   No group meets the investment evidence standard. Blank bounds mean too few comparisons.')
    p.slicer(24,340,'Category   /   All panels','Focus.Category')
    p.slicer(376,280,'Placement','Episodes.Mechanism')
    p.slicer(668,340,'Event pattern','Episodes.Signal')
    p.slicer(1020,396,'Inspect an event','Episodes.Event',single=True)
    p.cards([('Category runs','Support runs'),('Complete events','Complete events'),('Week 0 gap','Immediate gap'),
             ('Next four weeks','Four weeks after'),('Net gap · weeks 0–4','Window gap',BLUE),('Possible shifts','Possible shifts',GOLD)])
    p.plot(24,318,661,237,'@Profile title','Profile.Offset','Offset receipts|Historical baseline',sort='Profile.Offset')
    p.plot(697,318,349,237,'Gap bridge   /   USD','Bridge.Period','Period gap',kind='waterfallChart')
    p.table(1058,318,358,237,'Qualification by category','Qualification.Stage|Run label','Qualification.Stage',columns=[222,112])
    p.table(24,567,605,186,'Immediate gap   /   Store intervals centered at zero','Mechanisms.Channel|N events|Gap plot|Gap rate|Store low|Store high',columns=[145,59,150,74,75,78])
    p.table(641,567,457,186,'Sensitivity by category','Robustness.Category|Robustness.Method|Robustness.Screen|Sample|Gap ratio',columns=[101,82,132,60,59])
    p.table(1110,567,306,186,'Gap by event   /   USD','Episodes.Event|Event gap|Window gap','-Event gap',columns=[67,90,122])
    p.footer('Select an event to update the trend and gaps. Net includes week 0 and the next four weeks. Qualification, intervals and sensitivity stay at category level.')

    p=Page(dest,3,'Campaigns','Redemption measures participation. Matched weekly changes remain exploratory. No campaign passed all evidence checks.')
    p.slicer(24,257,'Campaign type','Offers.Type')
    p.slicer(293,249,'Campaign number','Offers.Campaign',single=True)
    p.card(554,120,862,80,'Campaign spotlight','Spotlight',BLUE,16)
    p.cards([('Assignments','Assignments'),('Redeeming pairs','Redeemed pairs'),('Participation','Participation'),
             ('Coupon uses','Coupon uses'),('Overlapping assignments','Overlaps',GOLD)])
    p.plot(24,318,370,184,'Participation by type','Offers.Type','Participation',kind='clusteredBarChart')
    p.table(406,318,643,184,'Campaign participation   /   Assignments include overlap',
        'Offers.Campaign|Offers.Type|Assignments|Redeemed pairs|Coupon uses|Participation|Overlaps','-Assignments')
    p.card(1061,318,355,86,'Matched population','Support detail',INK,13)
    p.card(1061,416,355,86,'Evidence check','Match summary',GOLD,15)
    p.table(24,514,654,239,'Matched change   /   Weekly USD and conditional 95% interval',
            'Offers.Campaign|Pair plot|Weekly gap|CI low|CI high','-Weekly gap',columns=[95,230,119,92,94])
    p.table(690,514,726,239,'Matching quality   /   Same store',
            'Offers.Campaign|Eligible HH|Controls|Pairs matched|Retained|Max SMD|Match check','-Pairs matched',columns=[91,80,92,72,89,103,168])
    p.footer('Center tick = $0. Only matched samples with ≥30 pairs have intervals. Retention below 50% or standardized differences above 0.10 weaken comparisons.')

    p=Page(dest,4,'Assortment Intelligence','Default rules   /   Labels show observed category rank. Select a rank to inspect the buyer evidence below.')
    p.slicer(24,400,'Category   /   Synced with Simulator','Focus.Category',sync='rangeCategory')
    p.slicer(436,384,'Default decision','Products.DefaultState')
    p.slicer(832,584,'Inspect a category rank','Products.SKU',single=True)
    p.cards([('Observed items','Active SKUs',INK)]+[(s,m,c) for s,m,c in zip(
        ['Protect','Retain','Review','Candidate','Too little data'],['Protected','Kept','To review','Candidates','Sparse SKUs'],COLORS)])
    p.plot(24,318,422,226,'Receipt concentration by rank','Products.Rank','Pareto','Products.Category',sort='Products.Rank')
    p.plot(458,318,513,226,'Receipt percentile vs. 56-day repeat','Products.SKU','Repeat 56d','Products.DefaultState',
           kind='scatterChart',X='Percentile',Tooltips='Households|Share in category|Niche guard',colors=list(zip(STATES,COLORS)))
    p.plot(983,318,433,226,'Decisions by product','Actions.State','Selected count',kind='clusteredBarChart',
           colors=list(zip(STATES,COLORS)),sort='-Selected count')
    p.table(24,556,1060,197,'Risk scanner   /   Buyers eligible for 56-day repeat and observed switching',
            'Products.SKU|Recommendation|Change reason|SKU receipts|Households|Follow up|Repeat 56d|Switch HH|Alternative','-SKU receipts',True,columns=[200,115,135,93,61,66,65,80,221])
    p.table(1096,556,320,197,'Loyal buyers beyond the core','Products.SKU|Niche guard',columns=[209,89])
    p.footer('A point needs follow-up evidence. Compare within category. A switch suggests a possible alternative. Check availability before acting.')

    p=Page(dest,5,'Decision Simulator','Flagged = Review + Candidate. Exposure is historical spend. Affected households are counted once per selected portfolio.')
    for i,(label,col,val) in enumerate(zip(['Receipt percentile','Min. buyers','Weak repeat %','Switchers','Loyal repeat %'],
                                            ['Cut','Minimum','Weak','Peers','Loyal'],[50,10,20,3,40])):
        p.slicer(24+280*i,268,label,'Settings.'+col,val,h=112)
    p.cards([('Flagged items','Flagged SKUs'),('Historical exposure','Exposed receipts'),('Unique households','Unique exposed HH'),
             ('Candidates','Candidates',RED),('Changed decisions','KPI Changed',GOLD)],244)
    p.plot(24,350,535,182,'Decisions   /   Selected vs. default','Actions.State','Selected count|Default count',kind='clusteredBarChart')
    p.table(571,350,492,182,'Decision mix by category','Focus.Category|Protected|Kept|To review|Candidates|Sparse SKUs')
    p.card(1075,350,341,78,'Compared with original rules','Rule summary',BLUE,12)
    p.table(1075,440,341,92,'Change from default','Queue change|Buyer change|Exposure change')
    p.table(24,544,1120,209,'Changed decisions first   /   Compare the rule and supporting evidence',
           'Products.SKU|Products.DefaultState|Recommendation|Change label|Change flag|Change reason|Repeat 56d|Switch HH|Revenue rank USD',
           '-Change flag',True,columns=[217,140,145,84,46,144,73,87,123])
    p.slicer(1156,260,'Portfolio','Focus.Category',sync='rangeCategory',y=544)
    p.button(1156,634,260,50,'↺   Reset defaults',link('Bookmark',bookmark='resetLens'),True)
    p.text(1156,690,260,65,'Try 2 switchers. Compare the flagged queue.',11,INK)
    p.footer('Default rules use percentile 50, 10 buyers, repeat below 20%, 3 switchers and 40% loyalty. Exposure measures past purchases.')

    p=Page(dest,8,'Weekly context','','Trade.Week')
    p.card(8,8,464,60,'Weekly receipts and activity','Panel detail',INK,11)
    p.card(8,76,464,64,'Placement receipts / covered receipts','Placement detail',TEAL,12)
    p.card(8,148,464,66,'Receipts per active household','Buyer receipt label',BLUE,15)
