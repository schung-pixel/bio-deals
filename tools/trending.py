"""뉴스 탭 트렌딩: 최근 72시간 안에 서로 다른 매체 3곳 이상이 다룬 회사, 물질을 찾아 기사들을 사건 단위로 묶는다.

- 고유명사 사전: data/deals.json 의 licensor/licensee(영문)와 lr_ko/le_ko(국문), data/invest.json 의 company 를 별칭으로 쓴다.
- 사전 밖 고유명사: 물질 코드(ABL001, HS-20122), INN 어미(-mab, -nib 등), 영문 제목의 대문자 단어를 함께 본다.
- news_feed.py 가 feed.json 을 쓰기 직전에 compute(items, now) 를 불러 "trend" 로 저장한다.
"""
import json
import re
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
WINDOW_H = 72  # 12/6 48시간에서 늘림: 주말에는 48시간이면 기사 수가 적어 상자가 비었음
MIN_SRC = 3
MAX_TREND = 10

# 같은 회사 계열 매체는 한 곳으로 센다
FAMILY = {"Fierce Biotech": "Fierce", "Fierce Pharma": "Fierce", "FiercePharma": "Fierce", "FierceBiotech": "Fierce"}

# 사전에 없는 국문, 영문 별칭(빅파마 위주). 왼쪽이 표시 이름
EXTRA = {
    "Sanofi": ["사노피"], "Pfizer": ["화이자"], "Novartis": ["노바티스"], "Roche": ["로슈", "Genentech", "제넨텍"],
    "Merck": ["머크", "MSD"], "AstraZeneca": ["아스트라제네카"], "GSK": ["GSK", "글락소스미스클라인"], "Eli Lilly": ["Lilly", "일라이 릴리", "릴리"],
    "Johnson & Johnson": ["J&J", "얀센", "Janssen", "존슨앤드존슨"], "Bristol Myers Squibb": ["BMS", "Bristol Myers", "브리스톨마이어스"],
    "AbbVie": ["애브비"], "Amgen": ["암젠"], "Gilead": ["길리어드"], "Novo Nordisk": ["Novo", "노보 노디스크", "노보노디스크"],
    "Bayer": ["바이엘"], "Boehringer Ingelheim": ["Boehringer", "베링거인겔하임", "베링거"], "Takeda": ["다케다"], "Daiichi Sankyo": ["다이이찌산쿄"],
    "Astellas": ["아스텔라스"], "Regeneron": ["리제네론"], "Vertex": ["버텍스"], "Biogen": ["바이오젠"], "Moderna": ["모더나"], "BioNTech": ["바이오엔텍"],
    "Shionogi": ["시오노기"], "Otsuka": ["오츠카"], "Eisai": ["에자이"], "Summit Therapeutics": ["Summit"], "Akeso": ["아케소"],
    "FDA": ["FDA", "식품의약국"],
}

STOP = set("""
a an the and or of for in on at to by with from as is are was were be been new first after over into amid more than its it this that
fda phase trial trials data study results drug drugs biotech pharma pharmaceutical pharmaceuticals therapeutics bio inc corp company companies
deal deals ceo cfo cso chief news briefing plus update updates report reports q&a why how what who stat endpoints fierce biopharma dive
us u.s. eu uk china chinese korea korean japan india europe european trump rfk kennedy hhs cms congress senate house
kras egfr her2 glp pd-1 tslp il-23 adc car-t mrna sirna
ai ipo m&a series round funding billion million cancer disease patients therapy treatment approval approves approved
monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october november december
""".split())

CODE_RX = re.compile(r"\b(?:[A-Z]{1,6}-?\d{2,6}[A-Z]?|[A-Z]{2,6}-[A-Z]?\d{1,5})\b")
INN_RX = re.compile(r"\b[a-z]{3,}(?:mab|nib|lisib|ciclib|cept|tide|glutide|stat|siran|rsen|parib|vec|cel|gene|degib|tinib|zumab|ximab|umab|bart|mig|sertib|lutamide|platin|taxel)\b", re.I)
CAP_RX = re.compile(r"\b([A-Z][a-zA-Z0-9]+(?:[ -][A-Z][a-zA-Z0-9]+){0,2})\b")
NOT_CODE = re.compile(r"^(?:COVID-19|Q[1-4]|H[12]|FY\d+|CY\d+|PD-?1|PD-?L1|IL-?\d+|HER2|GLP-?1|CAR-?T|BCMA|KRAS|EGFR|ADC|\d+)$", re.I)


