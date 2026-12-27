import json,sys
B='/'.join(__file__.split('/')[:-2]) or '.'; J=json.load(open(B+'/site/data.json',encoding='utf-8')); D=J['impact']; A=J['calib']['auto']; Z=J['calib']['cards']
def chart(k,lo,hi,step,W=640,H=230):
    d=D[k]; n=len(d['months']); X=lambda i:40+(W-50)*i/(n-1); Y=lambda v:12+(H-36)*(1-(v-lo)/(hi-lo)); a,z=d['months'].index(d['post_start'])-1,d['months'].index(d['post_end'])
    s=f'<svg viewBox="0 0 {W} {H}"><rect x="{X(a)}" y="6" width="{X(z)-X(a)}" height="{H-30}" fill="#eee" rx="5"/><text x="{(X(a)+X(z))/2}" y="19" text-anchor="middle">New cards banned</text>'
    v=lo
    while v<=hi: s+=f'<line x1="40" x2="{W-10}" y1="{Y(v)}" y2="{Y(v)}" stroke="#ddd"/><text x="33" y="{Y(v)+4}" text-anchor="end">{v:,}</text>'; v+=step
    for i in range(0,n,6): m=d['months'][i]; s+=f'<text x="{X(i)}" y="{H-4}" text-anchor="{"start" if i==0 else "end" if i>n-3 else "middle"}">{["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"][int(m[5:])-1]} {m[:4]}</text>'
    for q,c in(('synthetic','#a3a6a2'),('actual','#121312')): s+=f'<polyline fill="none" stroke="{c}" stroke-width="2.4" stroke-linejoin="round" points="{" ".join(f"{X(i):.1f},{Y(v):.1f}" for i,v in enumerate(d[q]))}"/>'
    return s+'</svg>'
c,s,h,hs=D['kotak_cards'],D['kotak_spend_cr'],D['hdfc_cards'],D['hdfc_spend_cr']; r=lambda x:[round(-v) for v in x['range']][::-1]
html=f'''<meta charset="utf-8"><title>Kotak card ban memo</title><style>@page{{size:A4;margin:18mm 19mm}}body{{font:11.2pt/1.5 Inter,Arial,sans-serif;color:#121312;margin:0}}h1{{font-size:23pt;line-height:1.12;letter-spacing:-.02em;margin:0 0 10px}}h2{{font-size:13.5pt;margin:19px 0 5px}}p{{margin:0 0 9px}}.m{{color:#5f625f;font-size:10pt}}svg{{width:100%;font:11px Inter,Arial;fill:#5f625f}}table{{width:100%;border-collapse:collapse;margin:8px 0 10px;font-size:10.6pt}}td,th{{text-align:left;padding:6px 8px 6px 0;border-bottom:1px solid #ddd;vertical-align:top}}th{{color:#5f625f;font-weight:500}}li{{margin-bottom:5px}}ul{{margin:4px 0 9px;padding-left:18px}}h2,tr{{break-inside:avoid;break-after:avoid}}</style>
<h1>RBI’s card ban left Kotak up to 17 lakh cards short. Its lost spending is not proven.</h1>
<p class="m">Memo for a card issuer’s head of strategy. Data: RBI bank-wise card statistics to October 2026.</p>
<p><b>Recommendation.</b> If a rival is banned from issuing cards, spend the first 90 days on new applicants, and judge the campaign on card spending, not cards issued.</p>
<h2>What happened</h2>
<p>RBI stopped Kotak Mahindra Bank from issuing new credit cards on 24 April 2024 and lifted the order on 12 February 2025. Kotak went from 60.0 lakh cards to 49.6 lakh. Compared with an estimate of its path without the ban, it ended {-c['gap_end']/1e5:.1f} lakh cards ({-c['gap_end_pct']:.0f}%) short.</p>
{chart('kotak_cards',40,76,10)}<p class="m">Credit cards in lakh. Black: actual. Grey: estimate without the ban.</p>
<h2>How sure we are</h2>
<table><tr><th>Question</th><th>Estimate at the end of the ban</th><th>Range across 9 set-ups</th><th>Against unbanned banks</th><th>Verdict</th></tr>
<tr><td>Kotak cards</td><td>{-c['gap_end_pct']:.0f}% lower</td><td>{r(c)[0]}% to {r(c)[1]}%</td><td>Most unusual of {c['n']}</td><td><b>Clear</b></td></tr>
<tr><td>Kotak monthly spending</td><td>{-s['gap_end_pct']:.0f}% lower</td><td>{r(s)[0]}% to {r(s)[1]}%</td><td>{s['rank']:.0f} of {s['n']}</td><td><b>Not proven</b></td></tr>
<tr><td>HDFC Bank cards, 2020–21 ban</td><td>{-h['gap_end_pct']:.0f}% lower</td><td>{r(h)[0]}% to {r(h)[1]}%</td><td>Most unusual of {h['n']}</td><td><b>Clear</b></td></tr>
<tr><td>HDFC Bank monthly spending</td><td>{-hs['gap_end_pct']:.0f}% lower</td><td>{r(hs)[0]}% to {r(hs)[1]}%</td><td>{hs['rank']:.0f} of {hs['n']}</td><td><b>Not proven</b></td></tr></table>
<p>Letting fixed rules pick the comparison banks gives the same card gap ({-A['kotak']['cards']['gap_pct']:.0f}%, most unusual of {A['kotak']['cards']['n']}). The result does lean on one choice: RBL Bank is left out because it ended its card tie-up with Bajaj Finance in November 2024. Keep it in and the gap is {-A['kotak_with_rbl']['cards']['gap_pct']:.0f}%, second of {A['kotak_with_rbl']['cards']['n']}.</p>
<h2>Why 17 lakh is a ceiling</h2>
<ul><li>4.2 lakh cards disappeared in June 2024 alone. A ban on new cards does not remove old ones, so this looks like a clean-up by the bank. Without it the gap is about 12.5 lakh.</li><li>Growth was already slowing. The same test with a pretend ban six months earlier shows a {-c['fake_end_pct']:.0f}% gap.</li><li>Cards kept falling after the ban ended, to 45.5 lakh in September 2025. Something besides the ban was at work.</li></ul>
<h2>Who gained</h2>
<p>During Kotak’s ban HDFC Bank’s share of all cards rose 1.30 points, after falling 0.39 in the ten months before. During HDFC Bank’s own ban ICICI Bank gained 1.77 points, against 0.46 before. RBI’s data does not track customers, so this is timing, not proof of switching.</p>
<h2>What to do when a rival is banned</h2>
<ul><li><b>Days 1 to 90:</b> target people who would have applied to the banned bank. Kotak’s spending per card did not fall during the ban, so its active users were still using their cards.</li><li><b>Set the target on spending per new card.</b> The card gap was clear in both bans; the spending gap was not. A card-count target would overstate the win.</li><li><b>Watch for the alert, not the headline.</b> The monthly analyst confirmed Kotak’s stall in July 2024, three months after the order. For a public ban the news is faster. The value of the alert is in stalls nobody announces.</li></ul>
<h2>Method and limits</h2>
<p>The no-ban estimate is a weighted mix of banks that were not banned, fitted to October 2022 to April 2024. Banks with shocks of their own were left out, including Axis Bank, Federal Bank and RBL Bank. With 12 comparison banks the strongest possible result is 1 in 13. If rivals gained from the ban, the loss is slightly overstated.</p>'''
open(B+'/memo/memo.html','w',encoding='utf-8').write(html)
