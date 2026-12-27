"""Get the next RBI month, check it, and add it only if it looks right.
  python3 src/update.py            look for the next month (exit 0 = added, 3 = not published yet, 2 = held for a person, 1 = could not reach RBI)
  python3 src/update.py --accept 189   a person has looked at held/189.md and says it is fine
  python3 src/update.py --history  how often would these gates have stopped a real past month?
Reads rbi.org.in directly. If that is blocked and FIRECRAWL_API_KEY is set, it goes through Firecrawl instead."""
import sys,os,re,json,csv,statistics,datetime,html.parser,urllib.request
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(HERE); sys.path.insert(0,HERE); import build_db as B
RAW,HELD,LOG=(os.path.join(ROOT,x) for x in('raw','held','log')); BASE=os.environ.get('RBI_BASE','https://rbi.org.in')
GATE=dict(total_gap=.005,cards_move=.08,spend_move=.45,banks_lost=.15)
LATE=75    # days after month end
class Page(html.parser.HTMLParser):
    """RBI page -> title line, header text and one '|' row per table row, the same shape as the saved pages."""
    def __init__(s): super().__init__(convert_charrefs=True); s.rows=[]; s.stack=[]; s.skip=0
    def handle_starttag(s,t,a):
        if t in('script','style'): s.skip+=1
        if t=='tr': s.stack.append([None,[]])
        elif t in('td','th') and s.stack: s.stack[-1][0]=''
        elif t=='img' and s.stack and s.stack[-1][0] is not None: s.stack[-1][0]+=dict(a).get('alt') or dict(a).get('title') or ''
    def handle_data(s,d):
        if not s.skip and s.stack and s.stack[-1][0] is not None: s.stack[-1][0]+=d
    def handle_endtag(s,t):
        if t in('script','style'): s.skip=max(0,s.skip-1)
        if not s.stack: return
        r=s.stack[-1]
        if t in('td','th') and r[0] is not None: r[1].append(re.sub(r'\s+',' ',r[0]).strip()); r[0]=None
        if t=='tr':
            s.stack.pop()
            if r[1]: s.rows.append(r[1])
def to_text(h):
    p=Page(); p.feed(h); txt=' '.join(' '.join(r) for r in p.rows)
    m=re.search(r'Statistics - *(\w+)[ ,-]*(\d{4})',txt) or re.search(r'for the Month of (\w+)[ ,-]*(\d{4})',txt)
    if not m or m[1] not in B.MON:
        if 'Reserve Bank of India' in h and 'Card Statistics' in h: return None      # RBI's normal page with no table: not published
        raise ConnectionError('that is not the RBI statistics page')
    return f"# Bankwise ATM/POS/Card Statistics\n\nStatistics - {m[1]} {m[2]}"+(' (Revised)' if re.search(r'Revised',txt[:900]) else '')+'\n\n'+'\n'.join('| '+' | '.join(r)+' |' for r in p.rows)+'\n'
def fetch(i):
    url=f'{BASE}/scripts/ATMView.aspx?atmid={i}'; err=''
    try:
        q=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (card-market-analyst; student project)'}); return to_text(urllib.request.urlopen(q,timeout=60).read().decode('utf-8','replace'))
    except Exception as e: err=f'direct: {e}'
    k=os.environ.get('FIRECRAWL_API_KEY')
    if k:
        try:
            q=urllib.request.Request('https://api.firecrawl.dev/v2/scrape',json.dumps(dict(url=url,formats=['rawHtml'],maxAge=0)).encode(),{'Content-Type':'application/json','Authorization':'Bearer '+k})
            return to_text(json.load(urllib.request.urlopen(q,timeout=120))['data']['rawHtml'])
        except Exception as e: err+=f'; through Firecrawl: {e}'
    raise ConnectionError(err)
def moved_columns(now,old):
    """If RBI reorders columns, a figure jumps for most banks at once. Compare each column with the same column last month."""
    out=[]
    for m,n in(('cards','Credit cards'),('debit_cards','Debit cards'),('pos_txn','Store payments'),('pos_val','Store value'),('ecom_txn','Online payments'),('ecom_val','Online value')):
        r=[now[b][m]/old[b][m] for b in now if b in old and now[b][m] and old[b][m]]
        if len(r)>=8 and not .4<statistics.median(r)<2.5: out.append(f'{n}: the typical bank moved {statistics.median(r):.2f}x, so columns may have moved')
    return out