def _norm(s):
    return re.sub(r"[^0-9a-z가-힣]+", "", s.lower())


def build_dict():
    """별칭 → 표시 이름"""
    alias = {}
    def add(name, *aka):
        name = (name or "").strip()
        if not name:
            return
        for a in (name, *aka):
            a = (a or "").strip()
            if not a:
                continue
            k = _norm(a)
            if len(k) < 3 and not re.search(r"[가-힣]{2}", a):
                continue
            if re.search(r"[가-힣]", a) and len(k) < 3:
                continue
            if k in STOP:
                continue
            alias.setdefault(k, (name, a))
    for canon, akas in EXTRA.items():
        add(canon, *akas)
    try:
        for d in json.loads((DATA / "deals.json").read_text(encoding="utf-8")).get("deals", []):
            for en, ko in ((d.get("licensor"), d.get("lr_ko")), (d.get("licensee"), d.get("le_ko"))):
                en = re.sub(r"\s*\(.*?\)", "", en or "").strip()
                for part in re.split(r"\s*[/;]\s*", en):
                    add(part, ko)
    except (OSError, ValueError):
        pass
    try:
        for x in json.loads((DATA / "invest.json").read_text(encoding="utf-8")).get("items", []):
            add(x.get("company"))
    except (OSError, ValueError):
        pass
    return alias


def _spaced(low):
    # 영문 비교용: 기호를 빼고 단어 사이를 한 칸으로
    return re.sub(r"[^0-9a-z]+", " ", low)


KSTOP = set("""제약 바이오 신약 치료제 개발 임상 기업 회사 대표 시장 국내 글로벌 확대 추진 선정 발표 공개 진행 기대 강화 가속 확보 성공 결과 협력 계약 체결 위해 통해 관련 대한 이번 올해 내년 지난""".split())


def _content_tokens(title, ents):
    t = title
    for n in ents.values():
        t = t.replace(n, " ")
    out = set()
    for w in re.findall(r"[A-Za-z]{4,}", t):
        w = w.lower()
        if w not in STOP:
            out.add(w[:6])
    for w in re.findall(r"[가-힣]{2,}", t):
        w = re.sub(r"(으로|에서|에게|하고|까지|부터|이며|이고|했다|한다|하는|하며|에도|과의|와의|으로써|은|는|이|가|을|를|의|에|와|과|도|로)$", "", w)
        if len(w) >= 2 and w not in KSTOP:
            out.add(w)
    for n in re.findall(r"\d+(?:\.\d+)?", t):
        if len(n) >= 2:
            out.add("#" + n)
    return out


