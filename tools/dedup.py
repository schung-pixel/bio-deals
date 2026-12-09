"""뉴스 탭 중복 기사 묶기: 같은 사건을 서로 다른 매체가 제목만 바꿔 낸 기사를 찾아 대표 1건만 남긴다.

- 기사를 지우지 않고 대표가 아닌 기사에 "dup": 대표 id 를 붙인다(트렌딩 매체 수, 읽음, 별표는 그대로). 앱은 dup 기사를 목록에서 숨긴다.
- 같은 사건 판정(오탐을 줄이는 쪽으로 보수적으로):
  1) 서로 다른 매체(Fierce Biotech/Pharma 는 한 곳), 같은 언어(한글 제목끼리, 영문 제목끼리), 게시 시각 36시간 이내
  2) 고유명사(회사, 물질 사전, 물질 코드, INN) 1개 이상 공유. 사전에 없는 국내 회사는 제목 첫 단어가 같으면 인정
  3) 고유명사 + 내용 단어(숫자 포함) 겹침이 3개 이상이고, 짧은 쪽 제목의 60% 이상
  4) 대표 기사와 직접 비교만 한다(연쇄로 묶지 않음). 같은 매체 기사는 한 묶음에 1건만(같은 매체의 후속 기사는 별개로 둠)
- 대표는 영향력 순서(TPRI, 앱과 같음), 같으면 먼저 나온 기사.
"""
import re
from datetime import datetime

import trending as T

WINDOW_H = 36
MIN_SHARED = 3
MIN_RATIO = 0.6
TPRI = ["Endpoints", "STAT", "Fierce Biotech", "Fierce Pharma", "BioPharma Dive", "바이오스펙테이터", "데일리팜",
        "히트뉴스", "메디파나뉴스", "더바이오", "팜뉴스", "KoreaBiomed", "바이오타임즈"]
PARTICLE = re.compile(r"(으로|에서|에게|은|는|이|가|을|를|의|에|와|과|도|로)$")


def _pri(src):
    return TPRI.index(src) if src in TPRI else 99


def _ents(title, alias):
    e = {}
    sp = " " + T._spaced(title.lower()) + " "
    nt = T._norm(title)
    for k, (name, surf) in alias.items():
        if re.search(r"[가-힣]", k):
            if k in nt:
                e[T._norm(name)] = surf
        else:
            w = T._spaced(surf.lower()).strip()
            if len(k) >= 3 and " " + w + " " in sp:
                e[T._norm(name)] = surf
    for m in T.CODE_RX.findall(title):
        if not T.NOT_CODE.match(m):
            e[T._norm(m)] = m
    for m in T.INN_RX.findall(title):
        e[T._norm(m)] = m.lower()
    return e


def _head(title):
    # 국내 제목 첫 단어(대개 주어 회사명). 머리표([속보] 등)와 따옴표는 뺌
    t = re.sub(r"^\s*(\[[^\]]*\]|【[^】]*】)\s*", "", title)
    m = re.match(r"[\s'\"‘“]*([0-9A-Za-z가-힣]+)", t)
    if not m:
        return None
    w = PARTICLE.sub("", m.group(1))
    return w if len(w) >= 2 else None


def mark(items):
    """items(최신순 리스트)의 각 항목에 dup 을 붙이거나 뗀다. 숨긴 건수를 돌려준다."""
    alias = T.build_dict()
    info = {}
    for x in items:
        x.pop("dup", None)
        title = x.get("title", "")
        e = _ents(title, alias)
        quoted = set()
        for m in re.findall(r"[‘'\"“]([^’'\"”]{2,20})[’'\"”]", title):
            quoted.add("q:" + T._norm(m))
        toks = T._content_tokens(title, e) | quoted
        try:
            dt = datetime.fromisoformat(x["t"])
        except (KeyError, ValueError):
            continue
        han = bool(re.search(r"[가-힣]", title))
        info[x["id"]] = (set(e), set(e) | toks, han, dt, T.FAMILY.get(x["src"], x["src"]), _head(title) if han else None)
    order = sorted((x for x in items if x["id"] in info), key=lambda x: (_pri(x["src"]), x["t"]))
    groups = []  # [대표 id, 매체 집합]
    hidden = 0
    for x in order:
        e, s, han, dt, fam, head = info[x["id"]]
        best, best_r = None, 0
        for g in groups:
            if fam in g[1]:
                continue
            ge, gs, ghan, gdt, gfam, ghead = info[g[0]]
            if ghan != han or abs((gdt - dt).total_seconds()) > WINDOW_H * 3600:
                continue
            if not (e & ge) and not (head and head == ghead):
                continue
            shared = len(s & gs)
            r = shared / max(1, min(len(s), len(gs)))
            if shared >= MIN_SHARED and r >= MIN_RATIO and r > best_r:
                best, best_r = g, r
        if best:
            x["dup"] = best[0]
            best[1].add(fam)
            hidden += 1
        else:
            groups.append([x["id"], {fam}])
    return hidden


if __name__ == "__main__":
    import json
    feed = json.loads((T.DATA / "feed.json").read_text(encoding="utf-8"))
    n = mark(feed["items"])
    byid = {x["id"]: x for x in feed["items"]}
    print("숨김", n, "/", len(feed["items"]))
    for x in feed["items"]:
        if x.get("dup"):
            r = byid[x["dup"]]
            print(f"{r['src']}: {r['title'][:50]}  <=  {x['src']}: {x['title'][:50]}")
