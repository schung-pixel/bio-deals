"""미국 처방정보(PI) 영문 요약 수집 → data/fda_label.json

딜북 승인 탭에서 한국어 처방정보 요약(data/fdapi.json)이 없는 신청(주로 2020년 이전에 처음 승인된 약의 적응증 추가 건)에
라벨 맨 앞 요약부(Highlights)와 작용기전(12.1), 임상시험(14) 앞부분을 영문 그대로 보여 주기 위한 파일이다.

- 신청(appl) 하나에 한 항목. 모양은 fdapi.json 과 같고 raw:1 로 구분한다(앱의 처방정보 탭이 그대로 그림).
- 출처: accessdata.fda.gov 의 승인 라벨 PDF(Highlights), openFDA drug/label(12.1, 14, 없으면 다른 항목도).
- GitHub Actions(fda-suppl.yml)에서 fda_suppl.py 다음에 실행. 새 신청이거나 더 새로운 라벨이 나온 신청만 한 번에 LABEL_MAX 건(기본 40) 받는다.
"""
import io, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), 'data')
OUT = os.path.join(DATA, 'fda_label.json')
HEADS = ['RECENT MAJOR CHANGES', 'INDICATIONS AND USAGE', 'DOSAGE AND ADMINISTRATION', 'DOSAGE FORMS AND STRENGTHS',
         'CONTRAINDICATIONS', 'WARNINGS AND PRECAUTIONS', 'ADVERSE REACTIONS', 'DRUG INTERACTIONS', 'USE IN SPECIFIC POPULATIONS']
SEC_KO = [('Boxed Warning', '박스형 경고'), ('Indications and Usage', '적응증'), ('Dosage and Administration', '용법과 용량'),
          ('Dosage Forms and Strengths', '제형과 함량'), ('Contraindications', '금기'), ('Warnings and Precautions', '경고와 주의사항')]
UA = {'User-Agent': 'Mozilla/5.0 (compatible; bio-deals-dealbook/1.0)'}


def norm(t):
    t = t.replace('\u00ad', '-').replace('\x0c', '\n').replace('\u2212', '-')
    t = re.sub(r'[\uf0b7\uf0a7\u25cf\u25aa\u2022\uf02d\u00b7]|(?<=\n)\x01', '•', t)
    t = re.sub(r'[\x00-\x08\x0b\x0e-\x1f\ue000-\uf8ff]', '', t)
    return re.sub(r'[ \t\xa0]+', ' ', t)


def highlights(t):
    t = norm(t)
    i = t.find('HIGHLIGHTS OF PRESCRIBING')
    if i < 0: return None
    t = t[i:]
    e = re.search(r'See (?:section )?17 for|FULL PRESCRIBING INFORMATION: ?CONTENTS|\n ?Revised: ?\d', t)
    rv = re.search(r'Revised: ?(\d{1,2}) ?/ ?(\d{4})', t)
    t = t[:e.start() if e else min(len(t), 9000)]
    pos = []
    for h in HEADS:
        m = re.search(r'\n[ \-–—_\.]*' + h.replace(' ', r'\s+') + r'[ \-–—_\.]*(?=\n)', t)
        if m: pos.append((m.start(), m.end(), h))
    pos.sort()
    o = {h: t[b:pos[k + 1][0] if k + 1 < len(pos) else len(t)] for k, (a, b, h) in enumerate(pos)}
    m = re.search(r'\n ?((?:BOXED )?WARNINGS?:[\s\S]+?)See full prescribing information for (?:the )?complete\s+boxed\s+warning\.?([\s\S]*)$',
                  t[:pos[0][0]] if pos else '')
    if m: o['BOXED'] = '• ' + re.sub(r'\s+', ' ', m.group(1)).strip() + '\n' + m.group(2)
    if rv: o['rev'] = f'{rv.group(2)}-{int(rv.group(1)):02d}'
    return o


