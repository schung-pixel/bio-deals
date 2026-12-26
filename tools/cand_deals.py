#!/usr/bin/env python3
"""매일 아침 「새 소식」 거래 후보(data/candidates.json)를 정식 거래로 등록하는 보조 도구(2026-12-23).
  python3 tools/cand_deals.py list            아직 판정하지 않은 거래 후보(등록된 거래의 기사는 자동으로 「등록」 처리)
  python3 tools/cand_deals.py add new.json    [{cand:[후보 id...], ...거래 필드}] 를 검사해 deals.json 에 추가(id 는 dYYYYMM-1NN 으로 자동 부여), 판정 기록, sw.js VERSION 갱신. 후보에 없던 누락분을 원문으로 찾아 넣을 때는 cand 대신 "no_cand": "사유"
  python3 tools/cand_deals.py mark mark.json  {후보 id: ["제외"|"보류", "사유"]} 를 기록. 제외는 앱 새 소식에서 빠지고, 보류는 계속 보이며 다음 날 다시 확인
  python3 tools/cand_deals.py dbdoc YYYY-MM cur.json  아티팩트 DB deals/YYYY-MMb 문서의 현재 data(없으면 빈 파일)에 저장소의 1NN 번호 거래를 합친 새 data 를 출력
"""
import datetime, json, os, re, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
P = lambda n: os.path.join(ROOT, "data", n)
load = lambda n: json.load(open(P(n), encoding="utf-8"))
def save(n, o): open(P(n), "w", encoding="utf-8").write(json.dumps(o, ensure_ascii=False, separators=(",", ":")))
TODAY = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%Y-%m-%d")
D = load("deals.json"); C = load("candidates.json")["items"]
CK = load("cand_checked.json") if os.path.exists(P("cand_checked.json")) else {}
KINDS = ("deal", "deal_kr", "deal_filing", "deal_lead")   # deal_lead: 제목에 금액이 없는 거래 기사(앱에는 안 보임)
SUF = r"( (therapeutics|pharmaceuticals?|pharma|biosciences?|biotech|biopharma|bio|sciences|medicines|inc|corp|ltd|holdings))+$"
clean = lambda s: re.sub(r"[^a-z0-9가-힣&]+", " ", re.sub(r"[’']s\b", "", s.lower())).strip()
day = lambda s: datetime.date.fromisoformat(s[:10]).toordinal()
def has(tx, name):
    for p in re.split(r"[/;(]", name or ""):
        w = re.sub(SUF, "", clean(p))
        if len(w) > 2 and f" {w} " in tx: return True
    return False
def known(c):   # index.html nbKnown 과 같은 규칙
    tx = " " + clean(c["title"] + " " + (c.get("desc") or "")) + " "; a = c.get("amount_musd") or 0
    for d in D["deals"]:
        try: g = day(c["date"]) - day(d["date"])
        except ValueError: continue
        if -3 <= g <= 21 and has(tx, d["licensor"]) and (has(tx, d["licensee"]) or any(a and v and abs(v - a) <= v * .03 for v in (d.get("total"), d.get("upfront"), d.get("total_headline")))): return d["id"]
def flush():
    alive = {c["id"] for c in C}
    save("cand_checked.json", {k: v for k, v in CK.items() if k in alive})   # 후보 목록에서 빠진 것은 기록도 지움
cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
if cmd == "list":
    out = []
    for c in C:
        if c.get("kind") not in KINDS or CK.get(c["id"], {}).get("r") in ("등록", "제외"): continue
        k = known(c)
        if k: CK[c["id"]] = {"r": "등록", "deal": k, "at": TODAY}; continue
        out.append({**c, **({"지난 판정": CK[c["id"]]} if c["id"] in CK else {})})
    flush(); print(json.dumps(out, ensure_ascii=False, indent=1)); print(f"확인할 후보 {len(out)}건", file=sys.stderr)
