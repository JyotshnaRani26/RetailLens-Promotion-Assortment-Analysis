import json
import sys
from pathlib import Path
from itertools import combinations

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from bi_project import build, FIELDS, M, EDGES


def test_deterministic_project(tmp_path):
    build(tmp_path)
    assert {p.relative_to(tmp_path) for p in tmp_path.rglob('*') if p.is_file()}=={p.relative_to(ROOT/'powerbi') for p in (ROOT/'powerbi').rglob('*') if p.is_file() and p.name!='.gitkeep'}
    for path in tmp_path.rglob('*'):
        if path.is_file():
            assert path.read_bytes()==(ROOT/'powerbi'/path.relative_to(tmp_path)).read_bytes()


def test_page_bounds():
    pages=ROOT/'powerbi/RetailLens.Report/definition/pages'
    order=json.loads((pages/'pages.json').read_bytes())['pageOrder']
    assert len(order)==len(set(order))==6
    for i,name in enumerate(order):
        page=json.loads((pages/name/'page.json').read_bytes())
        assert (page.get('visibility')=='HiddenInViewMode')==(i>=5)
        width,height=page['width'],page['height']
        visuals=[json.loads(p.read_bytes()) for p in (pages/name).rglob('visual.json')]
        assert len({v['name'] for v in visuals})==len(visuals)
        assert all(v['name']==p.parent.name for v,p in zip(visuals,(pages/name).rglob('visual.json')))
        positions=[v['position'] for v in visuals]
        for p in positions:
            assert 0<=p['x']<p['x']+p['width']<=width
            assert 0<=p['y']<p['y']+p['height']<=height
        for a,b in combinations(positions,2):
            assert any(p['x']+p['width']<=q['x'] or p['y']+p['height']<=q['y'] for p,q in [(a,b),(b,a)])


def test_import_contract():
    fields={t:' '.join(cols).lower().split() for t,cols in FIELDS.items()}
    forbidden={'household_key','basket_id','product_id','coupon_upc','store_id','password'}
    assert all(not forbidden.intersection(cols) for cols in fields.values())
    for a,x,b,y in EDGES:
        assert x.lower() in fields[a] and y.lower() in fields[b]
    for name,(table,dax,_) in M.items():
        assert "Totals[" not in dax and "Cases[" not in dax and "(Cases)" not in dax
        assert name.lower() not in fields[table]


def test_no_embedded_local_settings():
    for f in (ROOT/'powerbi').rglob('*'):
        if f.is_file():
            assert f.suffix in {'.pbip','.json','.pbir','.pbism','.tmdl','.gitkeep',''}
            content=f.read_text(encoding='utf-8').lower()
            assert not any(x in content for x in ['users\\','appdata','pgpassword','password=','household_key'])


def test_report_actions():
    definition=ROOT/'powerbi/RetailLens.Report/definition'
    bookmark=json.loads((definition/'bookmarks/resetLens.bookmark.json').read_bytes())
    targets=bookmark['explorationState']['sections']['lens5']['visualContainers']
    assert len(targets)==5
    for name in targets:
        v=json.loads((definition/f'pages/lens5/visuals/{name}/visual.json').read_bytes())['visual']
        assert v['visualType']=='slicer'
        if 'general' in v['objects']:
            assert targets[name]['singleVisual']['objects']['merge']['general']==v['objects']['general']
            state=v['objects']['general'][0]['properties']['filter']['filter']['Where'][0]['Condition']['In']
            k=state['Expressions'][0]['Column']['Property']
            assert state['Values'][0][0]['Literal']['Value']==str(dict(Cut=50,Minimum=10,Weak=20,Peers=3,Loyal=40)[k])+'L'
    for f in definition.rglob('visual.json'):
        v=json.loads(f.read_bytes())['visual']
        links=v['visualContainerObjects'].get('visualLink',[])
        for obj in links:
            for prop,value in obj['properties'].items():
                if prop=='navigationSection':
                    page=value['expr']['Literal']['Value'].strip("'")
                    assert (definition/'pages'/page/'page.json').exists()
                if prop=='bookmark':
                    assert value['expr']['Literal']['Value']=="'resetLens'"


def test_context_bindings():
    base=ROOT/'powerbi/RetailLens.Report/definition/pages'
    assert {p.name for p in base.iterdir() if p.is_dir()}=={'lens1','lens2','lens3','lens4','lens5','hover'}
    cfg=json.loads((base/'hover/page.json').read_bytes())
    param,=cfg['pageBinding']['parameters']
    flt,=cfg['filterConfig']['filters']
    assert cfg['pageBinding']['type']=='Tooltip' and param['boundFilter']==flt['name']
    assert param['fieldExpr']==flt['field'] and param['asAggregation'] is False
    assert flt['field']['Column']['Property']=='Week'
    assert flt['field']['Column']['Expression']['SourceRef']['Entity']=='Trade'
    report=' '.join(f.read_text(encoding='utf8') for f in base.rglob('*.json'))
    assert all(t not in report.lower() for t in ('right-click','drillthrough','details1','details2'))
    assert 'Episodes.Event gap' in report and 'Episodes.Window gap' in report

def test_rendered_headings():
    pages=ROOT/'powerbi/RetailLens.Report/definition/pages'
    fields={}
    for path in pages.rglob('visual.json'):
        visual=json.loads(path.read_bytes())['visual']
        if visual['visualType']=='tableEx':
            for item in visual['query']['queryState']['Values']['projections']:
                fields[item['queryRef']]=item.get('displayName')
    assert fields['Products.Households']=='Buyers'
    assert fields['Episodes.Event gap']=='Week 0'
    assert fields['Episodes.Window gap']=='Weeks 0\u20134'
    assert fields['Products.DefaultState']=='Default'


def test_weekly_report_tooltip():
    pages=ROOT/'powerbi/RetailLens.Report/definition/pages'
    target=json.loads((pages/'hover/page.json').read_bytes())
    assert target['type']=='Tooltip' and target['displayOption']=='ActualSize'
    assert target['pageBinding']['acceptsFilterContext']=='Default'
    visuals=[json.loads(f.read_bytes())['visual'] for f in (pages/'lens1').rglob('visual.json')]
    chart,=[v for v in visuals if v['visualType']=='lineChart']
    option,=chart['visualContainerObjects']['visualTooltip']
    literals={k:v['expr']['Literal']['Value'] for k,v in option['properties'].items()}
    assert literals=={'show':'true','type':"'Canvas'",'section':"'"+target['name']+"'"}
    state=chart['query']['queryState']
    assert state['Category']['projections'][0]['field']==target['pageBinding']['parameters'][0]['fieldExpr']
    assert state['Y']['projections'][0]['queryRef']=='Trade.Weekly value'
    cards=[json.loads(f.read_bytes())['visual'] for f in (pages/'hover').rglob('visual.json')]
    assert {v['query']['queryState']['Values']['projections'][0]['queryRef'] for v in cards}=={
        'Trade.Panel detail','Trade.Placement detail','Trade.Buyer receipt label'}
    assert 'Coverage unavailable' in M['Placement detail'][1]