def mixed(t, h):
    """두 단으로 짠 요약부가 줄 단위로 섞여 나왔는지. 섞였으면 문장이 뒤엉켜 쓸 수 없다."""
    ks = [k for k in h if k in HEADS]
    if ks != [k for k in HEADS if k in ks]: return True
    if not {'INDICATIONS AND USAGE', 'DOSAGE AND ADMINISTRATION', 'ADVERSE REACTIONS'} <= set(ks): return True
    i = norm(t); i = i[i.find('HIGHLIGHTS OF PRESCRIBING'):][:9000]
    return len(re.findall(r'\w[^\n•]*[a-z.)][^\n•]*•', i)) >= 4


def items(s, cap=1800):
    s = re.sub(r'\n ?-+ ?(?=\n)', '\n', s or '')
    s = re.sub(r'To report\s+SUSPECTED[\s\S]*?(?:medwatch\S*|1088)\.?', '', s, flags=re.I)
    s = re.sub(r'(?:^|\n) ?(?:or|and) (?:www|http)\S*(?:medwatch|fda\.gov)\S*', '\n', s, flags=re.I)
    s = re.sub(r'Reference ID: ?\d+|This label may not be the latest[\s\S]*?drugsatfda', '', s)
    s = re.sub(r'(\w)-\s*\n\s*(?=[a-z])', r'\1-', s)
    out, cur = [], ''
    for l in (l.strip() for l in s.split('\n')):
        if not l: continue
        if re.match(r'^(•|o |\d\) )', l):
            if cur: out.append(cur)
            cur = l.lstrip('•').strip()
        elif re.search(r'\((?:\d+(?:\.\d+)?(?:[,;\s–-]+(?:and )?)?)+\)\.?$', cur) and re.match(r'[A-Z]', l):
            out.append(cur); cur = l
        else:
            cur = (cur + ' ' + l).strip()
    if cur: out.append(cur)
    r, n = [], 0
    for x in out:
        x = re.sub(r'\s*\((?:(?:see )?\d+(?:\.\d+)*(?:[,;\s–-]|and)*)+\)', '', x)
        x = re.sub(r'\s*\b(?:or|and|at)?\s*(?:https?://)?www\.\s?fda\.\s?gov/\s?(?:safety/)?medwatch\S*', '', x, flags=re.I)
        x = re.sub(r'\s+([.,;:])', r'\1', re.sub(r'\s+', ' ', x)).strip(' -–_')
        if len(x) < 3 or re.match(r'These highlights do not include', x): continue
        if n + len(x) > cap:
            if n < cap * .5: r.append(trim(x, cap - n))
            r.append('… 이하 원문 참조'); break
        r.append(x); n += len(x)
    return r


def trim(s, n):
    s = re.sub(r'\s+', ' ', s or '').strip()
    if len(s) <= n: return s
    k = s[:n]; p = max(k.rfind('. '), k.rfind('; '))
    return (k[:p + 1] if p > n * .5 else k[:k.rfind(' ')]) + ' …'


def sec(lab, key, n, head=''):
    """openFDA 라벨 항목 글. 맨 앞 번호와 제목은 뺀다."""
    v = (lab or {}).get(key)
    if not v: return ''
    s = re.sub(r'\s+', ' ', ' '.join(v)).strip()
    s = re.sub(r'^\s*\d+(?:\.\d+)?\s+' + head + r'\s*:?\s*', '', s, flags=re.I) if head else s
    s = re.sub(r'\s*\[\s*see [^\]]{0,160}\]|\s*\(\s*(?:see )?\d+(?:\.\d+)*(?:\s*,\s*\d+(?:\.\d+)*)*\s*\)', '', s, flags=re.I)
    return trim(s, n)


