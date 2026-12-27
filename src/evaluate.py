"""How good is the detector? (1) documented events, (2) planted errors, (3) alert load. Same rules everywhere."""
import sys,json,duckdb,numpy as np,pandas as pd,collections
sys.path.insert(0,__file__.rsplit('/',1)[0]); import engine
from evaluate_plant import plant
DB,OUT=sys.argv[1],sys.argv[2]
con=duckdb.connect(DB,read_only=True); d=con.sql('select * from bank_month where month<=\'2026-10-01\'').df(); P=engine.panel(d); al=engine.run_all(P)
T=pd.Timestamp
EV=[ # what happened, bank, date, pattern a correct analyst should name, first/last month it may be caught, used while writing the rules?
('RBI bars HDFC Bank from new cards','HDFC Bank','2020-12-02','growth_stall','2021-01','2021-08',1),
('HDFC Bank closes unused cards under the RBI inactivity rule','HDFC Bank','2022-07-01','inactive_cleanup','2022-07','2022-09',1),
('Citibank hands its cards to Axis Bank','Citibank','2023-03-01','transfer','2023-03','2023-03',1),
('RBI bars Kotak Mahindra Bank from new cards','Kotak Mahindra Bank','2024-04-24','growth_stall','2024-05','2025-02',1),
('Axis Bank closes unused cards under the RBI inactivity rule','Axis Bank','2022-07-01','inactive_cleanup','2022-07','2022-09',0),
('Vijaya Bank and Dena Bank merge into Bank of Baroda','Bank of Baroda','2019-04-01','transfer','2019-04','2019-04',0),
('Andhra Bank and Corporation Bank merge into Union Bank','Union Bank of India','2020-04-01','transfer','2020-04','2020-04',0),
('RBI stops South Indian Bank co-branded cards','South Indian Bank','2024-03-12','growth_stall','2024-04','2025-02',0),
('RBI stops Federal Bank co-branded cards','Federal Bank','2024-03-12','growth_stall','2024-04','2025-02',0),
('RBI bars American Express from new customers','American Express','2021-05-01','growth_stall','2021-06','2022-08',0),
('Mastercard stop hits RBL Bank','RBL Bank','2021-07-22','growth_stall','2021-08','2022-06',0),
('Mastercard stop hits Yes Bank','Yes Bank','2021-07-22','growth_stall','2021-08','2022-06',0),
('Mastercard stop hits Citibank','Citibank','2021-07-22','growth_stall','2021-08','2022-06',0)]
events=[]
for n,b,dt,cause,a,z,dev in EV:
    hit=[x for x in al if x['bank']==b and T(a+'-01')<=x['month']<=T(z+'-01') and x['cause']==cause and x['confidence']=='high']
    s=P['cards'][b]; t0=T(dt).to_period('M').to_timestamp(); b4=(s[t0-pd.DateOffset(months=1)]/s[t0-pd.DateOffset(months=7)])**(1/6)-1; e=min(t0+pd.DateOffset(months=5),s.index[-1]); af=(s[e]/s[t0-pd.DateOffset(months=1)])**(1/6)-1
    events.append(dict(event=n,bank=b,date=dt,pattern=cause,caught=bool(hit),month=hit[0]['month'].strftime('%Y-%m') if hit else None,used_for_rules=bool(dev),growth_before=round(b4*100,2),growth_after=round(af*100,2)))
rng=np.random.default_rng(7); C=P['cards']; dirty={(a['bank'],a['month']) for a in al}
pool=[(b,t) for t in C.index[14:] for b in C if C[b].shift(1)[t]>=3e5 and C[b][t]>=3e5 and (b,t) not in dirty and P['debit_cards'][b][t]>0 and max(P['debit_cards'][b][t]/C[b][t],C[b][t]/P['debit_cards'][b][t])>1.5]
planted=[]; N=100
for kind in('unit','digit','swap','repeat','missing','typo'):
    for j in rng.choice(len(pool),N,replace=False):
        b,t=pool[j]; q=plant(P,kind,b,t,rng); r=[a for a in engine.run_month(q,t,[a for a in al if a['month']<t]) if a['bank']==b or b in str(a.get('partner'))]
        planted.append(dict(kind=kind,bank=b,month=t.strftime('%Y-%m'),flagged=bool(r),named=any(a['cause']=='data_error' for a in r),size=float(q['cards'].loc[t,b]/C.loc[t,b]-1) if q['cards'].loc[t,b]==q['cards'].loc[t,b] else None))
pl=pd.DataFrame(planted); summ=pl.groupby('kind',sort=False)[['flagged','named']].sum().reset_index().assign(n=N)
big=pl[(pl.kind=='typo')&(pl['size'].abs()>=.05)]; 
mon=sum(int((C.loc[t]>=3e5).sum()) for t in C.index if t>=T('2018-03-01')); months=int((C.index>=T('2018-03-01')).sum())
cnt=collections.Counter((a['cause'],a['confidence']) for a in al)
# what a naive rule would do: "a card count that falls means customers are leaving"
naive=[(b,t) for t in C.index[14:] for b in C if C[b].shift(1)[t]>=3e5 and C[b][t]/C[b].shift(1)[t]-1<=-.01]
res=dict(events=events,planted=summ.to_dict('records'),typo_big=dict(n=len(big),flagged=int(big.flagged.sum())),bank_months=mon,months=months,alerts=len(al),high=sum(a['confidence']=='high' for a in al),by=[dict(cause=k[0],confidence=k[1],n=v) for k,v in cnt.items()],naive=len(naive),
 log=[dict(month=a['month'].strftime('%Y-%m'),bank=a['bank'],cause=a['cause'],confidence=a['confidence'],evidence=a['evidence'],change=float(a.get('change') or 0),kind=a.get('kind')) for a in al])
json.dump(res,open(OUT,'w'),default=lambda x:x.item() if hasattr(x,'item') else str(x))
for e in events: print(e)
print(summ); print(res['typo_big'],mon,months,len(al),res['high'],cnt,len(naive))