elif cmd == "add":
    new = json.load(open(sys.argv[2], encoding="utf-8")); bad = []; ids = {c["id"] for c in C}
    CLS = ("라이선스", "M&A", "로열티 매각", "판권 이전", "지분투자", "옵션 행사", "제네릭/바이오시밀러", "진단/기기")
    SUBS = {(m, x.strip()) for m, v in re.findall(r"^- ([A-Z][^:\n]+): (.+ · .+)$", open(os.path.join(ROOT, "deals_artifact", "deal_rules.md"), encoding="utf-8").read(), re.M) for x in v.split(" · ")}
    for n in new:
        t = n.get("licensor", "?")
        for k in "date deal_class licensor lr_country lr_region licensee le_country le_type asset modality mod_sub mod_src area stage deal_type src1 qa".split():
            if not n.get(k): bad.append(f"{t}: {k} 없음")
        if n.get("deal_class") not in CLS: bad.append(f"{t}: deal_class {n.get('deal_class')}")
        if (n.get("modality"), n.get("mod_sub")) not in SUBS: bad.append(f"{t}: 분류표에 없는 modality/mod_sub")
        if not (n.get("cand") or n.get("no_cand")) or not set(n.get("cand") or []) <= ids: bad.append(f"{t}: cand 후보 id 확인(후보에 없던 누락분은 no_cand 에 사유)")
        for k in ("total", "upfront", "near_term", "equity"):
            if n.get(k) is not None and not isinstance(n[k], (int, float)): bad.append(f"{t}: {k} 는 숫자($M)")
        if n.get("deal_class") != "옵션 행사" and not n.get("stat_ex") and not (n.get("total") or 0) >= 100: bad.append(f"{t}: Total $100M 미만(수록 기준 밖)")
        if n.get("stat_ex") and (n.get("lr_region") != "한국" or n.get("le_country") == "한국"): bad.append(f"{t}: stat_ex 는 국내 기술수출만")
        for d in D["deals"]:
            if n.get("date") and abs(day(d["date"]) - day(n["date"])) <= 60 and clean(d["licensor"]) == clean(t) and clean(d["licensee"]) == clean(n.get("licensee", "")): bad.append(f"{t}: 이미 있는 거래 {d['id']}(다른 거래가 맞으면 \"dup_ok\": true)") if not n.get("dup_ok") else None
    if bad: sys.exit("\n".join(bad))
    for n in new:
        cand = n.pop("cand", None) or []; n.pop("no_cand", None); n.pop("dup_ok", None); ym = n["date"][:7].replace("-", "")
        mx = max([100] + [int(m.group(1)) for d in D["deals"] if (m := re.fullmatch(rf"d{ym}-(1\d\d)", d["id"]))])
        n = {k: v for k, v in n.items() if v not in (None, "")}
        n["id"] = f"d{ym}-{mx + 1}"; n["added"] = f"{TODAY} 신규 등록"; D["deals"].append(n)
        for c in cand: CK[c] = {"r": "등록", "deal": n["id"], "at": TODAY}
        print(n["id"], n["licensor"], ">", n["licensee"], n.get("total"))
    D["deals"].sort(key=lambda d: d["date"], reverse=True); D["count"] = len(D["deals"])
    assert len({d["id"] for d in D["deals"]}) == D["count"]
    save("deals.json", D); flush()
    p = os.path.join(ROOT, "sw.js"); s = open(p, encoding="utf-8").read()
    s, k = re.subn(r"const VERSION\s*=\s*'[^']*'", f"const VERSION = 'dealbook-{TODAY}-daily'", s, count=1); assert k == 1
    open(p, "w", encoding="utf-8").write(s)
elif cmd == "mark":
    for k, (r, why) in json.load(open(sys.argv[2], encoding="utf-8")).items():
        assert r in ("제외", "보류") and why and any(c["id"] == k for c in C), k
        CK[k] = {"r": r, "why": why, "at": TODAY, "since": CK.get(k, {}).get("since", TODAY)}   # since: 처음 판정한 날
    flush(); print({r: sum(v["r"] == r for v in CK.values()) for r in ("등록", "제외", "보류")})
elif cmd == "dbdoc":
    ym = sys.argv[2]; raw = open(sys.argv[3], encoding="utf-8").read().strip() if len(sys.argv) > 3 else ""
    cur = json.loads(raw) if raw else {}; L = cur.get("deals", []); have = {d["id"] for d in L}
    L = L + [d for d in D["deals"] if re.fullmatch(rf"d{ym.replace('-', '')}-1\d\d", d["id"]) and d["id"] not in have]
    L.sort(key=lambda d: d["date"], reverse=True)
    print(json.dumps({**cur, "month": ym, "count": len(L), "deals": L}, ensure_ascii=False))
else: sys.exit(__doc__)
