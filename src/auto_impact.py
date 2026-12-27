"""After an alert: size the change without a person choosing anything.
Same idea as impact.py (a weighted mix of other banks stands in for "no change"), but the start month and the comparison banks come from fixed rules.
  start      the month a public order took effect if one is in events.csv, otherwise the first month the detector saw the change
  compare    every bank with 3 lakh+ cards and complete data, minus banks with their own public event, merger or file error in the window
  refuse     if fewer than 8 banks are left, the match before the change is poor, or fewer than 3 months have passed
The alert picked the bank because it looked odd. So "more unusual than other banks" is not independent proof unless an outside order fixes the date."""
import sys,json,duckdb,numpy as np,pandas as pd
sys.path.insert(0,__file__.rsplit('/',1)[0] if '/' in __file__ else '.'); import engine
from scipy.optimize import nnls
HERE=__file__.rsplit('/',1)[0] if '/' in __file__ else '.'
R=dict(pre=18,post=10,min_post=3,min_donors=8,max_fit=3.0,min_cards=3e5,fake=6,fake_share=.5)
mth=lambda t,k:t+pd.DateOffset(months=k)
def fit(Y,X):
    """Non-negative weights that sum to 1 (a convex problem, so one exact solution, no random restarts)."""
    k=1e4; w,_=nnls(np.vstack([X,k*np.ones(X.shape[1])]),np.append(Y,k)); return w/w.sum()
def sc(M,b,D,a,s,z):
    """b against D: match on months a..s-1, compare on s..z. Everything is indexed to the last 6 months before s."""
    Z=M.loc[a:z,[b]+D]; pre=Z.loc[a:mth(s,-1)]; base=pre.tail(6).mean(); Z=Z/base*100; w=fit(Z.loc[pre.index,b].values,Z.loc[pre.index,D].values)
    syn=Z[D]@w; g=Z[b]-syn; e=np.sqrt((g.loc[pre.index]**2).mean()); po=g.loc[s:]
    return dict(w=w,syn=syn*base[b]/100,gap=g,rmspe=float(e),ratio=float(np.sqrt((po**2).mean())/max(e,.1)),end=float(po.iloc[-1]/syn.iloc[-1]*100))
def repair(P,al):
    """A flagged figure that goes back to its old level within 3 months was a file error, not a real change: fill it from the months on each side.
    If the new level stays, it is a real break and the bank stays blocked."""
    P={m:x.copy() for m,x in P.items()}; C,S=P['cards'],P['spend_cr']; fixed=set(); note=[]
    for x in al:
        b,t=x['bank'],x['month']; i=C.index.get_loc(t)
        if x['cause']!='data_error' or (b,t) in fixed or i==0: continue
        near=lambda M,j:M[b].iloc[j]>0 and abs(M[b].iloc[j]/M[b].iloc[i-1]-1)<=.4
        for k in(1,2,3):
            if i+k<len(C) and near(C,i+k) and near(S,i+k):
                for M in(C,S): M.iloc[i:i+k,M.columns.get_loc(b)]=np.nan; M[b]=np.exp(np.log(M[b].where(M[b]>0)).interpolate(limit_area='inside')).where(M[b].notna()|M.index.isin(M.index[i:i+k]))
                fixed|={(b,C.index[j]) for j in range(i,i+k+1)}; note.append(dict(bank=b,month=t.strftime('%Y-%m'),months=k)); break
    return P,[x for x in al if x['cause']!='data_error' or (x['bank'],x['month']) not in fixed],note
def blocked(ev,al,a,z,own=None):
    """Banks whose numbers were hit by something of their own between a and z -> why."""
    out={}
    for e in ev:
        if e['banks']!='*' and pd.Timestamp(e['date'])<=z+pd.offsets.MonthEnd(0) and pd.Timestamp(e['end'])>=a:
            for b in e['banks'].split('|'): out.setdefault(b,'had its own public event: '+e['title'])
    for x in al:
        if a<=x['month']<=z and x['cause'] in('transfer','data_error'): out.setdefault(x['bank'],'cards moved in a merger or sale' if x['cause']=='transfer' else 'has a likely file error in the window')
    if own: out.pop(own,None)
    return out
