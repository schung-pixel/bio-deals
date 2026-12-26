import urllib.request, urllib.parse, re, sys, time
sys.path.insert(0,'tools')
import daily_collect as D
def t(name,url,ua=D.UA,hdr={}):
    try:
        r=urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':ua,'Accept':'*/*',**hdr}),timeout=30)
        b=r.read().decode('utf-8','replace')
        items=re.findall(r'<item>.*?<title>(.*?)</title>.*?</item>',b,re.S)
        print('OK ',name,r.status,len(b),'items',len(items),items[:2],b[:90].replace('\n',' ') if not items else '')
    except Exception as e:
        body=''
        try: body=re.sub(r'<[^>]+>|\s+',' ',e.read().decode('utf-8','replace'))[:260]
        except Exception: pass
        print('ERR',name,str(e)[:80],'|',body)
    time.sleep(1)
fts='https://efts.sec.gov/LATEST/search-index?'+urllib.parse.urlencode({'q':'"upfront payment" "license agreement"','forms':'8-K,6-K','dateRange':'custom','startdt':'2026-12-21','enddt':'2026-12-26'})
t('sec fts current',fts,D.SEC_UA)
t('sec fts sample-format',fts,'bio-deals-dealbook 276854579+schung-pixel@users.noreply.github.com')
t('sec atom',"https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=8-K&count=100&output=atom",D.SEC_UA)
t('sec data','https://data.sec.gov/submissions/CIK0000874015.json',D.SEC_UA)
for n,u in D.FEEDS: t(n,u)
for p in ['rss','feed.xml','index.rss','news.rss','deals.rss','business.rss','press-releases.rss','all-news.rss','rss.xml','sitemap-latest.xml','news-sitemap.xml']: t('biospace '+p,'https://www.biospace.com/'+p)
G='https://news.google.com/rss/search?hl=en-US&gl=US&ceid=US:en&q='
for q in ['site:globenewswire.com (license OR collaboration OR acquire OR acquisition) (therapeutics OR pharma OR biotech) when:3d','site:fiercebiotech.com when:3d','site:biospace.com when:3d','site:businesswire.com (license OR collaboration OR acquire OR acquisition) (therapeutics OR pharma OR biotech) when:3d','site:sec.gov "upfront payment" when:7d','site:prnewswire.com (license OR collaboration OR acquire) therapeutics when:3d']:
    t('GN '+q[:40],G+urllib.parse.quote(q))
