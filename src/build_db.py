"""RBI monthly pages -> one tidy table, one row per bank per month.
Handles 3 layouts, 3 currency units and 130+ spellings of bank names. Nothing is silently repaired:
every oddity is written to the `issues` table."""
import re,os,sys,duckdb,pandas as pd
MON='January February March April May June July August September October November December'.split()
ALIAS={ # spelling on file -> one canonical name (renames only, never mergers)
'AMERICAN EXPRESS':'American Express','AMERICAN EXPRESS BANKING CORPORATION':'American Express','AXIS BANK':'Axis Bank',
'BANDHAN BANK':'Bandhan Bank','CATHOLIC SYRIAN BANK':'CSB Bank','CSB BANK':'CSB Bank','CITI BANK':'Citibank','CITY UNION BANK':'City Union Bank',
'DBS BANK':'DBS Bank','DBS INDIA BANK':'DBS Bank','DCB BANK':'DCB Bank','DEVELOPMENT CREDIT BANK':'DCB Bank','DHANALAKSHMI BANK':'Dhanlaxmi Bank','DHANALAXMI BANK':'Dhanlaxmi Bank',
'HDFC BANK':'HDFC Bank','HONGKONG AND SHANGHAI BKG CORPN':'HSBC','HSBC':'HSBC','ICICI BANK':'ICICI Bank','IDBI':'IDBI Bank','IDBI BANK':'IDBI Bank',
'IDFC BANK':'IDFC First Bank','IDFC FIRST BANK':'IDFC First Bank','INDUSIND BANK':'IndusInd Bank','JAMMU AND KASHMIR BANK':'J&K Bank','KOTAK MAHINDRA BANK':'Kotak Mahindra Bank',
'RATNAKAR BANK':'RBL Bank','RBL BANK':'RBL Bank','SBM BANK INDIA':'SBM Bank','STANDARD CHARTERED BANK':'Standard Chartered','STATE BANK OF INDIA':'State Bank of India','YES BANK':'Yes Bank',
'THE LAXMI VILAS BANK':'Lakshmi Vilas Bank','AU SMALL FINANCE BANK':'AU Small Finance Bank','UCO BANK':'UCO Bank'}
def canon(n):
    k=re.sub(r'\s+',' ',n.upper()).strip(' .'); k=re.sub(r'\b(LIMITED|LTD)\b\.?','',k).strip(' .')
    return ALIAS.get(k) or ' '.join(w if w in('NSDL','FINO','ESAF','KEB','N','V') else w.capitalize() if w not in('OF','AND') else w.lower() for w in k.split())
