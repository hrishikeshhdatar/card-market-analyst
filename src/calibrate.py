"""Two questions the detector cannot answer about itself, on data up to October 2026.
1. How often does the automatic study say "clear" when nothing is known to have happened?   2. Do alerts still look right three months later?"""
import sys,json; sys.path.insert(0,__file__.rsplit('/',1)[0]); import auto_impact as A,pandas as pd,followup as F
END=pd.Timestamp('2026-10-01')
def cut(P,al): return {m:x.loc[:END] for m,x in P.items()},[a for a in al if a['month']<=END]
if __name__=='__main__':
    # Slow (about 90 seconds) and its window never changes, so it only runs again when the rules, the events or the past data change.
    import hashlib,os; H=os.path.dirname(os.path.abspath(__file__)); D=H+'/../raw/'
    key=hashlib.sha256(b''.join(open(x,'rb').read().replace(b'\r\n',b'\n') for x in [H+'/'+f for f in('auto_impact.py','engine.py','followup.py','calibrate.py','events.csv','build_db.py')]+[D+f for f in sorted(os.listdir(D)) if f.endswith('.md') and int(f[:-3])<=188])).hexdigest()[:16]
    if os.path.exists(sys.argv[2]) and json.load(open(sys.argv[2])).get('key')==key: print('calibration is up to date'); sys.exit()
    P,al,ev=A.load(sys.argv[1]); P,al=cut(P,al); ev=[e for e in ev if pd.Timestamp(e['date'])<=END]; Q,a2,_=A.repair(P,al); C=Q['cards']; res=[]
    for t in C.index[A.R['pre']::3]:
        if A.mth(t,A.R['post']-1)>END: break
        for b in C:
            if not C.loc[t,b]>=3e5 or b in A.blocked(ev,a2,A.mth(t,-A.R['pre']),A.mth(t,A.R['post']-1)): continue
            r=A.study(Q,b,t,ev,a2)
            if r['status']=='estimated': res.append((b,t,r['cards']['verdict'],r['cards']['gap_pct'],r['spend']['verdict'],r['spend']['gap_pct']))
    d=pd.DataFrame(res,columns='bank t cards cg spend sg'.split()); out={'key':key}
    for k,g in(('cards','cg'),('spend','sg')):
        x=d[d[k].isin(['clear','not proven'])]; out[k]=dict(tested=len(x),clear=int((x[k]=='clear').sum()),clear_drop=int(((x[k]=='clear')&(x[g]<0)).sum()),refused=int((d[k]=='poor match').sum()))
    # power: take a quiet bank-date, remove a known share of its cards bit by bit over ten months, and see whether the study notices
    import numpy as np; rng=np.random.default_rng(5); quiet=d[d.cards=='not proven'].sample(40,random_state=5); out['power']=[]
    for loss in(.05,.10,.20,.30):
        hit=[]; est=[]
        for x in quiet.itertuples():
            M={m:y.copy() for m,y in Q.items()}; w=M['cards'].loc[x.t:A.mth(x.t,9)].index; M['cards'].loc[w,x.bank]*=1-loss*np.linspace(1/len(w),1,len(w)); r=A.study(M,x.bank,x.t,ev,a2); hit.append(r['cards']['verdict']=='clear'); est.append(abs(r['cards']['gap_pct']+100*loss))
        out['power'].append(dict(loss=round(100*loss),n=len(hit),clear=int(sum(hit)),off_by=round(float(np.median(est)),1)))
    K='Kotak Mahindra Bank'; T=pd.Timestamp; e=next(x for x in ev if x['banks']==K); a=next(x for x in al if x['bank']==K and x['cause']=='growth_stall' and x['confidence']=='high')
    keep=lambda r:{k:{i:r[k].get(i) for i in('verdict','gap_pct','gap','range','rank','n','fake','fit','why')} for k in('cards','spend') if k in r}
    h=next(x for x in al if x['bank']=='HDFC Bank' and x['cause']=='growth_stall')
    no_rbl=[x for x in ev if 'RBL Bank|DBS' not in x['banks']]
    out['auto']=dict(kotak=keep(A.for_alert(P,a,ev,al)),hdfc=keep(A.for_alert(P,h,ev,al)),kotak_with_rbl=keep(A.for_alert(P,a,no_rbl,al)))
    f=[dict(month=a['month'].strftime('%Y-%m'),bank=a['bank'],cause=a['cause'],result=F.check(P,a)) for a in al]; out['follow']=[dict(cause=c,held=sum(x['cause']==c and x['result']=='held up' for x in f),failed=sum(x['cause']==c and x['result']=='did not hold up' for x in f)) for c in('growth_stall','inactive_cleanup','transfer','data_error')]
    out['follow_none']=sum(x['result'] in('no test','too early') for x in f); out['follow_log']=f
    # an ordinary bank-month passes the same tests this often, so an alert has to beat this to mean anything
    C,S=P['cards'],P['spend_cr']; tot=S.sum(axis=1); n=st=cl=0
    for i in range(14,len(C)-3):
        for b in C:
            if C[b].iloc[i-1]>=3e5 and C[b].iloc[i]>0 and C[b].iloc[i+3]>0 and S[b].iloc[i-1]>0: n+=1; st+=C[b].iloc[i+3]<=C[b].iloc[i]*1.01; cl+=S[b].iloc[i+3]/tot.iloc[i+3]>=S[b].iloc[i-1]/tot.iloc[i-1]*.975
    out['follow_base']=dict(growth_stall=round(100*st/n),inactive_cleanup=round(100*cl/n),n=n)
    json.dump(out,open(sys.argv[2],'w'),default=float); print(out['cards'],out['spend']); print(json.dumps(out['auto'],indent=1)); print(out['follow'],out['follow_none'],out['power'])
