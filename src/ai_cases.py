"""Blinded test cases for the AI. Names become letters, dates become numbers, every count and value in a case is multiplied by one hidden
factor so remembered figures do not help. Each case has three prompts: raw, clean, clean+checks."""
import sys,json,re,duckdb,numpy as np,pandas as pd
sys.path.insert(0,__file__.rsplit('/',1)[0]); import engine
from evaluate_plant import plant
con=duckdb.connect(sys.argv[1],read_only=True); d=con.sql('select * from bank_month where month<=\'2026-10-01\'').df(); files=con.sql('select * from files').df().set_index('month'); P=engine.panel(d); al=engine.run_all(P); rng=np.random.default_rng(11)
T=pd.Timestamp; dirty={(a['bank'],a['month']) for a in al}
real=[('HDFC Bank','2021-02','growth_stall'),('Kotak Mahindra Bank','2024-07','growth_stall'),('South Indian Bank','2024-08','growth_stall'),('HDFC Bank','2022-08','inactive_cleanup'),('Axis Bank','2022-08','inactive_cleanup'),('Axis Bank','2023-03','transfer'),('Citibank','2023-03','transfer'),('HSBC','2020-07','data_error'),('Punjab National Bank','2019-07','data_error')]
pl=[('ICICI Bank','2021-11','unit'),('Bank of Baroda','2023-06','digit'),('IndusInd Bank','2020-02','repeat'),('State Bank of India','2025-08','swap')]
quiet=[('State Bank of India','2023-10'),('ICICI Bank','2019-10'),('HDFC Bank','2025-05'),('IDFC First Bank','2024-10'),('Axis Bank','2021-10')]
for b,t in quiet: assert (b,T(t+'-01')) not in dirty,(b,t)
CAUSES=['growth_stall','inactive_cleanup','transfer','data_error','nothing_unusual']
DEF='''Causes:
- growth_stall: the bank used to add cards every month and has stopped for about 3 months while other banks keep growing.
- inactive_cleanup: a sudden one-month drop in cards while the bank's share of total spending holds up, because the closed cards were unused.
- transfer: a very large loss at one bank is matched by a similar gain at another bank in the same month.
- data_error: the latest figure cannot be right, for example it is many times too big or small, or it exactly repeats last month.
- nothing_unusual: the latest month is within this bank's normal range.'''
ASK='Reply with JSON only: {"cause": one of '+json.dumps(CAUSES)+', "change_pct": the one-month percentage change in Bank A\'s card count in the latest month, to 1 decimal, "confidence": "high"|"medium"|"low", "reason": one sentence}'
cases=[]
def make(b,ts,truth,src,q):
    t=T(ts+'-01'); C,S=q['cards'].loc[:t],q['spend_cr'].loc[:t]; k=float(rng.uniform(.6,1.6)); c=C.iloc[-15:]; s=S.iloc[-15:]
    peers=list(C.iloc[-2].drop(b).sort_values(ascending=False).index[:7]); 
    if truth=='transfer':
        o='Citibank' if b=='Axis Bank' else 'Axis Bank'
        if o not in peers: peers=peers[:6]+[o]
    rng.shuffle(peers); nm={x:'Bank '+'BCDEFGHI'[i] for i,x in enumerate(peers)}; nm[b]='Bank A'; n=len(c); lab=[f'M{i+1}' for i in range(n)]
    tot=s.sum(axis=1)
    raw=['Card statistics by bank as published. Months M1 (oldest) to M%d (latest). Value columns use the unit in the file for that month.'%n]
    for x in [b]+peers:
        rows=[]
        for i,m in enumerate(c.index if x==b else c.index[-4:]):
            u=files.loc[m,'unit']; f={'Rs million':10,'Rs lakh':100,"Rs '000":1e4}[u]; rows.append(f"{lab[list(c.index).index(m)]}: cards {c[x][m]*k:.0f}, value {s[x][m]*k*f:.0f} ({u})")
        raw.append(nm[x]+'\n'+'\n'.join(rows))
    clean=['Credit cards (lakh) and card spending (Rs crore) by bank. One row per month, M1 oldest, M%d latest. Same units throughout.'%n]
    for x in [b]+peers:
        ix=c.index if x==b else c.index[-4:]; clean.append(nm[x]+'\n'+'\n'.join(f"{lab[list(c.index).index(m)]}: cards {c[x][m]*k/1e5:.3f}, spend {s[x][m]*k:.1f}, share of all spending {100*s[x][m]/tot[m]:.2f}%" for m in ix))
    g=(c[b]/c[b].shift(1)-1)*100; h=g.iloc[1:-1]; h12=h.iloc[-12:]; pg=((c.iloc[-1]/c.iloc[-2]-1)*100)
    chk=['Checks already computed in code (trust these numbers):',f"- Bank A cards, latest month: {g.iloc[-1]:+.2f}%",f"- Bank A normal monthly change (median of prior months): {h12.median():+.2f}%, typical range {h12.min():+.2f}% to {h12.max():+.2f}%",f"- Bank A average change, last 3 months: {g.iloc[-3:].mean():+.2f}%; the 11 months before that: {h.iloc[:-2].mean():+.2f}%",
     f"- Bank A spending, latest month: {(s[b].iloc[-1]/s[b].iloc[-2]-1)*100:+.1f}%; median of the other banks: {np.median([(s[x].iloc[-1]/s[x].iloc[-2]-1)*100 for x in peers]):+.1f}%",f"- Bank A share of all spending: {100*s[b].iloc[-2]/tot.iloc[-2]:.2f}% to {100*s[b].iloc[-1]/tot.iloc[-1]:.2f}%",f"- Latest figures identical to the month before: {'yes' if c[b].iloc[-1]==c[b].iloc[-2] and s[b].iloc[-1]==s[b].iloc[-2] else 'no'}",
     '- Other banks, latest month card change: '+', '.join(f"{nm[x]} {pg[x]:+.1f}% ({(c[x].iloc[-1]-c[x].iloc[-2])*k/1e5:+.2f} lakh)" for x in peers),f"- Bank A card change in lakh: {(c[b].iloc[-1]-c[b].iloc[-2])*k/1e5:+.2f}"]
    q0='What best explains Bank A in the latest month?'
    cases.append(dict(id=len(cases)+1,truth=truth,source=src,answer=f"{b}, {t:%b %Y}",change=round(float(g.iloc[-1]),2),prompts=dict(raw='\n\n'.join(raw+[q0,ASK]),clean='\n\n'.join(clean+[DEF,q0,ASK]),checked='\n\n'.join(clean+['\n'.join(chk),DEF,q0,ASK]))))
for b,t,c in real: make(b,t,c,'real event',P)
for b,t,k in pl: make(b,t,'data_error',f'planted: {k}',plant(P,k,b,T(t+'-01'),rng))
for b,t in quiet: make(b,t,'nothing_unusual','quiet month',P)
json.dump(cases,open(sys.argv[2],'w',encoding='utf-8'),ensure_ascii=False); print(len(cases),[len(c['prompts']['checked']) for c in cases][:5]); print(cases[3]['prompts']['checked'][-2600:])
for c in cases:
    for v in c['prompts'].values():
        assert not re.search(r'HDFC|Kotak|Axis|Citi|HSBC|20[12]\d',v.replace('Rs','')) or re.search(r'\d{4}',v)
        assert not re.search(r'HDFC|Kotak|Axis|Citi|HSBC|ICICI|State Bank',v)
