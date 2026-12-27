"""Does the answer survive other reasonable choices? Also: who gained share."""
import sys,json,itertools,io,contextlib
sys.path.insert(0,__file__.rsplit('/',1)[0])
import duckdb,numpy as np,pandas as pd
DB,IMP,OUT=sys.argv[1:4]
sys.argv=['impact.py',DB,OUT+'.tmp']
with contextlib.redirect_stdout(io.StringIO()): import impact as I
P=I.P; out={}
for k,e in I.EV.items():
    y0=pd.Timestamp(e['pre'][0]); starts=[e['pre'][0]]+[str((y0+pd.DateOffset(months=m)).date()) for m in(3,6)]
    pools={'main':e['donors'],'large banks only':[b for b in e['donors'] if I.P['cards'][b].loc[e['pre'][1]]>=2e6],'no single biggest donor':None}
    for m,M in P.items():
        rows=[]
        for s,(pn,pool) in itertools.product(starts,pools.items()):
            if pool is None:
                r=I.sc(M,e['bank'],e['donors'],(s,e['pre'][1]),e['post'],e['show']); top=e['donors'][int(np.argmax(r['w']))]; pool=[b for b in e['donors'] if b!=top]
            r=I.sc(M,e['bank'],pool,(s,e['pre'][1]),e['post'],e['show']); T=e['post'][1]
            rows.append(dict(start=s[:7],pool=pn,end=float(r['end']/r['syn'].loc[T]*100),mean=float((r['gap'].loc[e['post'][0]:T].sum()/r['syn'].loc[e['post'][0]:T].sum())*100),fit=float(r['rmspe'])))
        out[f'{k}_{m}']=rows; print(k,m,'end',round(min(r['end'] for r in rows),1),round(max(r['end'] for r in rows),1),'mean',round(min(r['mean'] for r in rows),1),round(max(r['mean'] for r in rows),1),[round(r['fit'],1) for r in rows])
C,S=P['cards'],P['spend_cr']; sh=lambda X:X.div(X.sum(axis=1),axis=0)*100
gain=[]
for k,(a,b) in dict(kotak=('2024-04-01','2025-02-01'),hdfc=('2020-11-01','2021-08-01')).items():
    n=(pd.Timestamp(b).year-pd.Timestamp(a).year)*12+pd.Timestamp(b).month-pd.Timestamp(a).month; p=pd.Timestamp(a)-pd.DateOffset(months=n)
    X=sh(C); d=(X.loc[b]-X.loc[a]); q=(X.loc[a]-X.loc[p]); roll=lambda Y,t:Y.loc[pd.Timestamp(t)-pd.DateOffset(months=2):t].sum()
    SS=lambda t:roll(S,t)/roll(S,t).sum()*100
    g=pd.DataFrame(dict(cards_pp=d,cards_pp_before=q,cards_add=C.loc[b]-C.loc[a],spend_pp=SS(b)-SS(a),spend_pp_before=SS(a)-SS(p))).dropna().sort_values('cards_pp',ascending=False)
    print(k,'\n',g.round(2).head(7),'\n',g.round(2).tail(4))
    gain+=[dict(event=k,bank=i,**r) for i,r in g.to_dict('index').items() if C.loc[a,i]>=3e5]
json.dump(dict(spec=out,gain=gain),open(OUT,'w'),default=float)
K='Kotak Mahindra Bank'; print('June 2024 step',C[K]['2024-05-01']-C[K]['2024-06-01'],'per card spend',S[K]['2024-04-01']*1e7/C[K]['2024-04-01'],S[K]['2025-02-01']*1e7/C[K]['2025-02-01'])
import os; os.remove(OUT+'.tmp')
