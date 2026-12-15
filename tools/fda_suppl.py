"""FDA 적응증 추가(효능 보완) 승인 수집 (토큰 없이 GitHub Actions에서 실행)

openFDA drugsfda 에서 SUPPL + submission_class_code EFFICACY + 승인(AP) 건을 모아
data/fda_suppl.json 에 쓴다. 앱은 fda.json(신규 승인)과 합쳐 승인 탭에 「적응증 추가」 행으로 보여 주고,
통계, KPI 는 신규 승인만 센다.

- 범위: 2015-01-01 이후 승인. 환경변수 SUPPL_SINCE(YYYY-MM-DD)로 다시 받을 시작일을 줄 수 있음
  (기본: 이미 받은 파일이 있으면 최근 120일만 다시 확인).
- CDER 소관(NDA, 치료용 BLA)만. CBER(백신, 세포, 유전자) 보완 승인은 openFDA 에 없음.
- 사람이 채운 필드(indication, hl, trial, change, moa 등)는 다시 받아도 덮어쓰지 않음(MANUAL).
- 적응증 문구는 openFDA 에 없어 비워 두고(ind_todo), Claude 작업이나 수동으로 채운다.
"""
import datetime as dt, json, os, re, sys, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from daily_collect import guess_modality, norm, get, log  # noqa: E402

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
        par = par_b.get(norm(brand)) or par_g.get(norm(generic))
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
    items = sorted(by_id.values(), key=lambda r: (r['date'], r['id']), reverse=True)
    cls = {}
    for i in items: cls[i.get('cls', '')] = cls.get(i.get('cls', ''), 0) + 1
    json.dump({'updated': str(today), 'since': START, 'items': [dict(sorted(i.items())) for i in items]},
              open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    log('적응증 추가 승인', len(items), '새로', n_new, '갱신', n_upd, '분류', cls)


if __name__ == '__main__':
    main()
