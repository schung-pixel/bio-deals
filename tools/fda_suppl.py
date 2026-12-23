"""FDA 적응증 추가(효능 보완) 승인 수집 (토큰 없이 GitHub Actions에서 실행)

openFDA drugsfda 에서 SUPPL + submission_class_code EFFICACY + 승인(AP) 건을 모아
data/fda_suppl.json 에 쓴다. 앱은 fda.json(신규 승인)과 합쳐 승인 탭에 「적응증 추가」 행으로 보여 주고,
통계, KPI 는 신규 승인만 센다.

- 범위: 2015-01-01 이후 승인. 환경변수 SUPPL_SINCE(YYYY-MM-DD)로 다시 받을 시작일을 줄 수 있음
  (기본: 이미 받은 파일이 있으면 최근 120일만 다시 확인).
- CDER 소관(NDA, 치료용 BLA)만. CBER(백신, 세포, 유전자) 보완 승인은 openFDA 에 없음.
- 사람이 채운 필드(indication, hl, trial, change, moa 등)는 다시 받아도 덮어쓰지 않음(MANUAL).
- 적응증 문구는 openFDA 에 없어 승인 서신(PDF)의 승인 내용 문장을 ind_en 으로 뽑는다(fda_letter.py, 한 번에 SUPPL_LETTERS 건,
  기본 200). 서신에서 못 얻으면 승인 라벨의 최근 주요 변경 항목(ind_src rmc)이나 적응증(ind_src ind)을 넣는다. 한국어 indication 은 Claude 작업이나 수동으로 채운다(앱은 indication 이 없으면 ind_en 을 보여 줌).
"""
import datetime as dt, io, json, os, re, sys, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from daily_collect import guess_modality, norm, get, log  # noqa: E402
import fda_label, fda_letter  # noqa: E402

ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, 'data')
OUT = os.path.join(DATA, 'fda_suppl.json')
START = '2015-01-01'
MANUAL = {'indication', 'hl', 'trial', 'change', 'moa', 'modality', 'mod_sub', 'mod_src', 'origin',
          'designations', 'deals', 'parent', 'note', 'src', 'sponsor_ko', 'ind_src'}
API = 'https://api.fda.gov/drug/drugsfda.json?'


def ymd(s):
    return f'{s[:4]}-{s[4:6]}-{s[6:8]}' if s and len(s) == 8 else ''


def fetch(q, skip):
    url = API + urllib.parse.urlencode({'search': q, 'limit': 1000, 'skip': skip})
    for i in range(4):
        try:
            return json.loads(get(url, timeout=90))
        except urllib.error.HTTPError as e:
            if e.code == 404: return {'results': []}
            log('openFDA 오류', e.code, q, skip)
        except Exception as e:
            log('openFDA 오류', e, q, skip)
        time.sleep(3 * (i + 1))
    raise RuntimeError('openFDA 실패: ' + q)


def apps_between(a, b):
    """a~b(YYYYMMDD) 사이에 EFFICACY 보완 제출이 있는 신청 전부."""
    q = (f'submissions.submission_class_code:"EFFICACY" AND '
         f'submissions.submission_status_date:[{a} TO {b}]')
    out, skip = [], 0
    while True:
        r = fetch(q, skip)
        res = r.get('results', [])
        out += res
        total = r.get('meta', {}).get('results', {}).get('total', 0)
        skip += len(res)
        if not res or skip >= total or skip >= 25000: break
        time.sleep(0.4)
    return out


def letter_sentence(url, subno):
    """승인 서신 PDF 에서 자기 보완 번호의 승인 내용 문장을 뽑는다(fda_letter.py)."""
    from pypdf import PdfReader
    url = url.split(';')[0].split(',')[0].strip()
    if not url.lower().endswith('.pdf'): url += 'ltr.pdf'
    url = url.replace(' ', '%20')
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; bio-deals-dealbook/1.0)'})
    with urllib.request.urlopen(req, timeout=60) as r:
        pdf = PdfReader(io.BytesIO(r.read()))
    return fda_letter.change(' '.join((pg.extract_text() or '') for pg in pdf.pages[:3]), subno)