def entry(appl, brand, label_url, text, lab):
    """라벨 PDF 글(text)과 openFDA 라벨(lab)로 한 항목을 만든다. 둘 다 못 쓰면 None."""
    h = highlights(text) if text else None
    h = h if h and not mixed(text, h) else {}
    g = lambda k, cap=1800: items(h.get(k, ''), cap)
    one = lambda key, n, head: [x] if (x := sec(lab, key, n, head)) else []
    e = {'id': appl, 'raw': 1, 'brand': brand}
    e['ind'] = g('INDICATIONS AND USAGE') or one('indications_and_usage', 1400, r'INDICATIONS?\s*(?:AND|&)\s*USAGE')
    ds = g('DOSAGE AND ADMINISTRATION') or one('dosage_and_administration', 1600, r'DOSAGE\s*(?:AND|&)\s*ADMINISTRATION')
    if ds: e['dose'] = {'sections': [{'h': '용법과 용량', 'items': ds}]}
    f = g('DOSAGE FORMS AND STRENGTHS', 600)
    if f and ds: e['dose']['sections'].append({'h': '제형과 함량', 'items': f})
    ae = g('ADVERSE REACTIONS', 1200) or one('adverse_reactions', 1400, r'ADVERSE REACTIONS')
    if ae: e['ae'] = {'sections': [{'h': '주요 이상반응', 'items': ae}]}
    bx = g('BOXED', 1200) or one('boxed_warning', 1200, r'')
    if bx: e['boxed'] = bx
    c = g('CONTRAINDICATIONS', 900) or one('contraindications', 900, r'CONTRAINDICATIONS')
    if c: e['contra'] = c
    w = g('WARNINGS AND PRECAUTIONS', 2200) or one('warnings_and_cautions', 2000, r'WARNINGS AND PRECAUTIONS') or one('warnings', 1800, r'WARNINGS')
    if w: e['warn'] = [{'h': '경고와 주의사항', 'items': w}]
    d = g('DRUG INTERACTIONS', 1200) or one('drug_interactions', 1200, r'DRUG INTERACTIONS')
    if d: e['inter'] = d
    sp = g('USE IN SPECIFIC POPULATIONS', 1200) or one('use_in_specific_populations', 1200, r'USE IN SPECIFIC POPULATIONS')
    if sp: e['special'] = [{'h': '특수 집단', 'items': sp}]
    pk = sec(lab, 'pharmacokinetics', 900, r'Pharmacokinetics')
    if pk: e['pk'] = [{'h': '약동학(12.3 앞부분)', 'text': pk}]
    m = sec(lab, 'mechanism_of_action', 900, r'Mechanism of Action')
    if m: e['moa_l'] = m
    t = sec(lab, 'clinical_studies', 2200, r'CLINICAL STUDIES')
    if t: e['cs'] = t
    if not any(k in e for k in ('dose', 'ae', 'warn', 'moa_l', 'cs')) and not e['ind']: return None
    sid = (lab or {}).get('set_id')
    rev = h.get('rev') or ''
    if not h and lab: rev = f"{lab.get('effective_time', '')[:4]}-{lab.get('effective_time', '')[4:6]}"
    e['label'] = {'rev': rev, 'url': label_url if h or not sid else f'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={sid}'}
    if sid and h: e['label']['dm'] = f'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={sid}'
    e['pdf'] = label_url
    return {k: v for k, v in e.items() if v}


def label_change(text, date):
    """승인 서신에서 내용을 못 뽑은 보완 건: 그때 승인된 라벨의 「최근 주요 변경」 항목(승인 전 4개월 안), 없으면 적응증.
    (글, 출처 구분) 을 돌려준다. 출처 구분: rmc = 변경 항목, ind = 라벨 적응증."""
    h = highlights(text) if text else None
    if not h or mixed(text, h): return '', ''
    y, m = int(date[:4]), int(date[5:7])
    out = []
    for t, mm, yy in re.findall(r'(.+?)\s+([\dxX]{1,2})\s?/\s?(20\d\d)', re.sub(r'\s+', ' ', h.get('RECENT MAJOR CHANGES', ''))):
        if mm.isdigit() and not 0 <= (y - int(yy)) * 12 + m - int(mm) <= 4 or not mm.isdigit() and int(yy) != y: continue
        t = re.sub(r'\s*\((?:\d+(?:\.\d+)*[,;\s–-]*(?:and )?)+\)', '', t).strip(' ,;•-')
        if len(t) > 3 and t not in out: out.append(t)
    if out:
        j = trim('; '.join(out), 500)
        for a, b in SEC_KO: j = re.sub(a, b, j, flags=re.I)
        return j, 'rmc'
    i = items(h.get('INDICATIONS AND USAGE', ''), 700)
    return (trim(' '.join(i), 700), 'ind') if i else ('', '')


