import urllib.request, urllib.parse, re, sys, time, json, email.utils
sys.path.insert(0,'tools')
import daily_collect as D, xml.etree.ElementTree as ET
G='https://news.google.com/rss/search?hl=en-US&gl=US&ceid=US:en&q='
T='(license OR licensing OR collaboration OR acquire OR acquisition OR partnership)'
B='(therapeutics OR pharmaceuticals OR pharma OR biotech OR antibody)'
Q={'globe':f'site:globenewswire.com {T} {B}','bw':f'site:businesswire.com {T} {B}','prn':f'site:prnewswire.com {T} {B}','fierce':'site:fiercebiotech.com','biospace':'site:biospace.com '+T}
W=[('2026-12-11','2026-12-15'),('2026-12-15','2026-12-18'),('2026-12-18','2026-12-22'),('2026-12-22','2026-12-27')]
seen=set()
for n,q in Q.items():
    for a,b in W:
        for k in range(3):
            try:
                root=ET.fromstring(D.get(G+urllib.parse.quote(f'{q} after:{a} before:{b}'))); break
            except Exception as e:
                err=str(e)[:60]; root=None; time.sleep(6)
        if root is None: print('FAIL',n,a,err); continue
        its=list(root.iter('item')); hit=0
        for it in its:
            t=re.sub(r'\s+-\s+[^-]+$','',D.text(it.findtext('title') or '')); key=D.norm(t)
            if key in seen or not D.DEAL_T_RX.search(t): continue
            seen.add(key); hit+=1
            d=email.utils.parsedate_to_datetime(it.findtext('pubDate')).strftime('%m-%d')
            print('HIT',n,d,D.classify(t,''),t[:170])
        print('N',n,a,len(its),hit); time.sleep(1)
