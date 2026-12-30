"""Business-facing display measures. Raw values stay numeric for reconciliation."""
CHOICES={
    'TrendChoice':('Metric',['Receipts','Baskets','Households']),
    'Qualification':('Stage',['1   Support runs','2   Purchased','3   Partial or better','4   Complete']),
    'Bridge':('Period',['1   Event','2   Next 4 weeks']),
    'Placement':('Coverage',['With placement','No recorded placement']),
    'Actions':('State',['Protect','Retain','Review','Rationalisation candidate','Insufficient evidence'])
}
STATES=CHOICES['Actions'][1]
COLORS=['#54D6C7','#7B9CF5','#E9B65D','#E57373','#94A3B8']


def english(x,pattern):
    return f'FORMAT({x},"{pattern}","en-US")'


def concise(name,money=False):
    unit='"$" & ' if money else ''
    digits='#,##0.00' if money else '#,##0'
    return f"""VAR amount = [{name}]
RETURN IF(ISBLANK(amount),"—",IF(amount<0,"−","") & {unit}SWITCH(TRUE(),
ABS(amount)>=1000000,FORMAT(ABS(amount)/1000000,"0.00","en-US") & "M",
ABS(amount)>=10000,FORMAT(ABS(amount)/1000,"0.0","en-US") & "K",
FORMAT(ABS(amount),"{digits}","en-US")))"""


def interval(center,low,high,scale):
    # Fixed symmetric scale and a zero tick allow row comparisons. Never impute missing bounds.
    return f"""VAR midPt = [{center}]
VAR lowerPt = [{low}]
VAR upperPt = [{high}]
VAR axisMax = {scale}
VAR leftX = 110 + ROUND(100*DIVIDE(lowerPt,axisMax),0)
VAR rightX = 110 + ROUND(100*DIVIDE(upperPt,axisMax),0)
VAR dotX = 110 + ROUND(100*DIVIDE(midPt,axisMax),0)
RETURN IF(NOT ISBLANK(midPt) && ABS(midPt)<=axisMax && (ISBLANK(lowerPt) || MAX(ABS(lowerPt),ABS(upperPt))<=axisMax),
"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='220' height='24' viewBox='0 0 220 24'><path d='M10 12 H210' stroke='%23233955'/><path d='M110 0 V24' stroke='%2394A3B8'/>" &
IF(NOT ISBLANK(lowerPt) && NOT ISBLANK(upperPt),"<path d='M" & leftX & " 12 H" & rightX & "' stroke='%237B9CF5' stroke-width='4'/>","") &
"<circle cx='" & dotX & "' cy='12' r='5' fill='%2354D6C7'/></svg>")"""