num=lambda s:float(s.replace(',',''))
isnum=lambda s:bool(re.fullmatch(r'-?[\d,]*\.?\d+',s))
def parse(i,t):
    """One RBI page -> (bank rows, total rows, issues, file info). Used by the rebuild and by the updater's safety checks."""
    rows,totals,issues=[],[],[]
    ti=re.search(r'Statistics -\s*(\w+)[ ,-]*(\d{4})',t); assert ti,'no month in the page title'; month=pd.Timestamp(int(ti[2]),MON.index(ti[1])+1,1)
    assert (month.year-2017)*12+month.month-1==i-71,(i,month)   # RBI ids run month by month; prove it
    unit,div=("Rs '000",1e4) if "Rs'000" in t else ('Rs lakh',100.) if 'akh' in t else ('Rs million',10.)
    k=0; revised='Revised' in t[:900]; width=None
    for line in t.split('\n'):
        if not line.startswith('|'): continue
        c=[x.strip() for x in line.strip().strip('|').split('|')]
        lab=[x for x in c[:2] if re.search('[A-Za-z]',x)]
        if not lab: continue
        name=lab[0]; v=c[c.index(name)+1:]
        while v and v[-1]=='': v.pop()
        if sum(map(isnum,v))<10: continue
        total=name.lower() in('total','grand total')
        if total and len(v)>1 and v[0]=='': v=v[1:]   # later files leave the serial-number cell empty on the Total row
        if len(v) not in(14,16,26): issues.append((month,name,'row_width',f'{len(v)} columns','Row skipped')); continue
        blanks=[j for j,x in enumerate(v) if not isnum(x)]
        v=[num(x) if isnum(x) else None for x in v]; width=len(v)
        z=lambda x:x or 0.
        if width==26: d=dict(cards=v[6],debit_cards=v[7],pos_txn=v[8],pos_val=v[9],ecom_txn=v[10],ecom_val=v[11],oth_txn=v[12],oth_val=v[13],atm_txn=v[14],atm_val=v[15]); used=range(6,16)
        else:
            o=0 if width==14 else 2
            d=dict(cards=v[4+o],atm_txn=v[5+o],pos_txn=v[6+o],atm_val=v[7+o],pos_val=v[8+o],debit_cards=v[9+o],ecom_txn=None,ecom_val=None,oth_txn=None,oth_val=None); used=range(4+o,10+o)
        for m in('pos_val','ecom_val','oth_val','atm_val'):
            if d[m] is not None: d[m]/=div          # everything becomes Rs crore
        d['spend_cr']=z(d['pos_val'])+z(d['ecom_val'])+z(d['oth_val']); d['txns']=z(d['pos_txn'])+z(d['ecom_txn'])+z(d['oth_txn'])
        r=dict(month=month,bank='TOTAL' if total else canon(name),name_on_file=name,**d,file_id=i)
        if any(j in used for j in blanks): issues.append((month,r['bank'],'blank_cell','A card column is empty','Treated as missing'))
        for m in('cards','debit_cards'):
            if d[m] is not None and d[m]%1: issues.append((month,r['bank'],'fractional_count',f'{m} = {d[m]:,.2f}','Flagged; value kept as published'))
        (totals if total else rows).append(r); k+=not total
    return rows,totals,issues,(i,month,width,unit,k,revised)
def build(RAW,OUT):
    rows,totals,issues,files=[],[],[],[]
    for f in sorted((x for x in os.listdir(RAW) if re.fullmatch(r'\d+\.md',x)),key=lambda x:int(x[:-3])):
        a,b,c,d=parse(int(f[:-3]),open(f'{RAW}/{f}',encoding='utf-8').read()); rows+=a; totals+=b; issues+=c; files.append(d)
    ids=[x[0] for x in files]; gaps=sorted(set(range(ids[0],ids[-1]+1))-set(ids)); assert not gaps,f'months missing from raw/: ids {gaps}'
    df=pd.DataFrame(rows); tot=pd.DataFrame(totals)
    dup=df[df.duplicated(['month','bank'],keep=False)]
    for _,r in dup.iterrows(): issues.append((r.month,r.bank,'duplicate_bank',r.name_on_file,'Both rows found'))
    assert dup.empty,dup[['month','bank','name_on_file']]
    # do the banks add up to RBI's own total?
    s=df.groupby('month')[['cards','spend_cr','debit_cards']].sum(); T=tot.set_index('month')
    for m in s.index:
        if m not in T.index: issues.append((m,'TOTAL','no_total','RBI total row missing','Cannot reconcile')); continue
        for c in('cards','spend_cr','debit_cards'):
            a,b=s.loc[m,c],T.loc[m,c]
            if b and abs(a/b-1)>1e-4: issues.append((m,'TOTAL','total_mismatch',f'{c}: banks add to {a:,.0f}, RBI total says {b:,.0f} ({(a/b-1)*100:+.2f}%)','Bank rows used'))
    iss=pd.DataFrame(issues,columns='month bank check_name detail action'.split())
    fl=pd.DataFrame(files,columns='file_id month columns unit banks revised'.split())
    if os.path.exists(OUT): os.remove(OUT)
    con=duckdb.connect(OUT)
    for n,x in dict(bank_month=df,rbi_total=tot,issues=iss,files=fl).items(): con.register('x',x); con.execute(f'create table {n} as select * from x'); con.unregister('x')
    con.close()
    print(len(df),'rows',fl.month.min().date(),fl.month.max().date(),len(fl),'files',df.bank.nunique(),'banks')
    print(fl.groupby(['columns','unit'],sort=False).month.agg(['min','max','count']))
    print(iss.check_name.value_counts()); print(iss.to_string())
if __name__=='__main__': build(sys.argv[1],sys.argv[2])
