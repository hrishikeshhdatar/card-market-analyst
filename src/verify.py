"""Independent recheck of the claims printed on the page, straight from the raw pages (not from the database) where possible."""
import re,json,os,sys
B='/'.join(__file__.split('/')[:-2]) or '.'; D=json.load(open(B+'/site/data.json',encoding='utf-8')); E=D['eval']; H=open(B+'/site/index.html',encoding='utf-8').read(); n=0
def cell(i,name,j):
    for l in open(f'{B}/raw/{i}.md',encoding='utf-8'):
        c=[x.strip() for x in l.strip().strip('|').split('|')]
        if name in c[:2]: return float(c[c.index(name)+1+j])
def ok(t,c):
    global n; n+=1; print('ok ' if c else 'BAD',t); assert c,t
K='KOTAK MAHINDRA BANK LTD'; fid=lambda y,m:71+(y-2017)*12+m-1
ok('Kotak Feb 2025 49.6 lakh',round(cell(fid(2025,2),K,6)/1e5,1)==49.6); ok('Kotak Sep 2025 45.5',round(cell(fid(2025,9),K,6)/1e5,1)==45.5)
ok('June 2024 drop 4.2 lakh',round((cell(fid(2024,5),K,6)-cell(fid(2024,6),K,6))/1e5,1)==4.2)
sp=lambda y,m:sum(cell(fid(y,m),K,j) for j in(9,11,13))/1e4
per=lambda y,m:sp(y,m)*1e7/cell(fid(y,m),K,6)
a=sum(per(2023,m) for m in range(5,13))+per(2024,1)+per(2024,2); b=sum(per(2024,m) for m in range(5,13))+per(2025,1)+per(2025,2); print('spend per card, same ten months a year earlier',round(a/10),'->',round(b/10)); ok('spend per card did not fall',b>=a)
I=D['impact']; k,s,h=I['kotak_cards'],I['kotak_spend_cr'],I['hdfc_cards']
ok('actual equals raw',abs(k['actual'][k['months'].index('2025-02')]-cell(fid(2025,2),K,6)/1e5)<.01)
ok('17 lakh / 25%',round(-k['gap_end']/1e5)==17 and round(-k['gap_end_pct'])==25); ok('without June 12.5',round(-k['gap_end']/1e5-4.18785,1)==12.5); ok('range 23-26',[round(-x) for x in k['range']]==[26,23]); ok('rank 1/13',(k['rank'],k['n'])==(1,13))
ok('spend 8%, 3-21, rank 3',round(-s['gap_end_pct'])==8 and [round(-x) for x in s['range']]==[21,3] and s['rank']==3); ok('fake date 5%',round(-k['fake_end_pct'])==5); ok('hdfc spend not rank 1',I['hdfc_spend_cr']['rank']==3)
ok('weights sum to 1',all(abs(sum(v['weights'].values())-1)<.03 for v in I.values()))
ok('8 of 13',sum(e['caught'] for e in E['events'])==8 and len(E['events'])==13); ok('4 used to build',sum(e['used_for_rules'] for e in E['events'])==4)
ok('alerts 109/104/1903/29/58',(E['alerts'],E['months'],E['bank_months'],E['high'],sum(x['n'] for x in E['by'] if x['cause']=='unclear'))==(109,104,1903,29,58)); ok('typos 12/12',E['typo_big']=={'n':12,'flagged':12})
A='HONGKONG AND SHANGHAI BKG CORPN'; ok('HSBC repeat',all(cell(112,A,j)==cell(113,A,j) for j in range(6,16)) and cell(113,A,6)==870856 and cell(113,A,8)==1239587)
A='STANDARD CHARTERED BANK LTD'; ok('StanC repeat',all(cell(151,A,j)==cell(152,A,j) for j in range(6,26)) and cell(152,A,6)==1019544 and cell(152,A,8)==1311745); ok('StanC zero',cell(100,A,6)==0==cell(101,A,6) and cell(99,A,6)==4876576)
A='PUNJAB NATIONAL BANK'; ok('PNB',(cell(100,A,4),cell(101,A,4),cell(102,A,4))==(335853,80844,336967)); ok('RBL fraction',cell(186,'RBL BANK LTD',7)==1592307.91)
ok('Oct 2026 total equals the published 12,67,16,195',abs(D['market']['total']['cards'][D['market']['months'].index('2026-10')]-1267.16)<.01)
C=json.load(open(B+'/site/cases.json',encoding='utf-8')); ok('18 cases 9/4/5',(len(C),sum(c['source']=='real event' for c in C),sum(c['source'].startswith('planted') for c in C),sum(c['source']=='quiet month' for c in C))==(18,9,4,5))
R=json.load(open(B+'/site/runs.json',encoding='utf-8')); r={x['month']:x for x in R}; ok('no look-ahead: Kotak high alert only from Jul 2024',not any(a['bank']=='Kotak Mahindra Bank' and a['cause']=='growth_stall' and a['confidence']=='high' for m in('2024-04','2024-05','2024-06') for a in r[m]['alerts']))
# --- the automatic parts
import csv,datetime
Q=D['calib']; a=Q['auto']; f={x['cause']:x for x in Q['follow']}
ok('automatic study agrees with the hand-built one: Kotak cards',a['kotak']['cards']['verdict']=='clear' and abs(a['kotak']['cards']['gap_pct']-k['gap_end_pct'])<2)
ok('and says spending is not proven',a['kotak']['spend']['verdict']!='clear'); ok('RBL left in: 21%, 2 of 16',(round(-a['kotak_with_rbl']['cards']['gap_pct']),a['kotak_with_rbl']['cards']['rank'],a['kotak_with_rbl']['cards']['n'])==(21,2,16))
ok('false "clear" rates 28/300, drops 12, spend 18/114',(Q['cards']['clear'],Q['cards']['tested'],Q['cards']['clear_drop'],Q['spend']['clear'],Q['spend']['tested'])==(28,300,12,18,114))
ok('three-month follow-up 29/6, 4/1, 4/0, 4/2',[(f[c]['held'],f[c]['failed']) for c in('growth_stall','inactive_cleanup','transfer','data_error')]==[(29,6),(4,1),(4,0),(4,2)])
ok('planted 20% loss called clear 18 of 40',[(p['clear'],p['n']) for p in Q['power'] if p['loss']==20]==[(18,40)])
ok('draft memos hold nothing from later months',all(x['known'] is None or x['known']['end']<=m['month'] for m in R for x in m['alerts']))
ok('every study is measured only on finished months',all(x['size'].get('end','0')<=D['built']['last'] for m in R for x in m['alerts'] if x.get('size')))
ok('no undated study is called a likely effect',not any(x['size'].get(z,{}).get('verdict')=='Likely effect' and not x['size']['dated'] for m in R for x in m['alerts'] if x['size']['status']=='estimated' for z in('cards','spend')))
ok('evidence events come before the change',all(c['event_date'] is None or c['event_date'][:7]<=c['month'] for c in D['evidence']['cases'])); ok('evidence verdicts are ones the page knows',all(c['verdict'] in('supported','possible','none') for c in D['evidence']['cases'])); ok('evidence links are https',all(z['url'].startswith('https://') for c in D['evidence']['cases'] for z in c['sources']))
al={(m['month'],x['bank']) for m in R for x in m['alerts']}; ok('every investigated case is a real alert',all((c['month'],c['bank']) in al for c in D['evidence']['cases']))
ok('events in time order with an end after the start',all(e['date']<=e['end'] for e in csv.DictReader(open(B+'/src/events.csv',encoding='utf-8'))))
L=D['live']['rows']; live=[m['month'] for m in R if m['month']>='2026-11']; ok('scorecard covers every live month',{x['month'] for x in L}==set(live)); ok('live rows match a known rule version',{x['rules'] for x in L}<={x['rules'] for x in D['live']['rules']})
ok('no typed-in month count on the page',not re.search(r'118 month|118 of RBI|7,139',H))
X=D['ai']; W={c['id']:c for c in CA} if 'CA' in globals() else {c['id']:c for c in json.load(open(B+'/site/cases.json',encoding='utf-8'))}
hit=lambda ks,f=lambda c:True:sum(X['cause'][f'{i}{k}']==c['truth'] for i,c in W.items() if f(c) for k in ks)
ok('AI test: 16, 15, 16 of 18 and 47 of 54',(hit(['raw']),hit(['clean']),hit(['checked']),hit(['raw','clean','checked']))==(16,15,16,47))
ok('AI test: quiet 15 of 15, planted 12 of 12',(hit(['raw','clean','checked'],lambda c:c['source']=='quiet month'),hit(['raw','clean','checked'],lambda c:c['source'].startswith('planted')))==(15,12))
J=X['investigator']; ok('investigator 16 of 16',sum((J[t['bank']+t['month']]['verdict']=='supported' and t['lo']<=J[t['bank']+t['month']]['date']<=t['hi']) if t['lo'] else J[t['bank']+t['month']]['verdict']=='none' for t in D['itest'])==16)
print(n,'checks passed')