def fill_moa(items):
    """작용기전, 모달리티 빈칸을 성분별 표(tools/fda_moa.json)로 채운다. 새 성분은 표에 한 줄 더하면 된다."""
    moa = json.load(open(os.path.join(HERE, 'fda_moa.json'), encoding='utf-8'))
    n = 0
    for i in items:
        m = moa.get((i.get('generic') or '').strip().lower())
        if m and not i.get('moa'):
            i['moa'], i['modality'], i['mod_sub'] = m; n += 1
    return n


def title(s):
    s = (s or '').strip()
    return s if not s.isupper() else ' '.join(w.capitalize() if len(w) > 3 or not w.isalpha() else w.capitalize() for w in s.split())


def main():
    today = (dt.datetime.utcnow() + dt.timedelta(hours=9)).date()
    old = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {'items': []}
    by_id = {i['id']: i for i in old['items']}
    since = os.environ.get('SUPPL_SINCE') or (START if not by_id else str(today - dt.timedelta(days=120)))
    since = max(since, START)
    fda = json.load(open(os.path.join(DATA, 'fda.json'), encoding='utf-8'))['items']
    par_b = {norm(i['brand']): i for i in fda if not i.get('supp')}
    par_g = {norm(i['generic']): i for i in fda if not i.get('supp')}

    # 연도(또는 남은 기간) 단위로 나눠 받음: skip 25000 한도 회피
    spans = []
    for y in range(int(since[:4]), today.year + 1):
        for a, b in ((f'{y}0101', f'{y}0630'), (f'{y}0701', f'{y}1231')):
            a = max(a, since.replace('-', ''))
            if a <= b: spans.append((a, b))
    seen = {}
    for a, b in spans:
        for app in apps_between(a, b):
            seen[app.get('application_number')] = app
        log('기간', a, b, '누적 신청', len(seen))

    n_new = n_upd = 0
    for appl, app in seen.items():
        if not appl or appl.startswith('ANDA'): continue
        subs = app.get('submissions', [])
        orig = sorted([s for s in subs if s.get('submission_type') == 'ORIG' and s.get('submission_status') == 'AP'],
                      key=lambda s: s.get('submission_status_date', ''))
        first = ymd(orig[0]['submission_status_date']) if orig else ''
        prods = app.get('products', []) or [{}]
        of = app.get('openfda', {}) or {}
        brand = title(prods[0].get('brand_name') or (of.get('brand_name') or [''])[0])
        generic = ((of.get('generic_name') or [''])[0] or
                   '; '.join(x.get('name', '') for x in prods[0].get('active_ingredients', []))).lower()
        sponsor = title(app.get('sponsor_name', ''))
        par = par_b.get(norm(re.sub(r'\(.*?\)', '', brand))) or par_g.get(norm(generic))
        for s in subs:
            if s.get('submission_type') != 'SUPPL' or s.get('submission_class_code') != 'EFFICACY': continue
            if s.get('submission_status') != 'AP': continue
            d = ymd(s.get('submission_status_date', ''))
            if d < since: continue
            sid = f"s{re.sub(r'[^0-9]', '', appl)}-{s.get('submission_number', '0')}"
            docs = s.get('application_docs', []) or []
            letter = next((x.get('url') for x in docs if (x.get('type') or '').lower() == 'letter'), '')
            label = next((x.get('url') for x in docs if (x.get('type') or '').lower() == 'label'), '')
            kind = 'sBLA' if appl.startswith('BLA') else 'sNDA'
            rec = {'id': sid, 'supp': 1, 'date': d, 'center': 'CDER', 'type': kind,
                   'appl': appl, 'subno': s.get('submission_number', ''),
                   'cls': s.get('submission_class_code_description', ''),
                   'brand': brand, 'generic': generic, 'sponsor': sponsor, 'first': first,
                   'letter': letter, 'label': label,
                   'priority': (s.get('review_priority') or '').upper().startswith('PRIORITY')}
            if par:
                rec['parent'] = par['id']
            cur = by_id.get(sid)
            if cur:
                for k, v in rec.items():
                    if k in MANUAL and cur.get(k): continue
                    cur[k] = v
                n_upd += 1
                continue
            src_par = par or {}
            mod, sub = (src_par.get('modality'), src_par.get('mod_sub')) if src_par else guess_modality(generic, appl)
            rec.update({'indication': '', 'ind_todo': 1, 'modality': mod, 'mod_sub': sub,
                        'moa': src_par.get('moa', ''), 'origin': src_par.get('origin', '불명'),
                        'designations': ['Priority'] if rec['priority'] else [], 'deals': [],
                        'src': letter or f'https://www.accessdata.fda.gov/scripts/cder/daf/index.cfm?event=overview.process&ApplNo={re.sub(r"[^0-9]", "", appl)}',
                        'added': f'{today} 자동 수집'})
            by_id[sid] = rec
            n_new += 1
    # 수동으로 먼저 넣은 행(id 끝 -m)은 openFDA 에 같은 신청, 같은 날 건이 들어오면 사람이 쓴 필드를 옮기고 지움
    for mid in [k for k in by_id if k.endswith('-m')]:
        m = by_id[mid]
        twin = next((x for x in by_id.values() if not x['id'].endswith('-m') and x['date'] == m['date']
                     and (x.get('appl') == m.get('appl') or norm(x.get('brand')) == norm(m.get('brand')))), None)
        if twin:
            for k in MANUAL | {'indication'}:
                if m.get(k): twin[k] = m[k]
            twin.pop('ind_todo', None)
            del by_id[mid]
    lim = int(os.environ.get('SUPPL_LETTERS') or 200)
    # 내용을 못 얻은 건은 다섯 번까지 다시 시도(서신이 라벨보다 늦게 올라오는 일이 있음). 라벨에서 얻은 문구는 서신이 나오면 바꿈
    todo = [i for i in sorted(by_id.values(), key=lambda r: r['date'], reverse=True)
            if not i.get('indication') and (i.get('letter') or i.get('label')) and i.get('ind_try', 0) < 5
            and (not i.get('ind_en') or i.get('ind_src') in ('rmc', 'ind'))]
    n_l = 0
    for i in todo[:lim]:
        t = ''
        if i.get('letter'):
            try:
                t = letter_sentence(i['letter'], i.get('subno'))
            except Exception as e:
                log('서신 실패', i['id'], e)
        if t:
            i['ind_en'] = t; i.pop('ind_src', None); i.pop('ind_try', None)
        else:
            i['ind_try'] = i.get('ind_try', 0) + 1
            if i.get('label') and not i.get('ind_en'):
                try:
                    t, k = fda_label.label_change(fda_label.pdf_text(i['label']), i['date'])
                    if t: i['ind_en'], i['ind_src'] = t, k
                except Exception as e:
                    log('라벨 실패', i['id'], e)
        n_l += 1
        time.sleep(0.3)
    log('작용기전 채움', fill_moa(by_id.values()))
    log('서신 문장', n_l, '남은 건', max(0, len(todo) - lim),
        '추출 성공', sum(1 for i in by_id.values() if i.get('ind_en')))
    items = sorted(by_id.values(), key=lambda r: (r['date'], r['id']), reverse=True)
    cls = {}
    for i in items: cls[i.get('cls', '')] = cls.get(i.get('cls', ''), 0) + 1
    json.dump({'updated': str(today), 'since': START, 'items': [dict(sorted(i.items())) for i in items]},
              open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    log('적응증 추가 승인', len(items), '새로', n_new, '갱신', n_upd, '분류', cls)


if __name__ == '__main__':
    main()
