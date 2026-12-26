import sys,threading
sys.path.insert(0,'tools')
import daily_collect as D
if sys.argv[1]=='run':
    n0={c['id'] for c in D.load('candidates.json',{})['items']}
    D.main(); c=D.load('candidates.json',{})
    for x in c['items']:
        if x['id'] not in n0: print('NEW',x['kind'],x['date'],x['source'],x['amount_musd'],x['title'][:130])
    print(c['sources']); print('exit',D.check())
else:
    a,b=sys.argv[2:4]; seen=set()
    qs=[(n,q) for n,f,g,m in D.SOURCES for q in g]+[('any',q) for q in ['"upfront payment" license biotech milestones','"exclusive license" therapeutics upfront milestones','biotech acquisition deal upfront','China biotech out-license deal upfront','Korea biotech license deal upfront','pharma deal "up to" billion biotech','to acquire biotech "per share"','royalty deal biotech million']]
    for n,q in qs:
        try: its=D.gnews(n,q,(a,b))
        except Exception as e: print('FAIL',n,q,str(e)[:50]); continue
        for r in its:
            k=D.classify(r['title'],''); t=D.norm(r['title'])
            if t in seen or not (a<=r['date']<='2026-12-27'): continue
            if k and not D.DRUG_RX.search(r['title']) and n not in('Endpoints','Fierce Biotech','BioSpace'): k=None
            if not k and D.lead(r['title']): k=('deal_lead',None)
            if k: seen.add(t); print('HIT',k[0],r['date'],n,k[1],r['title'][:170])