def read(i): return open(f'{RAW}/{i}.md',encoding='utf-8').read()
def check(i,t,prev):
    """Reasons to stop. An empty list means the file can go in."""
    try: rows,tot,iss,info=B.parse(i,t)
    except AssertionError as e: return [f'Month in the page does not match page {i}: {e}']
    bad=[]; now={r['bank']:r for r in rows}; old={r['bank']:r for r in prev[0]}; S=lambda d,m:sum(x[m] or 0 for x in d.values())
    if len(now)!=len(rows): bad.append('The same bank appears twice')
    if len(now)<len(old)*(1-GATE['banks_lost']): bad.append(f'Only {len(now)} banks, {len(old)} last month')
    for b in sorted(old,key=lambda b:-(old[b]['cards'] or 0))[:10]:
        if b not in now or not now[b]['cards']: bad.append(f'{b} is missing or has no cards')
    for b in now:
        if b not in old and (now[b]['cards'] or 0)>=3e5: bad.append(f"{b} is new in the file with {now[b]['cards']:,.0f} cards. Renamed bank?")
    if info[2]!=prev[3][2]: bad.append(f'Layout changed: {prev[3][2]} to {info[2]} columns')
    if info[3]!=prev[3][3]: bad.append(f'Unit changed: {prev[3][3]} to {info[3]}')
    if info[2]==prev[3][2]: bad+=moved_columns(now,old)
    if not tot: bad.append('No total row, so the banks cannot be reconciled')
    for m,n in(('cards','Cards'),('spend_cr','Spending')):
        if tot and tot[0][m] and abs(S(now,m)/tot[0][m]-1)>GATE['total_gap']: bad.append(f'{n}: banks add up to {S(now,m):,.0f}, RBI total says {tot[0][m]:,.0f}')
        g=S(now,m)/S(old,m)-1 if S(old,m) else 0
        if abs(g)>GATE['cards_move' if m=='cards' else 'spend_move']: bad.append(f'{n} for all banks moved {g:+.1%} in a month')
    return bad
def log(name,row,cols):
    os.makedirs(LOG,exist_ok=True); p=f'{LOG}/{name}.csv'; new=not os.path.exists(p)
    with open(p,'a',newline='',encoding='utf-8') as f:
        w=csv.writer(f); new and w.writerow(cols); w.writerow(row)
now=lambda:datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
def last(): return max(int(f[:-3]) for f in os.listdir(RAW) if re.fullmatch(r'\d+\.md',f))
def save(p,t):
    with open(p+'.tmp','w',encoding='utf-8') as f: f.write(t)
    os.replace(p+'.tmp',p)      # never leaves half a file behind
def revisions(n,back=2):
    """RBI revises files later. Re-read the last few months; if a bank figure changed, keep the change on record and use the new file (after the same checks)."""
    for i in range(n-back+1,n+1):
        try: t=fetch(i)
        except ConnectionError: return
        if not t: continue
        a={r['bank']:r for r in B.parse(i,read(i))[0]}
        try: b={r['bank']:r for r in B.parse(i,t)[0]}
        except AssertionError: continue
        ch=[(k,m,a.get(k,{}).get(m),b.get(k,{}).get(m)) for k in sorted(set(a)|set(b)) for m in('cards','spend_cr') if a.get(k,{}).get(m)!=b.get(k,{}).get(m)]
        if not ch: continue
        why=check(i,t,B.parse(i-1,read(i-1)))
        for c in ch: log('revisions',(now(),i,*c,'held' if why else 'used'),('seen','page','bank','figure','old','new','action'))
        if why: os.makedirs(HELD,exist_ok=True); save(f'{HELD}/{i}.md',t); print(f'RBI changed page {i}, but the new version failed a check: {why}')
        else: save(f'{RAW}/{i}.md',t); print(f'RBI revised page {i}: {len(ch)} figures changed, new file used')
def main(a):
    if a[:1]==['--history']:
        n=0; ids=sorted(int(f[:-3]) for f in os.listdir(RAW) if f.endswith('.md'))
        for p,i in zip(ids,ids[1:]):
            w=check(i,read(i),B.parse(p,read(p)))
            if w: n+=1; print(i,f'{(i-71)//12+2017}-{(i-71)%12+1:02d}',w)
        print(f'{n} of {len(ids)-1} past months would have been held for a person'); return 0
    if a[:1]==['--accept']:
        i=int(a[1]); p=f'{HELD}/{i}.md'; assert os.path.exists(p),f'{p} does not exist'; assert i<=last()+1,'accept the earlier month first'
        t=open(p,encoding='utf-8').read(); B.parse(i,t); save(f'{RAW}/{i}.md',t); os.remove(p); log('updates',(now(),i,'accepted by a person',''),('time','page','result','why')); print('added',i); return 0
    n=last(); i=n+1
    try: t=fetch(i)
    except ConnectionError as e: print('Could not reach RBI:',e); return 1
    if a[:1]!=['--no-revisions']: revisions(n)
    if not t:
        end=datetime.date(2017+(i-71)//12,(i-71)%12+1,28); late=(datetime.date.today()-end).days
        if late>LATE: print(f'Page {i} is still empty {late} days after the month ended. RBI may have moved or renamed the page: look at it by hand'); return 1
        print(f'Page {i} is not published yet'); return 3
    why=check(i,t,B.parse(n,read(n)))
    if why:
        os.makedirs(HELD,exist_ok=True); same=os.path.exists(f'{HELD}/{i}.md') and open(f'{HELD}/{i}.md',encoding='utf-8').read()==t; save(f'{HELD}/{i}.md',t)
        if not same: log('updates',(now(),i,'held','; '.join(why)),('time','page','result','why'))
        print(f'Page {i} is held in held/{i}.md:'); [print(' -',w) for w in why]; return 2
    save(f'{RAW}/{i}.md',t); log('updates',(now(),i,'added',''),('time','page','result','why')); print('added',i); return 0
if __name__=='__main__': sys.exit(main(sys.argv[1:]))
