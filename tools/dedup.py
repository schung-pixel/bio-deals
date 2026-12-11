"""뉴스 탭 중복 기사 묶기: 같은 사건을 서로 다른 매체가 제목만 바꿔 낸 기사를 찾아 대표 1건만 남긴다.

- 기사를 지우지 않고 대표가 아닌 기사에 "dup": 대표 id 를 붙인다(트렌딩 매체 수, 읽음, 별표는 그대로). 앱은 dup 기사를 목록에서 숨긴다.
- 같은 사건 판정(오탐을 줄이는 쪽으로 보수적으로):
  1) 서로 다른 매체(Fierce Biotech/Pharma 는 한 곳), 같은 언어(한글 제목끼리, 영문 제목끼리), 게시 시각 36시간 이내
  2) 고유명사(회사, 물질 사전, 물질 코드, INN) 1개 이상 공유. 사전에 없는 국내 회사는 제목 첫 단어가 같으면 인정
  3) 다음 중 하나: 고유명사 + 내용 단어 겹침 3개 이상이고 짧은 제목의 60% 이상 / 제목 2글자 단위 겹침(짧은 쪽 기준) 60% 이상 /
     제목 50% 이상 + 제목과 요약 앞 200자 겹침(자카드) 15% 이상 / 제목 30% 이상 + 요약 35% 이상
  4) 대표와 같은 고유명사를 다룬 기사만, 묶음 안 어느 기사와든 3)을 만족하면 합류. 같은 매체 기사끼리는 제목 70% 이상이면서 요약 40% 이상일 때만. 제목의 날짜(12월 10일 등)가 서로 다르면 묶지 않음
  (12/11 보강: 처음 규칙은 제목 단어가 정확히 같아야 해서 조사, 표기 차이(2,700/2700, 아론티어와/아론티어)로 놓치고,
   같은 매체 기사가 이미 묶음에 있으면 다른 기사를 못 넣어 중복이 남았음)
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
    if not re.search(r"[가-힣]", title):  # 영문 제목: 사전 밖 회사명(Halia, Voyager 등)도 대문자 단어로 잡음
        for w in re.findall(r"\b[A-Z][a-zA-Z0-9]{3,}\b", title):
            k = T._norm(w)
            if k not in T.STOP and k not in ("stat", "phase", "with", "from", "after"):
                e.setdefault(k, w)
    return e


def _head(title):
    # 국내 제목 첫 단어(대개 주어 회사명). 머리표([속보] 등)와 따옴표는 뺌
    t = re.sub(r"^\s*(\[[^\]]*\]|【[^】]*】)\s*", "", title)
    m = re.match(r"[\s'\"‘“]*([0-9A-Za-z가-힣]+)", t)
    if not m:
        return None
    w = PARTICLE.sub("", m.group(1))
    return w if len(w) >= 2 else None


def _bigrams(s):
    # 한글은 2글자 단위로 잘라 조사, 띄어쓰기 차이에 강하게. 숫자의 천 단위 쉼표는 뺌(2,700 = 2700)
    s = re.sub(r"(?<=\d),(?=\d)", "", s.lower())
    out = set()
    for w in re.findall(r"[가-힣]+|[a-z0-9]+", s):
        if "가" <= w[0] <= "힣":
            out |= {w[i:i + 2] for i in range(len(w) - 1)}
        elif len(w) >= 2:
            out.add(w)
    return out


def _sim(a, b):
    """(제목 겹침 비율, 제목+요약 앞부분 겹침 비율). 짧은 제목(4개 미만)은 0"""
    ta, tb = a["tb"], b["tb"]
    t = len(ta & tb) / min(len(ta), len(tb)) if min(len(ta), len(tb)) >= 4 else 0
    la, lb = a["lb"], b["lb"]
    l = len(la & lb) / len(la | lb) if a["hasd"] and b["hasd"] else 0
    return t, l


DATE_RX = re.compile(r"(\d{1,2})월\s*(\d{1,2})일|\((\d{1,2})/(\d{1,2})\)")


def _same(a, b, strict=False):
    if a["dates"] and b["dates"] and not (a["dates"] & b["dates"]):
        return False  # [주가] 12월 10일 / 12월 11일 처럼 날짜만 다른 연재물
    shared = len(a["s"] & b["s"])
    r = shared / max(1, min(len(a["s"]), len(b["s"])))
    t, l = _sim(a, b)
    if strict:  # 같은 매체 기사끼리는 거의 같은 글일 때만
        return t >= 0.7 and l >= 0.4
    return (shared >= MIN_SHARED and r >= MIN_RATIO) or t >= 0.6 or (t >= 0.5 and l >= 0.15) or (t >= 0.3 and l >= 0.35)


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
        d = (x.get("d") or "")[:200]
        info[x["id"]] = {"e": set(e), "s": set(e) | toks, "han": han, "dt": dt, "fam": T.FAMILY.get(x["src"], x["src"]),
                         "head": _head(title) if han else None, "tb": _bigrams(title), "lb": _bigrams(title + " " + d), "hasd": bool(d),
                         "dates": {m for m in DATE_RX.findall(title)}}
    order = sorted((x for x in items if x["id"] in info), key=lambda x: (_pri(x["src"]), x["t"]))
    groups = []  # [대표 id, 묶인 id 목록]
    hidden = 0
    for x in order:
        a = info[x["id"]]
        best = None
        for g in groups:
            rep = info[g[0]]
            if rep["han"] != a["han"] or abs((rep["dt"] - a["dt"]).total_seconds()) > WINDOW_H * 3600:
                continue
            if not (a["e"] & rep["e"]) and not (a["head"] and a["head"] == rep["head"]):
                continue  # 대표와 같은 회사, 물질을 다뤄야 함
            # 묶음 안 어느 기사와든 같은 사건이면 합류(대표와 제목 표현이 많이 달라도 잡히게)
            if any(_same(a, info[m], strict=info[m]["fam"] == a["fam"]) for m in g[1]):
                best = g
                break
        if best:
            x["dup"] = best[0]
            best[1].append(x["id"])
            hidden += 1
        else:
            groups.append([x["id"], [x["id"]]])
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
