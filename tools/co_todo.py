#!/usr/bin/env python3
"""투자 상세 회사 해설(data/co_briefs.json) 보조 도구. 회사 단위로 쓰고, 투자 의미만 투자 건마다 따로 쓴다.
  python3 tools/co_todo.py list [개수]    해설이 없거나 새 투자의 「투자 의미」가 빠진 신약 회사를 최근 투자 순으로 JSON 출력(투자 이력, 출처, 비교값 포함)
  python3 tools/co_todo.py add new.json   {회사 이름:{facts,co,asset,src,inv:{투자 id:[문단]}}} 또는 {회사 이름:{skip:사유}} 를 검사해 합침
  python3 tools/co_todo.py left           남은 회사 수
"""
import datetime, json, os, re, statistics, sys
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
BP = os.path.join(R, "co_briefs.json")
inv = json.load(open(os.path.join(R, "invest.json"), encoding="utf-8"))["items"]
B = json.load(open(BP, encoding="utf-8")) if os.path.exists(BP) else {}
for k in ("co", "inv", "skip"):
    B.setdefault(k, {})
by = {}
for x in sorted(inv, key=lambda x: x["date"], reverse=True):
    if x.get("sector", "신약") == "신약" and x["date"] >= "2021":
        by.setdefault(x["company"], []).append(x)


def need(c):  # 회사 해설이 없거나, 뒤에 등록된 투자의 「투자 의미」가 없는 회사
    return c not in B["skip"] and (c not in B["co"] or any(x["id"] not in B["inv"] for x in by[c]))


todo = [c for c in by if need(c)]
MIN_N = 5  # 비교 투자가 이보다 적으면 중앙값을 내지 않음


def grp(x):  # 라운드 묶음: Seed, Series A, Series B ..., IPO, 그 밖은 유형
    m = re.match(r"(Seed|Series [A-Z])", x["round"] or "")
    return "IPO" if x["type"] == "IPO" else m.group(1) if m else x["type"]


def comp(x):  # 같은 라운드 묶음, 같은 단계, 투자 연도 전후 2년의 조달액 중앙값(자기 회사 제외)
    y = x["year"]
    v = [z["amount_usd"] for z in inv if z["company"] != x["company"] and z.get("amount_usd") and grp(z) == grp(x)
         and z["stage"] == x["stage"] and abs(z["year"] - y) <= 2 and z.get("sector", "신약") == "신약"]
    r = {"기준": f"{grp(x)}, {x['stage']}, {y - 2}~{y + 2}년", "n": len(v)}
    if len(v) >= MIN_N:
        r["중앙값"] = round(statistics.median(v), 1)
    else:
        r["쓰지 않음"] = "비교 부족"
    return r


RK = "id date type round amount_usd amount_krw lead investors valuation_pre valuation_post valuation_note exchange ticker use_of_proceeds stage outcome note qa".split()
CK = "about country lead_asset modality mod_sub area pipeline platform".split()


def keep(x, ks):
    return {k: x[k] for k in ks if x.get(k) not in (None, "", [])}


def view(c):
    r = by[c]
    v = {"company": c, **keep(r[0], CK)}
    v["rounds"] = [{**keep(x, RK), "comp": comp(x)} for x in r]
    if c in B["co"]:  # 새 투자만 추가된 회사: 이미 쓴 해설을 함께 보여 줌
        v["기존 해설"] = {**B["co"][c], "inv": {x["id"]: B["inv"][x["id"]] for x in r if x["id"] in B["inv"]}}
        v["새 투자"] = [x["id"] for x in r if x["id"] not in B["inv"]]
    v["src"] = list(dict.fromkeys(u for x in r for u in (x.get("sources") or []) + (x.get("co_src") or [])))[:8]
    return v


def check(c, b):
    if c not in by:
        return ["없는 회사"]
    if "skip" in b:
        return []
    bad = []
    paras = b.get("co", []) + b.get("asset", []) + [p for v in b.get("inv", {}).values() for p in v]
    if not b.get("co") or not all(isinstance(t, str) and t.strip() for t in paras):
        bad.append("빈 문단")
    facts = b.get("facts", [])
    if not 2 <= len(facts) <= 6 or not all(len(f) == 2 and f[1] for f in facts):
        bad.append("facts 2~6줄")
    if not b.get("inv") or set(b["inv"]) - {x["id"] for x in by[c]}:
        bad.append("inv 는 이 회사의 투자 id 로")
    t = " ".join(paras)
    if re.search(r"달러|습니다|[·—–]", t + " ".join(f[1] for f in facts)):
        bad.append("금지 표기(달러, 합쇼체, 가운뎃점, 대시)")
    if not 250 <= len(t) <= 2400:
        bad.append(f"분량 {len(t)}자")
    src = b.get("src", [])
    if len(src) < 2 or not all(len(s) == 2 and s[1].startswith("http") for s in src):
        bad.append("실제로 읽은 출처 2개 이상 필요")
    return bad


cmd = sys.argv[1] if len(sys.argv) > 1 else "left"
if cmd == "list":
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    print(json.dumps([view(c) for c in todo[:n]], ensure_ascii=False, indent=1))
elif cmd == "add":
    new = json.load(open(sys.argv[2], encoding="utf-8"))
    bad = [f"{c}: {m}" for c, b in new.items() for m in check(c, b)]
    if bad:
        sys.exit("\n".join(bad))
    kst = datetime.timezone(datetime.timedelta(hours=9))
    today = datetime.datetime.now(kst).strftime("%Y-%m-%d")
    for c, b in new.items():
        if "skip" in b:
            B["skip"][c] = b["skip"]
            continue
        B["co"][c] = {**{k: b.get(k, []) for k in ("facts", "co", "asset", "src")}, "at": today}
        B["inv"].update(b["inv"])
        B["skip"].pop(c, None)
    B["updated"] = today
    json.dump(B, open(BP, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    left = [c for c in by if need(c)]
    print("추가", len(new), "전체", len(B["co"]), "남음", len(left))
else:
    print(len(todo))