def compute(items, now):
    alias = build_dict()
    # 영문 별칭은 공백 형태로도 찾도록 다시 정리
    en_alias = {}
    for k, name in alias.items():
        if not re.search(r"[가-힣]", k):
            en_alias[k] = name
    since = (now - timedelta(hours=WINDOW_H)).strftime("%Y-%m-%dT%H:%M")
    recent = [x for x in items if x.get("t", "") >= since]
    art_ents = {}
    ent_src = defaultdict(set)
    ent_name = {}
    for x in recent:
        ents = {}
        sp = " " + _spaced(x["title"].lower()) + " "
        nt = _norm(x["title"])
        for k, (name, surf) in alias.items():
            if re.search(r"[가-힣]", k):
                if k in nt:
                    ents[_norm(name)] = surf
            else:
                words = _spaced(surf.lower())
                if len(k) >= 3 and (" " + words.strip() + " ") in sp:
                    ents[_norm(name)] = surf
        for m in CODE_RX.findall(x["title"]):
            if not NOT_CODE.match(m):
                ents[_norm(m)] = m
        for m in INN_RX.findall(x["title"]):
            ents[_norm(m)] = m.lower()
        if not re.search(r"[가-힣]", x["title"]):
            for m in CAP_RX.findall(x["title"]):
                w = m.strip()
                k = _norm(w)
                if len(k) >= 4 and k not in STOP and not all(t.lower() in STOP for t in w.replace("-", " ").split()):
                    ents.setdefault(k, w)
        art_ents[x["id"]] = ents
        fam = FAMILY.get(x["src"], x["src"])
        for k, n in ents.items():
            ent_src[k].add(fam)
            ent_name.setdefault(k, n)
    byid0 = {x["id"]: x for x in recent}
    hot = {k for k, s in ent_src.items() if len(s) >= MIN_SRC}
    # FDA 처럼 늘 등장하는 기관명은 단독으로는 묶지 않음
    hot.discard("fda")
    # 기사끼리 같은 트렌딩 고유명사를 공유하면 한 사건으로 묶음
    parent = {}
    def find(a):
        while parent.get(a, a) != a:
            a = parent[a]
        return a
    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra
    by_ent = defaultdict(list)
    for aid, ents in art_ents.items():
        for k in ents:
            if k in hot:
                by_ent[k].append(aid)
    # 같은 고유명사만으로는 다른 소식(인사, 다른 계약)이 섞이므로, 고유명사를 공유하면서 제목 내용도 겹칠 때만 잇는다
    toks = {aid: _content_tokens(byid0[aid]["title"], art_ents[aid]) for aid in art_ents}
    hangul = {aid: bool(re.search(r"[가-힣]", byid0[aid]["title"])) for aid in art_ents}
    for k, aids in by_ent.items():
        for i, a in enumerate(aids):
            for b in aids[i + 1:]:
                shared_hot = len([e for e in art_ents[a] if e in hot and e in art_ents[b]])
                need = 2 if (hangul[a] or hangul[b]) else 1  # 영문 제목은 짧아 한 단어만 겹쳐도 같은 소식인 경우가 많음
                if shared_hot >= 2 or len(toks[a] & toks[b]) >= need:
                    union(a, b)
    groups = defaultdict(list)
    for aids in by_ent.values():
        for a in aids:
            groups[find(a)].append(a)
    byid = {x["id"]: x for x in recent}
    out = []
    for root, aids in groups.items():
        aids = sorted(set(aids), key=lambda a: byid[a]["t"], reverse=True)
        fams = sorted({FAMILY.get(byid[a]["src"], byid[a]["src"]) for a in aids})
        if len(fams) < MIN_SRC:
            continue
        cnt = defaultdict(int)
        surf = defaultdict(lambda: defaultdict(int))
        for a in aids:
            for k, sf in art_ents[a].items():
                if k in hot:
                    cnt[k] += 1
                    surf[k][sf] += 1
        keys = sorted(cnt, key=lambda k: (-cnt[k], -len(ent_src[k]), len(ent_name[k])))
        nm = lambda k: max(surf[k].items(), key=lambda kv: (kv[1], -len(kv[0])))[0]
        label_keys = [keys[0]] + [k for k in keys[1:2] if cnt[k] == len(aids)]
        out.append({
            "label": ", ".join(nm(k) for k in label_keys),
            "keys": [nm(k) for k in keys[:5]],
            "n": len(fams),
            "srcs": fams,
            "ids": aids,
            "t": byid[aids[0]]["t"],
        })
    out.sort(key=lambda g: (g["n"], len(g["ids"]), g["t"]), reverse=True)
    return out[:MAX_TREND]


if __name__ == "__main__":
    from datetime import datetime
    from zoneinfo import ZoneInfo
    feed = json.loads((DATA / "feed.json").read_text(encoding="utf-8"))
    res = compute(feed["items"], datetime.now(ZoneInfo("Asia/Seoul")))
    byid = {x["id"]: x for x in feed["items"]}
    for g in res:
        print(f"[{g['n']}곳 {len(g['ids'])}건] {g['label']}  ({', '.join(g['srcs'])})")
        for a in g["ids"][:6]:
            print("    -", byid[a]["src"], "|", byid[a]["title"][:80])
