"""신약 딜북 일일 자동 수집 (토큰 없이 GitHub Actions에서 실행)

1) FDA CDER 신약 승인: FDA Novel Drug Approvals 표 + openFDA(허가 보유사, 우선심사) + PubChem(구조)
   → data/fda.json에 바로 추가(auto: true). 한국어 요약과 정밀 분류는 주간 Claude 작업이 채운다.
2) CBER 신규 BLA, 기술거래, 투자 후보: FDA CBER 표, 보도자료와 전문지 RSS, Google News 사이트 검색, 뉴스 탭 자료(feed.json)
   → data/candidates.json에 후보로만 쌓는다. 앱은 deal_lead 를 뺀 후보를 「새 소식」에 보여 주고, 매일/주간 Claude 작업이 원문 확인 후 반영.
3) python tools/daily_collect.py --check : 마지막 수집의 출처별 결과(candidates.json sources)를 보고, 48시간 넘게 못 받은 출처가 있으면 실패로 끝낸다.
"""
import datetime as dt, email.utils, hashlib, html, json, os, re, sys, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, 'data')
UA = 'Mozilla/5.0 (compatible; bio-deals-dealbook/1.0; +https://github.com/schung-pixel/bio-deals)'
SEC_UA = os.environ.get('SEC_UA', '').strip()  # SEC 는 실제 연락 이메일이 든 User-Agent 를 요구한다. 저장소 시크릿 SEC_UA 가 있을 때만 수집
TODAY = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) + dt.timedelta(hours=9)  # KST
LOG = []

def log(*a):
    s = ' '.join(str(x) for x in a); LOG.append(s); print(s)

