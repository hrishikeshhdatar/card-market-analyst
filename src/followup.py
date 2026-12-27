"""Three months after an alert, does the data still agree with it? One fixed test per cause, written before any live month was scored."""
import pandas as pd
def check(P,a,wait=3):
    C,S=P['cards'],P['spend_cr']; b,t,c=a['bank'],a['month'],a['cause']; i=C.index.get_loc(t)
    if c=='unclear': return 'no test'
    if i+wait>=len(C): return 'too early'
    v,n=C[b].iloc[i],C[b].iloc[i+wait]; p=C[b].iloc[i-1]; tot=S.sum(axis=1); sh=lambda j:S[b].iloc[j]/tot.iloc[j]
    if c=='growth_stall': return 'held up' if n<=v*1.01 or n!=n else 'did not hold up'                     # still not growing
    if c=='inactive_cleanup': return 'held up' if sh(i+wait)>=sh(i-1)*(1+.5*(v/p-1)) else 'did not hold up'      # the bank's share of spending did not follow the cards down
    if c=='transfer': return 'held up' if n!=n or (n>=.85*v if v>p else n<=1.15*v) else 'did not hold up'             # the new level stayed
    if c=='data_error':                                                         # an error goes away again; a real change stays
        k=a.get('kind')
        if k=='stale': return 'held up' if C[b].iloc[i+1]!=v else 'did not hold up'
        prev=[C[b].iloc[j] for j in range(max(0,i-6),i)]; m=pd.Series(prev).median(); s=pd.Series([S[b].iloc[j] for j in range(max(0,i-6),i)]).median()
        return 'held up' if n==n and abs(n/m-1)<.4 and S[b].iloc[i+wait]>0 and abs(S[b].iloc[i+wait]/s-1)<.6 else 'did not hold up'