def first_url(u):
    u = (u or '').split(';')[0].split(',')[0].strip().replace(' ', '%20')
    return u.replace('http://', 'https://', 1)


def pdf_text(url, pages=3):
    from pypdf import PdfReader
    with urllib.request.urlopen(urllib.request.Request(first_url(url), headers=UA), timeout=60) as r:
        pdf = PdfReader(io.BytesIO(r.read()))
    return '\n'.join((p.extract_text() or '') for p in pdf.pages[:pages])


def openfda(appl, brand):
    for q in (f'openfda.application_number:"{appl}"', f'openfda.brand_name.exact:"{brand.upper()}"' if brand else ''):
        if not q: continue
        try:
            u = 'https://api.fda.gov/drug/label.json?' + urllib.parse.urlencode({'search': q, 'limit': 5, 'sort': 'effective_time:desc'})
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r:
                res = json.loads(r.read()).get('results', [])
            if 'brand_name' in q:  # 성분명을 그대로 제품명으로 쓰는 약은 다른 회사 라벨이 잡히므로 뺌
                res = [x for x in res if bkey(brand)[:7] not in bkey((x.get('openfda', {}).get('generic_name') or [''])[0])]
            if res: return next((x for x in res if x.get('mechanism_of_action')), res[0])
        except urllib.error.HTTPError as e:
            if e.code != 404: print('openFDA', appl, e.code)
        except Exception as e:
            print('openFDA', appl, e)
        time.sleep(1.6)
    return None


def bkey(v):
    return re.sub(r'[^a-z0-9]', '', re.sub(r'\(.*?\)', '', (v or '').lower()))


def todo_list(suppl, have, pi):
    """한국어 요약이 없거나 다른 제품(예: Wegovy 와 Ozempic) 것을 빌려 쓰는 신청의 최신 라벨. pi = {승인 id: 제품명}."""
    best = {}
    for x in sorted(suppl, key=lambda x: x['date']):
        a = x.get('appl')
        if not a: continue
        c = best.setdefault(a, {'brand': x['brand'], 'pdf': '', 'date': ''})
        if x.get('label'): c.update(pdf=first_url(x['label']), date=x['date'], brand=x['brand'])
        c['par'] = x.get('parent') in pi and bkey(pi[x['parent']]) == bkey(x['brand'])
    return [(a, c) for a, c in best.items() if not c['par'] and (a not in have or (c['pdf'] and have[a].get('pdf') != c['pdf']))]


def main():
    suppl = json.load(open(os.path.join(DATA, 'fda_suppl.json'), encoding='utf-8'))['items']
    kr = {x['id'] for x in json.load(open(os.path.join(DATA, 'fdapi.json'), encoding='utf-8'))['items']}
    pi = {x['id']: x.get('brand') for x in json.load(open(os.path.join(DATA, 'fda.json'), encoding='utf-8'))['items'] if x['id'] in kr}
    have = {x['id']: x for x in json.load(open(OUT, encoding='utf-8'))['items']} if os.path.exists(OUT) else {}
    todo = todo_list(suppl, have, pi)
    n = 0
    for a, c in todo[:int(os.environ.get('LABEL_MAX') or 40)]:
        try:
            t = pdf_text(c['pdf']) if c['pdf'] else ''
        except Exception as e:
            print('라벨 실패', a, e); t = ''
        e = entry(a, c['brand'], c['pdf'], t, openfda(a, c['brand']))
        if e: have[a] = e; n += 1
        time.sleep(1.6)
    if n: save(have)
    print('처방정보 원문', len(have), '갱신', n, '남은 신청', max(0, len(todo) - n))


def save(have):
    json.dump({'items': [have[k] for k in sorted(have)]}, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))


if __name__ == '__main__':
    main()
