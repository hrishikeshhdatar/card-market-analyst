"""Live scorecard: what the detector said, written down before anyone knew if it was right.
  python3 src/scorecard.py out/cards.duckdb          add every new month, then re-test alerts that are 3 months old
Rows are only ever added; a verdict is filled in once. If the detector's rules change, new rows carry the new rule version, so old and new are never mixed."""
import sys,os,csv,json,hashlib,datetime,pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); import auto_impact as A,followup as F
LOG=os.environ.get('CMA_LOG',os.path.join(HERE,'..','log')); FIRST=pd.Timestamp('2026-11-01'); COL='logged,month,bank,cause,confidence,change_pct,rules,result,checked'.split(',')
def rules(): return hashlib.sha256((open(HERE+'/engine.py','rb').read()+open(HERE+'/followup.py','rb').read()).replace(b'\r\n',b'\n')).hexdigest()[:10]
def main(db,today=None):
    today=today or datetime.date.today().isoformat(); os.makedirs(LOG,exist_ok=True); fr=LOG+'/rules.json'; v=rules()
    R=json.load(open(fr)) if os.path.exists(fr) else []
    if not R or R[-1]['rules']!=v: R.append(dict(rules=v,since=today)); json.dump(R,open(fr,'w'),indent=1)
    p=LOG+'/scorecard.csv'; rows=list(csv.DictReader(open(p,encoding='utf-8'))) if os.path.exists(p) else []; done={r['month'] for r in rows}
    P,al,_=A.load(db); by={(a['bank'],a['month'].strftime('%Y-%m'),a['cause']):a for a in al}
    for t in P['cards'].index:
        m=t.strftime('%Y-%m')
        if t<FIRST or m in done: continue
        X=[a for a in al if a['month']==t]
        for a in X: rows.append(dict(zip(COL,(today,m,a['bank'],a['cause'],a['confidence'],round(100*float(a.get('change') or 0),1),v,'','')))) 
        if not X: rows.append(dict(zip(COL,(today,m,'none','no alert','','',v,'no test',today))))
    for r in rows:
        if r['result']: continue
        a=by.get((r['bank'],r['month'],r['cause']))
        if a is None: r['result'],r['checked']='alert gone after RBI revised the data',today; continue
        x=F.check(P,a)
        if x!='too early': r['result'],r['checked']=x,today
    with open(p+'.tmp','w',newline='',encoding='utf-8') as f: w=csv.DictWriter(f,COL); w.writeheader(); w.writerows(rows)
    os.replace(p+'.tmp',p); return R,rows
if __name__=='__main__': R,rows=main(sys.argv[1]); print('rules',R[-1]['rules'],'since',R[-1]['since'],'|',len(rows),'rows logged')