def get(url, ua=UA, timeout=40):
    req = urllib.request.Request(url, headers={'User-Agent': ua, 'Accept': '*/*'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode('utf-8', 'replace')

def jget(url):
    return json.loads(get(url))

def text(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()

def load(name, default):
    p = os.path.join(DATA, name)
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else default

def save(name, obj):
    with open(os.path.join(DATA, name), 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, separators=(',', ':'))

# ---------- 1. FDA CDER ----------
STEMS = [  # (정규식, modality, mod_sub) 성분명 어미 기반 1차 분류. 주간 작업이 출처로 확정한다.
    (r'(vedotin|deruxtecan|govitecan|tirumotecan|mafodotin|ozogamicin|emtansine|soravtansine|tesirine|duocarmazine)', 'ADC', 'Unspecified'),
    (r'mab\b', 'Antibody', 'Monoclonal Antibody'),
    (r'(siran)$', 'RNA Therapeutics', 'siRNA/RNAi'),
    (r'(rsen|ersen)$', 'RNA Therapeutics', 'ASO'),
    (r'tide$', 'Peptide', 'Unspecified'),
    (r'(tinib|rafenib)$', 'Small Molecule', 'Kinase Inhibitor'),
    (r'(cept)$', 'Protein Therapeutic', 'Fusion Protein'),
    (r'(ase|alfa|beta)$', 'Protein Therapeutic', 'Unspecified'),
    (r'(gene|vec|parvovec)\b', 'Gene Therapy', 'Unspecified'),
    (r'(leucel|temcel)$', 'Cell Therapy', 'Unspecified'),
    (r'^(fluorine|gallium|technetium|lutetium|copper|zirconium|iodine|indium|flurpiridaz|piflufolastat)|\b(f ?18|ga ?68|lu ?177|cu ?64|tc ?99m)\b', 'Radiopharmaceutical', 'Unspecified'),
]

def guess_modality(generic, appl):
    g = generic.lower().strip()
    for pat, m, s in STEMS:
        if re.search(pat, g): return m, s
    if appl.startswith('BLA'): return 'Protein Therapeutic', 'Unspecified'
    return 'Small Molecule', 'Unspecified'

def openfda_info(brand, generic):
    out = {}
    for q in [f'products.brand_name:"{brand}"', f'openfda.generic_name:"{generic}"']:
        try:
            r = jget('https://api.fda.gov/drug/drugsfda.json?' + urllib.parse.urlencode({'search': q, 'limit': 5}))['results']
        except Exception:
            continue
        for a in r:
            orig = [s for s in a.get('submissions', []) if s.get('submission_type') == 'ORIG']
            if not orig: continue
            o = orig[0]
            out = {'appl': a.get('application_number', ''), 'sponsor': a.get('sponsor_name', ''),
                   'priority': (o.get('review_priority') or '').upper().startswith('PRIORITY')}
            return out
    return out

def pubchem(name):
    u = ('https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/' + urllib.parse.quote(name)
         + '/property/MolecularFormula,MolecularWeight,SMILES/JSON')
    try:
        p = jget(u)['PropertyTable']['Properties'][0]
    except Exception:
        return None
    mw = round(float(p['MolecularWeight']), 1)
    c = {'name': name, 'cid': p['CID'], 'formula': p['MolecularFormula'], 'mw': mw}
    smi = p.get('SMILES') or p.get('IsomericSMILES') or p.get('CanonicalSMILES')
    if smi and mw <= 2000: c['smiles'] = smi
    return c

def norm(s):
    return re.sub(r'[^a-z0-9]', '', (s or '').lower())

def fda_cder(fda):
    items = fda['items']
    have = {(norm(i['brand']), i['date']) for i in items} | {(norm(i['generic']), i['date']) for i in items}
    years = {TODAY.year} | ({TODAY.year - 1} if TODAY.month == 1 else set())
    added = []
    for y in sorted(years):
        url = f'https://www.fda.gov/drugs/novel-drug-approvals-fda/novel-drug-approvals-{y}'
        try:
            t = get(url)
        except Exception as e:
            log('FDA 표 실패', y, e); continue
        tb = re.search(r'<table.*?</table>', t, re.S)
        if not tb: log('FDA 표 없음', y); continue
        for row in re.findall(r'<tr.*?</tr>', tb.group(0), re.S)[1:]:
            c = [text(x) for x in re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)]
            if len(c) < 5: continue
            brand, generic, d, use = c[1], c[2], c[3], c[4]
            try:
                date = dt.datetime.strptime(d, '%m/%d/%Y').strftime('%Y-%m-%d')
            except ValueError:
                continue
            if (norm(brand), date) in have or (norm(generic), date) in have: continue
            if any(norm(brand) == norm(i['brand']) for i in items): continue
            info = openfda_info(brand, generic)
            appl = info.get('appl', '')
            mod, sub = guess_modality(generic, appl)
            rec = {'brand': brand, 'generic': generic.lower(), 'date': date, 'center': 'CDER',
                   'type': 'BLA' if appl.startswith('BLA') else 'NME',
                   'sponsor': info.get('sponsor') or '(확인 중)', 'indication': use,
                   'moa': '', 'modality': mod, 'mod_sub': sub, 'mod_src': url, 'src': url,
                   'designations': ['Priority'] if info.get('priority') else [], 'deals': [],
                   'origin': '불명', 'auto': True, 'added': TODAY.strftime('%Y-%m-%d') + ' 자동 수집'}
            if rec['type'] == 'NME' and mod in ('Small Molecule', 'Peptide', 'Radiopharmaceutical'):
                ch = [x for x in (pubchem(p.strip()) for p in re.split(r';| and |,', generic) if p.strip()) if x]
                if ch: rec['chem'] = ch
            added.append(rec); have.add((norm(brand), date))
            time.sleep(0.5)
    if added:
        mx = max(int(i['id'].split('-')[1]) for i in items)
        for n, r in enumerate(sorted(added, key=lambda r: r['date']), start=1):
            r['id'] = f"f{r['date'][:4]}{r['date'][5:7]}-{mx + n:03d}"
        items.extend(dict(sorted(r.items())) for r in added)
        items.sort(key=lambda r: r['date'], reverse=True)
    for i in items:
        if i.get('auto') and i.get('sponsor') == '(확인 중)':
            info = openfda_info(i['brand'], i['generic'])
            if info.get('sponsor'):
                i['sponsor'] = info['sponsor']; i['type'] = 'BLA' if info['appl'].startswith('BLA') else 'NME'
                if info.get('priority') and 'Priority' not in i['designations']: i['designations'].append('Priority')
                added.append(i)  # 변경 표시용
    log('FDA CDER 신규/보완', len(added), [r['brand'] for r in added])
    return added

# ---------- 2. 후보 ----------
DEAL_RX = re.compile(r'licen[cs]|collaborat|option to|partnership|exclusive rights|co-develop|strategic agreement|worldwide rights|acqui|merger|to buy|royalt|equity investment|strategic investment|commerciali[sz]ation rights', re.I)
INV_RX = re.compile(r'series [a-f]\b|seed|financing|crossover|private placement|pipe\b|raises?|closes? .* round|initial public offering|\bipo\b|prices? .* offering|public offering|registered direct', re.I)
EXCL_RX = re.compile(r'market (size|report|analysis)|delveinsight|research and markets|webinar|conference call|to present at|annual meeting|at-the-market|convertible (notes?|senior)', re.I)
KR_RX = re.compile(r'\b(south )?korea(n)?\b|seoul|incheon|seongnam|pangyo|songdo|\b(hanmi|yuhan|daewoong|chong kun dang|celltrion|samsung bio|sk bio|lg chem|alteogen|abl ?bio|ligachem|legochem|hk inno\.?n|genexine|voronoi|olix|orum|aprilbio|dong-?a|boryung|ildong|jw pharm|gc (biopharma|cell)|green cross|hugel|naibe?c|kaigene|abion|aimed bio|adel\b)', re.I)
AMT_RX = re.compile(r'(?:US)?\$\s?([\d.,]+)\s*(billion|million|bn|mn|m|b)\b', re.I)

def amounts(s):
    out = []
    for v, u in AMT_RX.findall(s):
        try:
            x = float(v.replace(',', ''))
        except ValueError:
            continue
        out.append(x * 1000 if u.lower() in ('billion', 'bn', 'b') else x)
    return out

# 12/20 거래 후보 오탐 정리(사용자 결정): 거래 단어는 제목에서만 찾고(요약에 acquired 가 나온 임상 기사 제외),
# 공모·증자 문구(Underwriters' Option to Purchase Additional Shares 등)는 투자로 보내고, 제약과 무관한 업종과 번역본은 뺀다.
DEAL_T_RX = re.compile(r"licen[cs]|collaborat|option to (?!purchase)|partnership|alliance|exclusive rights|co-develop|strategic agreement|worldwide rights|rights to|acqui|merger|to buy|\bbuys?\b|buy ?out|takeover|\bdeal\b|\bpact\b|\bbets?\b.{0,40}\bon\b|royalt|equity investment|strategic investment|commerciali[sz]ation rights", re.I)
OFFER_RX = re.compile(r"public offering|underwritten|underwriters|over-?allotment|purchase additional shares|private placement|registered direct|financings?\b|series [a-f]\b|\braises?\b|\bipo\b|initial public offering", re.I)
LIC_T_RX = re.compile(r"licen[cs]|collaborat|alliance|partnership|co-develop", re.I)
NONDRUG_RX = re.compile(r"cannabis|\bhemp\b|brew(er|ing|ery)|\bbeer\b|beverage|spirits|\bwine\b|tobacco|nicotine|cosmetic|pet food|restaurant", re.I)
FUND_RX = re.compile(r"\b(credit|venture|growth|royalty|evergreen) fund\b|closes? (of )?(its )?(\w+ )?fund\b|\bfund (i|ii|iii|iv|v|vi|vii)\b", re.I)
NONEN_RX = re.compile(r"\b(firman|acuerdo|licencia|signent|accord de|umow\w*|podpisuj\w*|licencyj\w*|vereinbarung|unterzeichne\w*|contrato|assinam|accordo|firmano)\b", re.I)

def classify(title, desc):
    s = f'{title} {desc}'
    if EXCL_RX.search(s) or NONEN_RX.search(title): return None
    amt = max(amounts(s) or [0])
    deal_t = bool(DEAL_T_RX.search(title)) and not NONDRUG_RX.search(s)
    if OFFER_RX.search(title) and not LIC_T_RX.search(title): deal_t = False  # 공모, 증자, 합병과 함께 발표한 자금 조달은 투자로
    if deal_t and amt >= 100: return 'deal', amt
    # 12/17 국내 기술수출 예외 수록: 한국 기업이 내준 거래는 금액이 작거나 비공개여도 후보로 남긴다(주간 작업이 stat_ex 로 수록)
    if deal_t and KR_RX.search(s): return 'deal_kr', amt or None
    if FUND_RX.search(title): return None  # 운용사 펀드 결성은 회사 투자 유치가 아님
    if INV_RX.search(s) and amt >= 100: return ('ipo' if re.search(r'initial public offering|\bipo\b', s, re.I) else 'invest'), amt
    return None

# 제목에 금액이 없는 거래 기사(deal_lead)와 Google News 결과는 신약과 관련된 낱말이 제목에 있어야 남긴다
DRUG_RX = re.compile(r"pharma|therap|\bbio(?!diesel|metric|fuel|gas|mass)|bio(tech|logics?|sciences?)\b|medicines?\b|\bdrugs?\b|antibod|bispecific|RNA\b|CAR-?T\b|oncolog|cancer|tumou?r|vaccin|inhibitor|agonist|\bgen(e|omic)\b|peptide|\bADCs?\b|\bT-?cell|cell therapy|molecul|conjugate|degrader|obesity|\bGLP-1|immunolog", re.I)
LEAD_T_RX = re.compile(r"licen[cs](e|es|ing) (agreement|deal|pact|option)|in-?licens|out-?licens|\blicenses\b|exclusive (global |worldwide )?(licen|rights|option)|option to acquire|exercise of option|exercises? .{0,30}option|collaborat|alliance|co-develop|worldwide rights|to acquire|acquires|acquisition of|to be acquired|merger agreement|\bbuys\b|to buy|buy ?out|\bpact\b|\bdeal\b|royalt", re.I)
LEAD_X_RX = re.compile(r"biosimilar|shareholder|stockholder|law firm|investigat|class action|clinical trial access|diagnos|device|software|distribution agreement|supply agreement|academy|universit|\bCDMO\b|manufactur|layoff|stock tracker|top .{0,30}stories|acquisition of shares|completes|closing of|biologics license application|\b[sn]?BLA\b|priority review|animal|veterinar|medical cannabis", re.I)

def lead(title):
    """금액이 제목과 요약에 없는 신약 거래 기사. 앱에는 보이지 않고 매일 등록 작업(cand_deals.py)만 원문으로 확인한다."""
    return bool(LEAD_T_RX.search(title) and DRUG_RX.search(title)) and not any(
        rx.search(title) for rx in (LEAD_X_RX, EXCL_RX, NONEN_RX, NONDRUG_RX, OFFER_RX, FUND_RX))

# 출처: (이름, RSS 주소들, Google News 검색어들, Google News 를 쓰는 때)
# always: RSS 가 최근 20건뿐이라 하루치가 밀려나는 보도자료 배포처. fallback: RSS 가 막혔을 때만.
# GlobeNewswire 와 Fierce 는 GitHub 서버의 접속을 막을 때가 많다(12/26 확인). 우회하지 않고 Google News 로 대신 받는다.
_W = ['"license agreement" therapeutics', 'collaboration therapeutics upfront', 'acquire therapeutics', '"exclusive license" pharmaceuticals']
SOURCES = [
    ('PR Newswire', ['https://www.prnewswire.com/rss/health-latest-news/biotechnology-list.rss',
                     'https://www.prnewswire.com/rss/health-latest-news/pharmaceuticals-list.rss'],
     ['site:prnewswire.com ' + q for q in _W], 'always'),
    ('GlobeNewswire', ['https://www.globenewswire.com/RssFeed/industry/4573-Biotechnology/feedTitle/GlobeNewswire%20-%20Industry%20News%20on%20Biotechnology',
                       'https://www.globenewswire.com/RssFeed/industry/4577-Pharmaceuticals/feedTitle/GlobeNewswire%20-%20Industry%20News%20on%20Pharmaceuticals'],
     ['site:globenewswire.com ' + q for q in _W], 'always'),
    ('Business Wire', [], ['site:businesswire.com ' + q for q in _W], 'always'),
    ('Endpoints', ['https://endpts.com/feed/'], ['site:endpoints.news'], 'fallback'),
    ('Fierce Biotech', ['https://www.fiercebiotech.com/rss/xml'], ['site:fiercebiotech.com'], 'fallback'),
    ('BioSpace', ['https://www.biospace.com/all-news.rss', 'https://www.biospace.com/deals.rss', 'https://www.biospace.com/press-releases.rss'],
     ['site:biospace.com (license OR acquire OR collaboration)'], 'fallback'),
]
GN_DAYS = 3

def gnews(name, query, span=None):
    """Google News RSS 검색. 요청이 몰리면 429 가 나므로 잠시 쉬고 두 번 더 시도한다."""
    q = query + (f' after:{span[0]} before:{span[1]}' if span else f' when:{GN_DAYS}d')
    url = 'https://news.google.com/rss/search?hl=en-US&gl=US&ceid=US:en&q=' + urllib.parse.quote(q)
    for k in range(3):
        try:
            root = ET.fromstring(get(url).encode('utf-8')); break
        except Exception:
            if k == 2: raise
            time.sleep(8 * (k + 1))
    out = []
    for it in root.iter('item'):
        src = (it.findtext('source') or '').strip()
        t = re.sub(r'\s+-\s+' + re.escape(src) + r'$', '', text(it.findtext('title') or '')) if src else text(it.findtext('title') or '')
        try:
            date = (email.utils.parsedate_to_datetime(it.findtext('pubDate')) + dt.timedelta(hours=9)).strftime('%Y-%m-%d')
        except (TypeError, ValueError):
            continue
        if not span and date < (TODAY - dt.timedelta(days=GN_DAYS + 1)).strftime('%Y-%m-%d'): continue  # 색인만 새로 된 옛 기사
        out.append({'title': t, 'url': (it.findtext('link') or '').strip(), 'desc': '', 'date': date, 'source': name, 'gn': 1})
    time.sleep(1.5)
    return out

def collect_sources():
    """출처별로 받아 (기사 목록, {이름: {via, n, err}}) 를 돌려준다."""
    raw, st = [], {}
    for name, feeds, queries, mode in SOURCES:
        got, via, errs = [], [], []
        for u in feeds:
            try:
                x = rss(name, u); got += x
                if x and 'RSS' not in via: via.append('RSS')
            except Exception as e:
                errs.append('RSS ' + str(e)[:60])
        if mode == 'always' or not got:
            for q in queries:
                try:
                    x = gnews(name, q); got += x
                    if x and 'Google News' not in via: via.append('Google News')
                except Exception as e:
                    errs.append('Google News ' + str(e)[:60])
        st[name] = {'via': ' + '.join(via), 'n': len(got), 'err': '; '.join(dict.fromkeys(errs))}
        log('출처', name, len(got), st[name]['via'] or '실패', st[name]['err']); raw += got
    # 뉴스 탭이 30분마다 모아 둔 해외 전문지 기사(Endpoints, STAT, BioPharma Dive, Fierce 등)
    cut = (TODAY - dt.timedelta(days=4)).strftime('%Y-%m-%d')
    fd = [{'title': x['title'], 'url': x['url'], 'desc': (x.get('d') or '')[:600], 'date': x['t'][:10], 'source': x['src']}
          for x in load('feed.json', {'items': []})['items'] if x.get('rg') == 'us' and x.get('t', '') >= cut]
    st['뉴스 탭 자료'] = {'via': 'feed.json', 'n': len(fd), 'err': '' if fd else '0건'}
    log('출처 뉴스 탭 자료', len(fd))
    return raw + fd, st

def rss(name, url):
    out = []
    root = ET.fromstring(get(url).encode('utf-8'))
    for it in root.iter('item'):
        te = it.find('title'); t = text(''.join(te.itertext())) if te is not None else ''
        if not t:
            m = re.search(r'/([a-z0-9-]{12,})/?$', it.findtext('link') or ''); t = m.group(1).replace('-', ' ') if m else ''
        l = (it.findtext('link') or '').strip()
        d = text(it.findtext('description') or '')[:600]; pd = it.findtext('pubDate') or ''
        try:
            date = dt.datetime.strptime(pd[:25].strip(), '%a, %d %b %Y %H:%M:%S').strftime('%Y-%m-%d')
        except ValueError:
            date = TODAY.strftime('%Y-%m-%d')
        out.append({'title': t, 'url': l, 'desc': d, 'date': date, 'source': name})
    return out

def sec_fts():
    out = []
    if not SEC_UA: log('SEC 건너뜀(SEC_UA 없음)'); return out
    start = (TODAY - dt.timedelta(days=3)).strftime('%Y-%m-%d'); end = TODAY.strftime('%Y-%m-%d')
    for q in ['"upfront payment" "license agreement"', '"upfront payment" "collaboration"', '"exclusive license" "milestone payments"']:
        u = 'https://efts.sec.gov/LATEST/search-index?' + urllib.parse.urlencode({'q': q, 'forms': '8-K,6-K', 'dateRange': 'custom', 'startdt': start, 'enddt': end})
        try:
            h = json.loads(get(u, ua=SEC_UA))['hits']['hits']
        except Exception as e:
            log('SEC 실패', str(e)[:80]); return out
        for x in h:
            s = x.get('_source', {}); cik = (s.get('ciks') or [''])[0]; adsh = x['_id'].split(':')[0]
            out.append({'title': ' / '.join(s.get('display_names') or [])[:200] + f" {s.get('form', '')} ({q})",
                        'url': f'https://www.sec.gov/Archives/edgar/data/{cik.lstrip("0")}/{adsh.replace("-", "")}/{x["_id"].split(":")[1]}',
                        'desc': '', 'date': s.get('file_date', end), 'source': 'SEC EDGAR'})
        time.sleep(0.5)
    log('SEC', len(out))
    return out

def cber(cand):
    y = TODAY.year
    url = f'https://www.fda.gov/vaccines-blood-biologics/development-approval-process-cber/{y}-biological-license-application-approvals'
    try:
        t = get(url)
    except Exception as e:
        log('CBER 실패', e); return []
    tb = re.search(r'<table.*?</table>', t, re.S)
    if not tb: return []
    out = []
    for row in re.findall(r'<tr.*?</tr>', tb.group(0), re.S)[1:]:
        c = [text(x) for x in re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)]
        if len(c) < 5: continue
        try:
            date = dt.datetime.strptime(c[-1].split()[0], '%m/%d/%Y').strftime('%Y-%m-%d')
        except ValueError:
            continue
        out.append({'kind': 'fda_cber', 'title': c[0], 'desc': c[1][:400], 'date': date, 'url': url, 'source': 'FDA CBER', 'amount_musd': None})
    return out

def candidates(fda):
    cand = load('candidates.json', {'updated': '', 'items': []})
    cand['items'] = [c for c in cand['items'] if c.get('title')]
    # 12/20: 바뀐 규칙으로 쌓인 RSS 후보를 다시 판정(공시, CBER 는 그대로)
    keep = []
    for c in cand['items']:
        if c.get('kind') in ('deal', 'deal_kr', 'invest', 'ipo'):
            k = classify(c['title'], c.get('desc', ''))
            if not k: continue
            c['kind'], c['amount_musd'] = k
        keep.append(c)
    cand['items'] = keep
    known = {c['url'] + c.get('title', '') for c in cand['items']} | {c['url'] for c in cand['items'] if c.get('kind') != 'fda_cber'}
    fda_names = {norm(i['brand']) for i in fda['items']}
    new = []
    for c in cber(cand):
        if norm(c['title'].split()[0]) in fda_names: continue
        if re.search(r'plasma|assay|blood group|reagent|\btest\b|cord blood|hpc|antibody to|nucleic acid|screening', c['title'] + ' ' + c['desc'][:120], re.I): continue
        if c['url'] + c['title'] not in known: new.append(c)
    raw, status = collect_sources()
    titles = {norm(c.get('title', '')) for c in cand['items']}
    for r in sorted(raw, key=lambda r: bool(r.get('gn'))):  # 같은 기사면 원문 주소가 있는 쪽을 남긴다
        t = norm(r['title'])
        if not t or r['url'] in known or t in titles: continue
        k = classify(r['title'], r['desc'])
        if k and r.get('gn') and k[0] != 'deal_kr' and not DRUG_RX.search(r['title']) and r['source'] in ('PR Newswire', 'GlobeNewswire', 'Business Wire'): k = None  # 배포처 검색에는 다른 업종이 섞임
        if not k and lead(r['title']): k = ('deal_lead', None)
        if not k: continue
        titles.add(t)
        new.append({'kind': k[0], 'title': r['title'], 'desc': r['desc'][:300], 'date': r['date'], 'url': r['url'], 'source': r['source'], 'amount_musd': k[1]})
        known.add(r['url'])
    for r in sec_fts():
        if r['url'] in known: continue
        new.append({'kind': 'deal_lead', **r, 'amount_musd': None}); known.add(r['url'])
    for c in new:
        c['id'] = 'c' + hashlib.md5((c['url'] + c['title']).encode()).hexdigest()[:10]
        c['found'] = TODAY.strftime('%Y-%m-%d')
    cut = (TODAY - dt.timedelta(days=45)).strftime('%Y-%m-%d')
    cand['items'] = sorted([c for c in cand['items'] + new if c.get('found', c['date']) >= cut], key=lambda c: c['date'], reverse=True)
    cand['updated'] = TODAY.strftime('%Y-%m-%d %H:%M KST')
    old = cand.get('sources', {}); now = cand['updated']
    cand['sources'] = {n: {**v, 'ok': now if v['n'] else old.get(n, {}).get('ok', ''), 'since': old.get(n, {}).get('since', now)} for n, v in status.items()}
    log('후보 신규', {k: sum(c['kind'] == k for c in new) for k in sorted({c['kind'] for c in new})}, '누적', len(cand['items']))
    return cand, new

def main():
    fda = load('fda.json', {'items': []})
    added = fda_cder(fda)
    cand, new = candidates(fda)
    if added:
        save('fda.json', fda)
        try:
            sys.path.insert(0, HERE); import render_chem; render_chem.main(os.path.join(DATA, 'fda.json'))
        except Exception as e:
            log('구조 렌더 실패', e)
        sw = os.path.join(ROOT, 'sw.js'); s = open(sw, encoding='utf-8').read()
        s = re.sub(r"const VERSION\s*=\s*'[^']*'", f"const VERSION = 'dealbook-{TODAY:%Y-%m-%d}-auto'", s, count=1)
        open(sw, 'w', encoding='utf-8').write(s)
    save('candidates.json', cand)  # 새 후보가 없어도 출처별 결과를 남긴다
    with open(os.environ.get('GITHUB_STEP_SUMMARY', os.devnull), 'a') as f:
        f.write('\n'.join(LOG) + '\n')

def check():
    """출처별 마지막 결과. 이번에 못 받았으면 경고, 48시간 넘게 못 받았으면 실행을 실패로 표시한다."""
    bad = 0; now = TODAY
    for n, v in load('candidates.json', {}).get('sources', {}).items():
        last = dt.datetime.strptime((v.get('ok') or v['since'])[:16], '%Y-%m-%d %H:%M')
        down = not v['n']; old = down and now - last > dt.timedelta(hours=48); bad += old
        if down: print(f"::{'error' if old else 'warning'}::거래 후보 출처 접속 실패: {n} (마지막 성공 {v.get('ok') or '없음'}) {v['err']}")
        else: print(f"{n}: {v['n']}건, {v['via']}{', 일부 실패 ' + v['err'] if v['err'] else ''}")
    return 1 if bad else 0

if __name__ == '__main__':
    sys.exit(check() if '--check' in sys.argv else main())
