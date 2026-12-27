"""Plant one error in a copy of the data."""
import numpy as np
def plant(P,kind,b,t,rng):
    q={m:x.copy() for m,x in P.items()}; i=q['cards'].index.get_loc(t); C,S,D=q['cards'],q['spend_cr'],q['debit_cards']
    if kind=='unit': S.loc[t,b]*=rng.choice([100,.01,10,.1])
    if kind=='digit': C.loc[t,b]*=rng.choice([10,.1])
    if kind=='swap': C.loc[t,b],D.loc[t,b]=D.loc[t,b],C.loc[t,b]
    if kind=='repeat': C.loc[t,b]=C.iloc[i-1][b]; S.loc[t,b]=S.iloc[i-1][b]
    if kind=='missing': C.loc[t,b]=S.loc[t,b]=np.nan
    if kind=='typo':   # one digit of the card count typed wrong, any position
        s=list(str(int(C.loc[t,b]))); k=rng.integers(len(s)); s[k]=str(rng.choice([x for x in range(1 if k==0 else 0,10) if str(x)!=s[k]])); C.loc[t,b]=float(''.join(s))
    return q
