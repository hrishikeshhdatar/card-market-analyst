"""Synthetic control for the two issuance bans. Outcome is indexed to the last 6 pre-ban months, donors get
non-negative weights summing to 1 (no extrapolation). Reports placebos, leave-one-out and donor choices."""
import duckdb,numpy as np,pandas as pd,json,sys
from scipy.optimize import minimize
DB,OUT=sys.argv[1],sys.argv[2]
con=duckdb.connect(DB,read_only=True); d=con.sql('select month,bank,cards,spend_cr from bank_month').df()
P={m:d.pivot(index='month',columns='bank',values=m) for m in('cards','spend_cr')}
EV=dict(
 kotak=dict(bank='Kotak Mahindra Bank',pre=('2022-10-01','2024-04-01'),post=('2024-05-01','2025-02-01'),show='2025-10-01',
  donors=['HDFC Bank','State Bank of India','ICICI Bank','IndusInd Bank','IDFC First Bank','Bank of Baroda','AU Small Finance Bank','Yes Bank','American Express','Standard Chartered','HSBC','Canara Bank'],
  excluded={'Axis Bank':'Absorbed Citibank in March 2023','Citibank':'Sold its cards to Axis in March 2023','Federal Bank':'Its own co-branded card stop from March 2024','South Indian Bank':'Its own co-branded card stop from March 2024','RBL Bank':'Card base shrinking for its own reasons in the same window','SBM Bank':'Large breaks in its reported card count'}),
 hdfc=dict(bank='HDFC Bank',pre=('2019-08-01','2020-11-01'),post=('2020-12-01','2021-08-01'),show='2022-07-01',
  donors=['State Bank of India','ICICI Bank','Axis Bank','IndusInd Bank','Kotak Mahindra Bank','Standard Chartered','HSBC','Bank of Baroda','Canara Bank'],
  excluded={'American Express':'Barred from new customers from May 2021','RBL Bank':'Hit by the Mastercard stop from July 2021','Yes Bank':'Hit by the Mastercard stop from July 2021','Citibank':'Hit by the Mastercard stop from July 2021'}))
def fit(Y,X):
    n=X.shape[1]; f=lambda w:((Y-X@w)**2).sum(); g=lambda w:-2*X.T@(Y-X@w)
    best=None
    for s in range(4):
        w0=np.ones(n)/n if s==0 else np.random.default_rng(s).dirichlet(np.ones(n))
        r=minimize(f,w0,jac=g,bounds=[(0,1)]*n,constraints=dict(type='eq',fun=lambda w:w.sum()-1,jac=lambda w:np.ones(n)),method='SLSQP',options=dict(maxiter=800,ftol=1e-13))
        if best is None or r.fun<best.fun: best=r
    return best.x
def sc(M,bank,donors,pre,post,show):
    Z=M.loc[pre[0]:show,[bank]+donors]; base=Z.loc[pre[0]:pre[1]].tail(6).mean(); Z=Z/base*100
    a=Z.loc[pre[0]:pre[1]]; w=fit(a[bank].values,a[donors].values)
    syn=Z[donors]@w; gap=Z[bank]-syn; po=gap.loc[post[0]:post[1]]
    rm=np.sqrt((gap.loc[pre[0]:pre[1]]**2).mean()); return dict(Z=Z,syn=syn,gap=gap,w=w,base=base[bank],rmspe=rm,ratio=np.sqrt((po**2).mean())/rm,end=po.iloc[-1],mean=po.mean())
res={}
for k,e in EV.items():
    for m,M in P.items():
        r=sc(M,e['bank'],e['donors'],e['pre'],e['post'],e['show']); u=r['base']/100
        act=M[e['bank']].loc[e['pre'][0]:e['show']]; syn=r['syn']*u
        T=e['post'][1]; post=slice(*e['post'])
        plc={}
        for b in e['donors']:
            o=[x for x in e['donors'] if x!=b]; q=sc(M,b,o,e['pre'],e['post'],e['show']); plc[b]=dict(ratio=q['ratio'],end=q['end']/q['syn'].loc[T]*100,rmspe=q['rmspe'],gap=(q['gap']/q['syn']*100).round(3).tolist())
        loo={b:float((act.loc[T]/((s:=sc(M,e['bank'],[x for x in e['donors'] if x!=b],e['pre'],e['post'],e['show']))['syn']*s['base']/100).loc[T]-1)*100) for b,wt in zip(e['donors'],r['w']) if wt>.01}
        rank=1+sum(p['ratio']>=r['ratio'] for p in plc.values()); N=len(plc)+1
        endrank=1+sum(p['end']<=(act.loc[T]/syn.loc[T]-1)*100 for p in plc.values())
        # placebo in time: pretend the ban began 6 months early, use only data before the real ban
        pr=M.loc[e['pre'][0]:e['pre'][1]].index; fake=pr[-6]; ft=sc(M,e['bank'],e['donors'],(e['pre'][0],str(pr[-7].date())),(str(fake.date()),str(pr[-1].date())),str(pr[-1].date()))
        res[f'{k}_{m}']=dict(bank=e['bank'],months=[x.strftime('%Y-%m') for x in act.index],actual=act.round(3).tolist(),synthetic=syn.round(3).tolist(),pre_end=e['pre'][1][:7],post_start=e['post'][0][:7],post_end=T[:7],
          gap_end=float(act.loc[T]-syn.loc[T]),gap_end_pct=float((act.loc[T]/syn.loc[T]-1)*100),gap_sum=float((act.loc[post]-syn.loc[post]).sum()),gap_mean=float((act.loc[post]-syn.loc[post]).mean()),gap_mean_pct=float((act.loc[post].sum()/syn.loc[post].sum()-1)*100),
          fit_error=float(r['rmspe']),weights={b:round(float(x),3) for b,x in zip(e['donors'],r['w']) if x>.005},rank=rank,endrank=endrank,n=N,p=rank/N,placebos=plc,ratio=float(r['ratio']),loo=loo,fake_end_pct=float(ft['gap'].iloc[-1]/ft['syn'].iloc[-1]*100),excluded=e['excluded'],donors=e['donors'])
        q=res[f'{k}_{m}']; print(f"{k} {m}: end {q['gap_end']:,.0f} ({q['gap_end_pct']:.1f}%) mean {q['gap_mean']:,.0f} ({q['gap_mean_pct']:.1f}%) sum {q['gap_sum']:,.0f} fit±{q['fit_error']:.2f} ratio {q['ratio']:.1f} rank {rank}/{N} endrank {endrank} fake {q['fake_end_pct']:.1f}%\n   w {q['weights']}\n   loo { {a:round(b,1) for a,b in loo.items()} }\n   plac { {a:(round(b['end'],1),round(b['ratio'],1),round(b['rmspe'],1)) for a,b in plc.items()} }")
json.dump(res,open(OUT,'w'),default=float)