def study(P,b,start,ev,al,end=None,dated=False,last=None):
    """-> dict with a verdict for cards and for spending. `last` hides later months, so an old alert can be replayed as it looked then."""
    C=P['cards']; T=C.index[-1] if last is None else last; a=mth(start,-R['pre']); z=min(mth(start,R['post']-1),T); 
    if end is not None: z=min(z,max(end,mth(start,R['min_post']-1)))
    n=len(C.loc[start:z]); r=dict(bank=b,start=start.strftime('%Y-%m'),end=z.strftime('%Y-%m'),months=n,dated=bool(dated))
    no=lambda why:{**r,'status':'no estimate','why':why}
    if n<R['min_post']: return no(f'Only {n} month{"s" if n!=1 else ""} of data since the change. The study needs {R["min_post"]}.')
    if a<C.index[0]: return no('Not enough history before the change.')
    B=blocked(ev,al,a,mth(start,-1)); own=[x for x in al if x['bank']==b and x['cause'] in('transfer','data_error') and a<=x['month']<=z]
    if own: return no(f"{b}'s own history has a merger or a likely file error in the window, so there is no clean path to compare with.")
    B=blocked(ev,al,a,z,b); ok=[]; W=C.loc[a:z]
    for x in C:
        if x==b or W[x].isna().any() or (P['spend_cr'].loc[a:z,x].fillna(0)<=0).any() or W[x].loc[:mth(start,-1)].min()<R['min_cards']: continue
        if x not in B: ok.append(x)
    r.update(compared=ok,left_out={x:w for x,w in B.items() if x in C and x!=b and (W[x].iloc[0] if W[x].iloc[0]==W[x].iloc[0] else 0)>=R['min_cards']})
    if W[b].isna().any() or W[b].iloc[0]<=0: return no(f'{b} has missing months in the window.')
    if len(ok)<R['min_donors']: return no(f'Only {len(ok)} clean comparison banks. The study needs {R["min_donors"]}.')
    r['status']='estimated'
    for m,key in(('cards','cards'),('spend_cr','spend')):
        M=P[m]; q=sc(M,b,ok,a,start,z); act=M[b].loc[a:z]; plc={x:sc(M,x,[y for y in ok if y!=x],a,start,z) for x in ok}
        # only banks that could be matched about as well count as a fair comparison
        rank=1+sum(p['ratio']>=q['ratio'] for p in plc.values()); N=len(plc)+1
        loo=[sc(M,b,[y for y in ok if y!=x],a,start,z)['end'] for x,wt in zip(ok,q['w']) if wt>.02]; rng=[min(loo+[q['end']]),max(loo+[q['end']])]
        f=sc(M.loc[:mth(start,-1)],b,ok,a,mth(start,-R['fake']),mth(start,-1))['end']
        why=[]
        if q['rmspe']>R['max_fit']: v='poor match'; why.append(f"The mix misses {b}'s own past by {q['rmspe']:.1f}% on average, so its future is not trustworthy")
        else:
            if rank>1: why.append(f'{rank-1} of the other {N-1} banks look at least as unusual')
            if rng[0]*rng[1]<=0: why.append('The direction flips when one comparison bank is removed')
            if abs(f)>R['fake_share']*abs(q['end']): why.append(f"A pretend start six months earlier already shows {f:+.1f}%")
            v='clear' if not why else 'not proven'
        r[key]=dict(verdict=v,why=why,gap_pct=round(q['end'],1),gap=round(float(act.iloc[-1]-q['syn'].iloc[-1]),1),range=[round(x,1) for x in rng],rank=rank,n=N,above=[x for x,p in plc.items() if p['ratio']>=q['ratio']],fake=round(f,1),fit=round(q['rmspe'],2),weights={x:round(float(w),2) for x,w in sorted(zip(ok,q['w']),key=lambda k:-k[1]) if w>.02},
            months=[t.strftime('%Y-%m') for t in act.index],actual=[round(float(x)/(1e5 if m=='cards' else 1),2) for x in act],path=[round(float(x)/(1e5 if m=='cards' else 1),2) for x in q['syn']])
    return r
def match(a,ev):
    """The public event that fits this alert, if any (same rule as the memo)."""
    t=a['month']; m=[e for e in ev if e['pattern']==a['cause'] and pd.Timestamp(e['date'])<=t+pd.offsets.MonthEnd(0) and t<=pd.Timestamp(e['end'])+pd.offsets.MonthEnd(0) and (e['banks']=='*' or a['bank'] in e['banks'].split('|'))]
    if a['cause']=='growth_stall': m=[e for e in m if pd.Timestamp(e['date'])<t]
    return m[0] if m else None
def begin(a,al,e):
    """First month to measure from."""
    if e is not None and e['banks']!='*':
        d=pd.Timestamp(e['date']); f=d.to_period('M').to_timestamp(); return (f if d.day<=10 else mth(f,1)),pd.Timestamp(e['end']).to_period('M').to_timestamp(),True
    if a['cause']!='growth_stall': return a['month'],None,False
    w=[x for x in al if x['bank']==a['bank'] and x['cause']=='growth_stall' and 0<=(a['month'].year-x['month'].year)*12+a['month'].month-x['month'].month<=12]; return mth(min(x['month'] for x in w),-2),None,False
def for_alert(P,a,ev,al,last=None):
    if a['cause'] in('transfer','data_error'): return dict(bank=a['bank'],status='not needed',why='Cards moved to another bank, so there is nothing to estimate.' if a['cause']=='transfer' else 'A wrong figure has no impact to measure. Fix the file first.')
    e=match(a,ev); s,end,d=begin(a,al,e); al=[x for x in al if last is None or x['month']<=last]; Q,al,_=repair({m:(x if last is None else x.loc[:last]) for m,x in P.items()},al); return study(Q,a['bank'],s,ev,al,end,d,last)
def load(db):
    con=duckdb.connect(db,read_only=True); d=con.sql('select month,bank,cards,spend_cr,debit_cards from bank_month').df(); P=engine.panel(d); return P,engine.run_all(P),pd.read_csv(HERE+'/events.csv').to_dict('records')
if __name__=='__main__':
    P,al,ev=load(sys.argv[1])
    for a in al:
        if a['cause'] in('transfer','data_error'): continue
        r=for_alert(P,a,ev,al); s=lambda k:f"{r[k]['verdict']} {r[k]['gap_pct']:+.1f}% {r[k]['range']} rank {r[k]['rank']}/{r[k]['n']} fake {r[k]['fake']:+.1f} fit {r[k]['fit']}" if k in r else ''
        print(f"{a['month']:%Y-%m}",a['bank'],a['cause'],a['confidence'],'|',r.get('start'),r.get('end'),'dated' if r.get('dated') else '','|',r['status'],r.get('why',''),'|',s('cards'),'|',s('spend'))