def extend(add):
    def calc(t,name,expr,fmt=None):
        add(t,name,expr,fmt)
    for name in ['Panel receipts','Shopping baskets','Active households','Per basket','Support runs','Complete events',
                 'Immediate gap','Four weeks after','Window gap','Possible shifts','Assignments','Redeemed pairs',
                 'Coupon uses','Overlaps','Active SKUs','Protected','Kept','To review','Candidates','Sparse SKUs',
                 'Flagged SKUs','Exposed receipts','Unique exposed HH']:
        calc('Trade','KPI '+name,concise(name,name in ['Panel receipts','Per basket','Immediate gap','Four weeks after','Window gap','Exposed receipts']))
    calc('Trade','Weekly value','SWITCH(SELECTEDVALUE(TrendChoice[Metric],"Receipts"),"Households",[Active households],"Baskets",[Shopping baskets],[Panel receipts])','#,0')
    calc('Trade','Weekly title','"Weekly " & LOWER(SELECTEDVALUE(TrendChoice[Metric],"Receipts")) & IF(SELECTEDVALUE(TrendChoice[Metric],"Receipts")="Receipts"," • USD","")')
    calc('Trade','Placement mix','VAR coveredAmount=SUM(Trade[covered_receipts]) VAR supportedAmount=SUM(Trade[supported]) RETURN IF(HASONEVALUE(Placement[Coverage]),DIVIDE(IF(SELECTEDVALUE(Placement[Coverage])="With placement",supportedAmount,coveredAmount-supportedAmount),coveredAmount))','0.0%')
    calc('Trade','Leading share','VAR leaders=TOPN(7,ALLSELECTED(Trade[Segment]),[Panel receipts],DESC,Trade[Segment],ASC) RETURN IF(SELECTEDVALUE(Trade[Segment]) IN leaders,[Mix])','0.0%')
    calc('Trade','Coded amount','CALCULATE([Panel receipts],KEEPFILTERS(FILTER(VALUES(Trade[Segment]),CONTAINSSTRING(Trade[Segment],"COUPON"))))','"$"#,0.00')
    calc('Trade','Panel detail','IF(ISBLANK([Panel receipts]),"No observations",'+english('[Panel receipts]','$#,##0.00')+' & "    •    " & IF(ISBLANK([Shopping baskets]),"Choose one category and week or clear both",'+english('[Shopping baskets]','#,##0')+' & " baskets    •    " & '+english('[Active households]','#,##0')+' & " households"))')
    calc('Flow','Qualified runs','SWITCH(SELECTEDVALUE(Qualification[Stage]),"1   Support runs",[Support runs],"2   Purchased",CALCULATE([Support runs],Flow[Eligibility]<>"no observed purchase"),"3   Partial or better",CALCULATE([Support runs],Flow[Eligibility] IN {"partial only","complete"}),"4   Complete",CALCULATE([Support runs],Flow[Eligibility]="complete"))','0')
    calc('Episodes','Period gap','IF(HASONEVALUE(Bridge[Period]),SWITCH(SELECTEDVALUE(Bridge[Period]),"1   Event",[Immediate gap],"2   Next 4 weeks",[Four weeks after]),[Window gap])','"$"0.00')
    calc('Episodes','Profile title','"Promotion Autopsy   /   " & IF(HASONEVALUE(Episodes[Event]),"Event " & SELECTEDVALUE(Episodes[Event]),FORMAT([Complete events],"0","en-US") & " events") & "   •   Week 0 = support"')
    calc('Episodes','Event gap','IF(HASONEVALUE(Episodes[Event]),[Immediate gap])','"$"0.00')
    calc('Mechanisms','Gap plot',interval('Gap rate','Store low','Store high',1))
    calc('Offers','Pair plot',interval('Weekly gap','CI low','CI high',20))
    calc('Offers','Spotlight','IF(HASONEVALUE(Offers[Campaign]),"Campaign " & SELECTEDVALUE(Offers[Campaign]) & "    /    " & FORMAT([Pairs matched],"#,##0","en-US") & " pairs    /    " & IF(ISBLANK([Weekly gap]),"Gap unavailable",FORMAT([Weekly gap],"$0.00","en-US") & " per week"),"Select campaign 18 to inspect matching")')
    calc('Offers','Match check','IF(HASONEVALUE(Offers[Campaign]),SWITCH(TRUE(),[Pairs matched]<30,"Few pairs",[Max SMD]>0.10,"Imbalance",[Retained]<0.5,"Low retention","Review trends"))')
    calc('Products','Change flag','VAR resultNow=[Recommendation] RETURN IF(NOT ISBLANK(resultNow),IF(resultNow=SELECTEDVALUE(Products[DefaultState]),0,1))','0')
    calc('Products','Change label','IF([Change flag]=1,"Changed",IF(NOT ISBLANK([Change flag]),"Same"))')
    calc('Products','Niche guard','IF(HASONEVALUE(Products[SKU]) && [Rule]="LOYAL_REPEAT" && [Pareto]-[Share in category]>=0.8,"Loyal tail")')
    calc('Products','Core target','IF(NOT ISBLANK([Pareto]),0.8)','0%')
    calc('Products','Point size','IF(NOT ISBLANK([Repeat 56d]),1)','0')
    calc('Products','Decision color','SWITCH([Recommendation],'+','.join(f'"{label}","{color}"' for label,color in zip(STATES,COLORS))+')')
    calc('Settings','Rule summary','IF(ISBLANK([Scenario key]),"Choose one value per control","Scenario " & [Scenario key] & "    •    " & IF([Scenario key]=122,"Default rules","Compared with default 122"))')
    calc('Cases','Selected count','SWITCH(SELECTEDVALUE(Actions[State]),"Protect",[Protected],"Retain",[Kept],"Review",[To review],"Rationalisation candidate",[Candidates],"Insufficient evidence",[Sparse SKUs])','0')
    calc('Cases','Default count','CALCULATE([Selected count],REMOVEFILTERS(Settings))','0')
    calc('Cases','Changed items','VAR n=[Scenario key] RETURN IF(NOT ISBLANK(n),COALESCE(COUNTROWS(FILTER(CALCULATETABLE(Cases,Cases[scenario]=n),Cases[Result]<>RELATED(Products[DefaultState]))),0))','0')
    for name,metric,pattern in [('Queue change','Flagged SKUs','+0;-0;0'),('Buyer change','Unique exposed HH','+0;-0;0'),('Exposure change','Exposed receipts','+"$"0.00;-"$"0.00;"$"0.00')]:
        calc('Settings',name,f'IF(NOT ISBLANK([{metric}]),[{metric}]-CALCULATE([{metric}],REMOVEFILTERS(Settings)))',pattern)

    calc('Flow','Run label',concise('Qualified runs'))
    calc('Trade','Placement detail','IF(ISBLANK([Merch share]),"Coverage unavailable",FORMAT(SUM(Trade[supported]),"$#,##0.00","en-US") & " of " & FORMAT(SUM(Trade[covered_receipts]),"$#,##0.00","en-US"))')
    calc('Trade','Coupon label','IF(NOT ISBLANK([Panel receipts]),FORMAT(COALESCE([Coded amount],0),"$#,##0.00","en-US") & " in coupon-coded segments")')
    calc('Trade','For each active buyer','DIVIDE([Panel receipts],[Active households])','"$"0.00')
    calc('Products','Recent repeat','IF([Niche guard]="Loyal tail",1,0)','0')
    calc('Products','Repeat note','IF(HASONEVALUE(Products[SKU]),[Rule] & "   •   " & FORMAT([Follow up],"#,##0","en-US") & " eligible buyers", "Choose a category rank")')
    calc('Trade','Segment label','IF(CONTAINSSTRING(SELECTEDVALUE(Trade[Segment],""),"COUPON"),"Coupon coded","Other")')
    calc('Offers','Support detail','IF(HASONEVALUE(Offers[Campaign]),"Eligible   " & FORMAT([Eligible HH],"0","en-US") & "    /    Pool   " & FORMAT([Controls],"0","en-US"),"Same-store controls only")')
    calc('Episodes','Autopsy flag','SELECTEDVALUE(Episodes[Signal],"Select one event")')
    calc('Settings','KPI Changed',concise('Changed items'))

    calc('Trade','Revenue USD','IF(NOT ISBLANK([Panel receipts]),FORMAT([Panel receipts],"$#,##0.00","en-US"))')
    calc('Products','Revenue rank USD','IF(NOT ISBLANK([SKU receipts]),FORMAT([SKU receipts],"$#,##0.00","en-US"))')
    calc('Trade','Detail revenue','IF([Leading share]>0,[Revenue USD])')
    calc('Offers','Match summary','IF(HASONEVALUE(Offers[Campaign]),[Match check],"No approved effects")')

    # Explicit locale keeps headline and tooltip grouping consistent across desktop regions.
    calc('Trade','Buyer receipt label','IF(NOT ISBLANK([For each active buyer]),FORMAT([For each active buyer],"$#,##0.00","en-US"))')
    reasons={'SPARSE':'Limited history','LOYAL_REPEAT':'High repeat','CORE_80':'Core sales',
             'STALE':'No recent trips','CONCENTRATED':'Buyer concentration','LOYAL_GROUP':'Frequent buyers',
             'ESTABLISHED':'Established','MIXED':'Mixed evidence','REPEAT_RISK':'Repeat risk',
             'SIZE_UNKNOWN':'Unknown size','WEAK_ALTERNATIVE':'Few switches',
             'UNSTABLE_TAIL':'Prior screen failed','LOW_REACH_SWITCHING':'Low reach, switches'}
    pairs=','.join(f'"{code}","{label}"' for code,label in reasons.items())
    calc('Cases','Change reason','SWITCH([Rule],'+pairs+',[Rule])')
