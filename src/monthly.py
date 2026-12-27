"""Run one month (or all) end to end: load -> check -> detect -> explain -> draft memo. Usage: monthly.py DB OUT [YYYY-MM]"""
import sys,os,json,duckdb,pandas as pd,numpy as np
sys.path.insert(0,__file__.rsplit('/',1)[0]); import engine,auto_impact as AI
HERE=__file__.rsplit('/',1)[0]
L={'growth_stall':'New cards have stopped flowing','inactive_cleanup':'Unused cards closed','transfer':'Cards moved between banks','data_error':'Likely error or reporting change in the file','unclear':'Cause unclear'}
import re
def ind(t):
    """1,234,567 -> 12,34,567"""
    def f(m):
        d=m[0].replace(',',''); h,l=d[:-3],d[-3:]; g=[]
        while h: g.insert(0,h[-2:]); h=h[:-2]
        return ','.join(g+[l])
    return re.sub(r'\d{1,3}(?:,\d{3})+',f,t)
CASES={(c['bank'],c['month']):c for c in json.load(open(HERE+'/../evidence/cases.json',encoding='utf-8'))['cases']}
VERD={'clear':'Unusual, cause not proven','not proven':'Not proven','poor match':'Cannot tell'}
def size(r):
    """Study result -> what a reader sees. Only an outside event that fixes the date turns 'clear' into 'likely effect'."""
    if r['status']!='estimated': return dict(status=r['status'],why=r['why'])
    o=dict(status='estimated',start=r['start'],end=r['end'],months=r['months'],dated=r['dated'],banks=len(r['compared']))
    for k in('cards','spend'):
        x=r[k]; o[k]=dict(verdict='Likely effect' if x['verdict']=='clear' and r['dated'] else VERD[x['verdict']],gap_pct=x['gap_pct'],gap=x['gap'],range=x['range'],rank=x['rank'],n=x['n'],why=x['why'],weights=dict(list(x['weights'].items())[:4]),months=x['months'],actual=x['actual'],path=x['path'])
    return o
def lakh(x): return f'{x/1e5:,.1f} lakh'
def then(P,a,ev,al,t):
    """The same study with every later month hidden: all that a memo written that month could say."""
    if a['cause'] in('transfer','data_error'): return None
    r=AI.for_alert(P,a,ev,al,t); return dict(verdict=size(r)['cards']['verdict'],gap_pct=r['cards']['gap_pct'],start=r['start'],end=r['end'],months=r['months']) if r['status']=='estimated' else None
def month_run(db,P,al,ev,t):
    f=db['files'][db['files'].month==t].iloc[0]; iss=db['issues'][db['issues'].month==t]; C,S=P['cards'],P['spend_cr']; i=C.index.get_loc(t); tot,ts=C.sum(axis=1),S.sum(axis=1)
    has_total=not iss.check_name.eq('no_total').any(); mism=iss[iss.check_name=='total_mismatch']
    A=[]
    for a in al:
        if a['month']!=t: continue
        e=AI.match(a,ev); real=e is not None and e['type']=='real drop'
        A.append(dict(bank=a['bank'],cause=a['cause'],label='Sudden drop, real according to news reports' if real else ('Sudden drop, cause unclear' if (a.get('change') or 0)<0 else 'Sudden rise, cause unclear') if a['cause']=='unclear' else L[a['cause']],confidence=a['confidence'],evidence=[ind(e) for e in a['evidence']],change=round(100*float(a.get('change') or 0),2),context=dict(title=e['title'],url=e['url'],date=e['date'],type=e['type']) if e else None,found=CASES.get((a['bank'],t.strftime('%Y-%m'))),size=dict(status='not needed',why='The card count broke this month, so there is no unbroken path to compare with.') if real else size(AI.for_alert(P,a,ev,al)),known=then(P,a,ev,al,t)))
    order={'high':0,'medium':1,'low':2}; A.sort(key=lambda a:order[a['confidence']])
    add=(C.iloc[i]-C.iloc[i-1]).dropna(); bad={a['bank'] for a in A if a['cause']=='data_error' and not a['context']}; add=add.drop([b for b in bad if b in add])
    top=[dict(bank=b,add=float(v)) for b,v in add.sort_values(ascending=False).head(3).items()]
    facts=dict(month=t.strftime('%B %Y'),cards_total=round(tot.iloc[i]/1e5,1),cards_mom_pct=round((tot.iloc[i]/tot.iloc[i-1]-1)*100,2),cards_yoy_pct=round((tot.iloc[i]/tot.iloc[i-12]-1)*100,1),spend_cr=round(float(ts.iloc[i])),spend_mom_pct=round((ts.iloc[i]/ts.iloc[i-1]-1)*100,1),spend_yoy_pct=round((ts.iloc[i]/ts.iloc[i-12]-1)*100,1),top=top)
    x=f"In {facts['month']} India had {facts['cards_total']:,.1f} lakh credit cards, {facts['cards_mom_pct']:+.2f}% on the month and {facts['cards_yoy_pct']:+.1f}% on the year. Card spending was ₹{facts['spend_cr']:,} crore, {facts['spend_mom_pct']:+.1f}% on the month and {facts['spend_yoy_pct']:+.1f}% on the year."
    y=[f"{top[0]['bank']} added the most cards ({lakh(top[0]['add'])}), then {top[1]['bank']} ({lakh(top[1]['add'])})."]
    act={'growth_stall':'Find out whether issuance is restricted or the bank chose to slow down.','inactive_cleanup':'Do not read this as lost customers. Track spending, not card count.','transfer':'Compare the two banks as one before and after this month.','data_error':'Leave this figure out until RBI revises it.','unclear':'Needs a person: the data alone does not settle it.'}
    ty={'restriction':'Issuance is restricted by RBI. Rivals should look at its applicants first.','partial restriction':'Some of its new cards are reported to be restricted. Check how many before acting.','commercial':'A partner tie-up ended. Watch whether the bank replaces those cards itself.','real drop':'Treat the lower figure as real, not as an error.'}
    for a in A: a['action']=ty.get((a['context'] or {}).get('type')) or act[a['cause']]
    return dict(month=t.strftime('%Y-%m'),file=dict(id=int(f.file_id),columns=int(f['columns']),unit=f.unit,banks=int(f.banks),revised=bool(f.revised)),checks=dict(total='No total row in this file' if not has_total else ('Banks do not add up to the RBI total' if len(mism) else 'Banks add up to the RBI total'),total_ok=bool(has_total and not len(mism)),issues=[dict(bank=r.bank,check=r.check_name,detail=ind(r.detail)) for r in iss.itertuples()]),screened=int((C.iloc[i]>=engine.CFG['min_cards']).sum()),alerts=A,facts=facts,memo=[ind(x)]+y)
if __name__=='__main__':
    con=duckdb.connect(sys.argv[1],read_only=True); db={n:con.sql(f'select * from {n}').df() for n in('bank_month','files','issues')}; P=engine.panel(db['bank_month']); al=engine.run_all(P)
    ev=pd.read_csv(HERE+'/events.csv').to_dict('records'); T=[t for t in P['cards'].index if t>=pd.Timestamp('2018-03-01')]
    if len(sys.argv)>3: T=[pd.Timestamp(sys.argv[3]+'-01')]
    R=[month_run(db,P,al,ev,t) for t in T]; json.dump(R,open(sys.argv[2],'w',encoding='utf-8'),ensure_ascii=False,default=float); print(len(R),'months written')
    if len(R)==1: print(json.dumps(R[0],indent=1,ensure_ascii=False,default=float))
