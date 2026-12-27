"""The monthly analyst. Given data up to month t (never later), flag what is unusual, rank causes, say how sure it is.
Rules are fixed numbers in CFG; no month or bank name is hard-coded."""
import numpy as np,pandas as pd
CFG=dict(min_cards=3e5,      # ignore banks under 3 lakh cards
 step_min=.04,step_k=4,      # one-month card move: >4% and >4 robust deviations from the bank's own last 12 months
 err_ratio=3.,               # a count or spend that jumps 3x (or falls to a third) alone is treated as a data error
 transfer_drop=.5,transfer_lo=.4,transfer_hi=1.6, # card loss of 50%+, matched by another bank's gain in the same month
 stall_base=.008,stall_now=.002,stall_mkt=.005,# used to grow .8%+/month, now <=.2% for 3 months, market still growing
 spend_hold=.5)              # clean-up: spend share falls by less than half of the card loss
def panel(d):
    d=d.sort_values('month'); return {m:d.pivot(index='month',columns='bank',values=m) for m in('cards','spend_cr','debit_cards')}
def mad(x): return 1.4826*np.nanmedian(np.abs(x-np.nanmedian(x)))
def run_month(P,t,prior=()):
    """prior: alerts already raised, so a stall is reported once, not every month."""
    C,S=P['cards'].loc[:t],P['spend_cr'].loc[:t]; out=[]
    if len(C)<14: return out
    c1,c0,s1,s0=C.iloc[-1],C.iloc[-2],S.iloc[-1],S.iloc[-2]; G=C.pct_change(fill_method=None)
    big=[b for b in C if c0[b]>=CFG['min_cards'] or (c1[b]>=CFG['min_cards'] and c0[b]>0)]
    bigm=[b for b in big if c0[b]>=1e6]; tot=S.sum(axis=1); mkt_spend=np.nanmedian((s1/s0-1)[bigm]); mk3=np.nanmedian([G[b].iloc[-3:].mean() for b in bigm])
    err=set(); steps={}
    def add(b,cause,conf,ev,**k): out.append(dict(month=t,bank=b,cause=cause,confidence=conf,evidence=ev,**k))
    for b in big:
        if pd.isna(c1[b]): continue
        old=[a for a in prior if a['bank']==b and a['cause']=='data_error' and 0<(t.year-a['month'].year)*12+t.month-a['month'].month<=3]
        if old:                 # a wrong figure that goes back to its old level is a correction, not a second error
            j=C.index.get_loc(old[-1]['month'])-1; near=lambda M:M[b].iloc[j]>0 and abs(M[b].iloc[-1]/M[b].iloc[j]-1)<=.4
            if near(C) and near(S): err.add(b); continue
        g=c1[b]/c0[b]-1; rs=s1[b]/s0[b] if s0[b]>0 else np.nan; rel=(rs/(1+mkt_spend)) if rs==rs else np.nan
        h=G[b].iloc[-13:-1].dropna(); base=h.median() if len(h)>=6 else np.nan; band=max(CFG['step_min'],CFG['step_k']*mad(h.values)) if len(h)>=6 else np.inf
        if c1[b]==c0[b] and s1[b]==s0[b]: add(b,'data_error','high',['Cards and spend are identical to last month: looks like a repeated file'],kind='stale',change=g); err.add(b); continue
        hi=CFG['err_ratio']
        if rel==rel and (rel>=hi or rel<=1/hi) and abs(g)<.5: add(b,'data_error','high',[f'Spend moved {rs:,.2f}x in one month while cards moved {g:+.1%}'],kind='spend_jump',change=rs-1); err.add(b); continue
        if base==base and abs(g-base)>band and abs(g)>=CFG['step_min']*.75: steps[b]=(g,base,band,rs)
    gone=[b for b in C if pd.isna(c1[b]) and c0[b]>0]; goneN=sum(c0[b] for b in gone)
    if gone and goneN>=1e4:      # rows that vanish: a merger if one bank gains about as many cards, otherwise a missing row
        m=[(x,c1[x]-(0 if pd.isna(c0[x]) else c0[x])) for x in steps]; m=[z for z in m if CFG['transfer_lo']*goneN<=z[1]<=CFG['transfer_hi']*goneN]
        if m:
            x,gain=max(m,key=lambda z:z[1]); add(x,'transfer','high',[f"{', '.join(gone)} left the file with {goneN:,.0f} cards as {x} gained {gain:,.0f}"],partner=', '.join(gone),change=steps[x][0]); merged={x}
        else:
            merged=set()
            for b in gone:
                if c0[b]>=CFG['min_cards']: add(b,'data_error','high',[f'Row missing this month; had {c0[b]:,.0f} cards last month'],kind='missing'); err.add(b)
    else: merged=set()
    lost={b:c0[b]-c1[b] for b in steps if steps[b][0]<=-CFG['transfer_drop']}; done=set(merged)
    for b,l in lost.items():
        m=[(x,c1[x]-c0[x]) for x in steps if x!=b and CFG['transfer_lo']*l<=c1[x]-c0[x]<=CFG['transfer_hi']*l]
        if m:
            x,gain=max(m,key=lambda z:z[1]); done|={b,x}
            for who,ch in((b,steps[b][0]),(x,steps[x][0])): add(who,'transfer','high',[f'{b} lost {l:,.0f} cards in the same month {x} gained {gain:,.0f}'],partner=x if who==b else b,change=ch)
    drops=[b for b in steps if steps[b][0]<0 and b not in lost]; wide=len([b for b in drops if c0[b]>=1e6])
    for b,(g,base,band,rs) in steps.items():
        if b in done or b in err: continue
        hi=CFG['err_ratio']
        if (1+g>=hi or 1+g<=1/hi) and rs==rs and .5<rs<2: add(b,'data_error','high',[f'Cards moved {1+g:,.2f}x while spend moved {rs-1:+.1%}'],kind='cards_jump',change=g); err.add(b); continue
        ev=[f'Cards {g:+.1%} in a month; normal for this bank is {base:+.1%} (alert band {band:.1%})']
        if g<0:
            shr=(s1[b]/tot.iloc[-1])/(s0[b]/tot.iloc[-2])-1; ev.append(f'Share of all card spending went from {100*s0[b]/tot.iloc[-2]:.2f}% to {100*s1[b]/tot.iloc[-1]:.2f}%')
            if shr>CFG['spend_hold']*g:
                ev.append(f'{wide} large banks dropped in the same month' if wide>1 else 'No other large bank dropped')
                if wide>=2: add(b,'inactive_cleanup','high',ev,change=g)
                else: add(b,'unclear','low',ev+['Spending held up this month, but one bank alone is not enough to call it a clean-up'],change=g)   # tested: that call was no better than chance after 3 months
            else: add(b,'unclear','low',ev+['Spending fell with the cards, so a clean-up does not fit'],change=g)
        else: add(b,'unclear','low',ev+['A one-month jump with no matching loss elsewhere'],change=g)
    mo=lambda q:(t.year-q.year)*12+t.month-q.month
    for b in big:
        if b in err or b in done or pd.isna(c1[b]): continue
        now=G[b].iloc[-3:]; watch=[a for a in prior if a['bank']==b and a['cause']=='growth_stall' and mo(a['month'])<=12]
        if watch:                 # already on watch: escalate once, only after 3 straight months of decline
            if watch[-1]['confidence']!='high' and mo(watch[-1]['month'])>=3 and (now<0).all() and mk3>=CFG['stall_mkt']:
                add(b,'growth_stall','high',[f"On watch since {watch[0]['month']:%b %Y}",f'Cards fell in each of the last 3 months, {(1+now).prod()-1:+.1%} in total',f'Large banks still grow {mk3:+.1%} a month'],change=float(now.mean()))
            continue
        h=G[b].iloc[-15:-3].dropna()
        if b in steps or len(h)<10 or now.isna().any() or (now<=-CFG['step_min']).any(): continue   # a one-off step is not a stall
        base=h.clip(-CFG['step_min'],CFG['step_min']*2).mean()
        if base>=CFG['stall_base'] and now.mean()<=CFG['stall_now'] and mk3>=CFG['stall_mkt']:
            fall=(now<0).all(); add(b,'growth_stall','high' if fall else 'medium',[f'Grew {base:+.1%} a month over the prior year, now {now.mean():+.2%} for 3 months',f'Large banks still grow {mk3:+.1%} a month','Every one of the 3 months was a decline' if fall else 'Growth stopped without a clean fall, so this is a watch item'],change=float(now.mean()))
    return out
def run_all(P,start='2018-03-01'):
    al=[]
    for t in P['cards'].index:
        if t>=pd.Timestamp(start): al+=run_month(P,t,al)
    return al
