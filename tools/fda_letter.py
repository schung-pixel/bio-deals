"""FDA 보완 승인 서신 글에서 「무엇을 승인했는지」 문장을 뽑는다(fda_suppl.py 가 씀).

한 서신에 보완이 여러 건 묶여 있으면 자기 보완 번호(subno)에 해당하는 부분만 고른다.
"""
import re

VERB = (r'(?:provid(?:es?|ing|ed)(?: for)?|propos(?:es?|ing|ed)|supports?|seeks?|expands?|revis(?:es?)|adds?|updates?|requests?|'
        r'includes?|contains?|converts?|extends?|modif(?:y|ies))')
ENDS = re.compile(r'(?:APPROVAL\s*(?:&|AND)\s*LABELING|[Ww]e have completed (?:our|the) review|WAIVER OF|CONTENT OF LABELING|'
                  r'We (?:also )?(?:acknowledge|remind|note)|This (?:new|supplemental)[^.]{0,60}application, as amended|'
                  r'(?:It|They) (?:is|are) approved|Reference is (?:also )?made)')
NUM = re.compile(r'(?:\bS\s?-\s?|\b[Ss]upplements?\s*(?:[Nn]o\.?|#)?\s*|\bs(?:NDA|BLA)s?\s+(?:S-)?)0*(\d{1,4})\b(?!/|,\s*20\d\d)')


def unshift(t):
    """글꼴 표가 29칸 밀린 PDF('3OHDVH UHIHU' = 'Please refer')를 되돌린다."""
    if '3OHDVH' not in t: return t
    return ''.join(chr(ord(c) + 29) if 3 <= ord(c) <= 97 and c not in '\n\r\f ' else ' ' if c.isspace() else c for c in t)


def clean(t):
    t = unshift(t or '')
    # 기호 글꼴의 글머리표와 ≥ 를 보통 글자로, 일부 낱말만 29칸 밀린 경우도 되돌림
    t = t.replace('\uf0b7', '•').replace('\uf0a7', '•').replace('\uf0b3', '≥')
    t = re.sub(r'[!-~]*[\x0e-\x1b][!-~\x0e-\x1b]*', lambda m: ''.join(chr(ord(c) + 29) if ord(c) <= 97 else c for c in m.group()), t)
    t = re.sub(r'\s+', ' ', t)
    t = re.sub(r'U\.? ?S\.? Food (?:and|&) Drug Administration.{0,120}?www\.fda\.gov', ' ', t)
    t = re.sub(r'Reference ID: ?\d+', ' ', t)
    t = re.sub(r'(?:N|B)(?:DA|LA) \d{6}/ ?S-? ?\d+(?:[^.]{0,80})? Page \d+(?: of \d+)?', ' ', t)
    return re.sub(r'\s+', ' ', t).replace('\u00ad', '-').strip()


def cut(s, n=700):
    s = s.strip(' ;,.:•-–')
    if len(s) <= n: return s
    k = s[:n]
    p = max(k.rfind('. '), k.rfind('; '))
    return (k[:p] if p > n * .5 else k[:k.rfind(' ')] + ' …').strip(' ;,')


def tidy(s):
    s = re.sub(r'^(?:for|to|the following(?: changes| revisions)?:?)\s+', '', s.strip(' :;,.•-–'), flags=re.I) if s else ''
    s = re.sub(r'[\s;,•(]*(?:\b(?:and|as well as)\s+)?(?:for\s+)?(?:s?(?:NDA|BLA)s?\s*\d{5,6})?\s*[/(]*\s*$', '', s)
    s = re.sub(r'\s*(?:;|,)?\s*and$', '', s.strip(' ;,.•'))
    return cut(s)


def body(t):
    """'Please refer to' 뒤에서 승인 문단 앞까지."""
    m = re.search(r'(?:Please|received and)\s+refer', t)
    if not m: return ''
    r = t[m.start():]
    # 첫 동사 뒤의 끝 표지까지
    v = re.search(r'(?:suppl\w+|application\w*|license|submission|sNDAs?|sBLAs?|(?:S-?|Supplement )\d+\)?|”|"|:)[^.;]{0,160}?\b' + VERB + r'\b', r, re.I)
    if not v: return ''
    e = ENDS.search(r, v.end())
    return r[:e.start()] if e else r[:v.end() + 1200]


def extract(text, subno=''):
    r = body(clean(text))
    if not r: return ''
    sub = str(subno or '').lstrip('0')
    marks = [(m.start(), m.end(), m.group(1).lstrip('0')) for m in NUM.finditer(r)]
    own = []
    first = re.search(r'\b(?:provid(?:es?|ing|ed)|propos(?:es?|ing|ed))\b', r, re.I)
    fpos = first.start() if first else 0
    if sub and len({n for _, _, n in marks}) > 1:
        for i, (a, b, n) in enumerate(marks):
            if n != sub: continue
            nx = next((x for x, _, k in marks[i + 1:] if k != sub), len(r))
            seg = r[b:nx]
            if a < fpos and not re.search(r'\b(?:provid|propos)', seg, re.I): continue
            v = re.search(r'\b' + VERB + r'\b(?:\s+(?:for|to))?', seg, re.I)
            if v and len(seg) - v.end() > 25: own.append(seg[v.end():] if re.match('provid|propos', v.group(), re.I) else seg[v.start():])
            elif not v and re.match(r'\s*[):–-]', seg) and len(seg.strip()) > 40 and not re.search(r'dated|submitted under', seg[:80]):
                own.append(re.sub(r'^[\s):–-]+', '', seg))
    if own:
        s = max(own, key=len)
    else:
        v = re.search(r'\bprovid(?:es?|ing|ed)\s+for\b|\bpropos(?:es?|ing|ed)\b(?:\s+(?:to|for))?|\bprovides?\b', r, re.I)
        if v: s = r[v.end():]
        else:
            v = re.search(r'(?:application\w*|license|sNDAs?|sBLAs?|supplements?)\b[^.;]{0,60}?\b(' + VERB + r')\b', r)
            if not v: return ''
            s = r[v.start(1):]
    # 뒤에 붙은 다른 보완의 머리말, 다음 단락 제거
    s = re.split(r'\b(?:Prior Approval|“Prior Approval”|This “?Prior|Changes Being Effected)\b[^.]{0,80}$', s)[0]
    return tidy(s)


BOIL = re.compile(r'CBE supplement|Changes Being Effected|content of labeling \[21|action letter|Microsoft Word|MS Word|SPL (?:files|Standard)|marked-\s?up copy', re.I)
PART = re.compile(r'^(?:or\b|and (?:o |Ibrance|for the|active |complicated |Community)|(?:Written )?request\b)', re.I)


def change(text, subno=''):
    """extract() 결과에서 상투 문구와 앞이 잘린 조각을 거른다. 쓸 수 없으면 빈 값."""
    s = extract(text, subno)
    m = BOIL.search(s)
    if m:
        k = s[:m.start()]
        s = k[:k.rfind('. ')] if m.start() > 100 and '. ' in k else ''
    if PART.match(s): return ''
    s = re.sub(r'^and\s+(?:•\s*)?', '', s)
    s = re.sub(r'\s+\d+\.$', '', s).strip(' ;,.•')
    return s if len(s) >= 25 else ''
