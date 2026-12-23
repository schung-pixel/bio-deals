#!/usr/bin/env python3
"""거래 해설(data/briefs.json) 보조 도구.
  python3 tools/brief_todo.py list [개수]   해설 없는 2026년 이후 거래를 최신순으로 JSON 출력(해설에 쓸 필드만)
                                            comp: 같은 거래 구분, 단계, 모달리티 거래의 금액 중앙값(건수 5 미만이면 뺌), same_target: 같은 타겟 거래
  python3 tools/brief_todo.py comp 거래id ... 이미 쓴 거래의 비교값만 출력(다시 쓸 때)
  python3 tools/brief_todo.py add new.json  {거래 id:{deal,bg,src}} 를 검사해 briefs.json 에 합침
  python3 tools/brief_todo.py left          남은 건수
"""
import json, os, re, statistics, sys, datetime
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
BP = os.path.join(R, "briefs.json")
deals = json.load(open(os.path.join(R, "deals.json"), encoding="utf-8"))["deals"]
B = json.load(open(BP, encoding="utf-8"))
skip = B.setdefault("skip", {})   # 근거를 찾지 못한 거래: {id: 사유}
KEYS = "id date deal_class licensor lr_ko lr_country licensee le_ko asset modality mod_sub target indication stage deal_type territory total upfront near_term equity royalty t_sum t_royalty currency_note notes src1 src2".split()
todo = sorted((d for d in deals if d["date"] >= "2026" and d["id"] not in B["items"] and d["id"] not in skip),
              key=lambda d: d["date"], reverse=True)
MIN_N = 5   # 비교 거래가 이보다 적으면 중앙값을 내지 않음
klass = lambda d: d.get("deal_class") or "라이선스"
def toks(d):   # 타겟 이름 토막(TSLP, IL-33, NLRP3 ...). 플랫폼, 미공개 같은 말은 숫자나 대문자 규칙으로 걸러짐
    return {t.upper() for t in re.findall(r"[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*", d.get("target") or "")
            if len(t) >= 3 and (re.search(r"\d", t) or t.isupper()) and t.upper() not in STOP}
STOP = {"RNA", "DNA", "MRNA", "CNS", "GPCR", "N/A", "TBD", "PD-1", "PD-L1", "CD3"}
def comp(d):
    pool = [x for x in deals if x["id"] != d["id"] and not x.get("stat_ex")]
    s = [x for x in pool if klass(x) == klass(d) and x.get("stage") == d.get("stage") and x.get("modality") == d.get("modality")]
    r = {"기준": f"{klass(d)}, {d.get('stage')}, {d.get('modality')}"}
    T = [x["total"] for x in s if x.get("total")]; U = [x["upfront"] for x in s if x.get("upfront")]
    P = [x["upfront"] / x["total"] * 100 for x in s if x.get("upfront") and x.get("total")]
    for k, v in (("total_중앙값", T), ("upfront_중앙값", U), ("upfront_비중_중앙값%", P)):
        r[k] = {"n": len(v), "값": round(statistics.median(v), 1)} if len(v) >= MIN_N else f"비교 거래 부족(n={len(v)}), 쓰지 않음"
    t = toks(d)
    same = [x for x in pool if t & toks(x)] if t else []
    same.sort(key=lambda x: x["date"], reverse=True)
    return r, [{k: x[k] for k in ("id", "date", "licensor", "licensee", "asset", "target", "stage", "deal_class", "total", "upfront") if x.get(k) not in (None, "")} for x in same[:6]]
def view(d):
    v = {k: d[k] for k in KEYS if d.get(k) not in (None, "")}
    v["comp"], v["same_target"] = comp(d)
    return v
cmd = sys.argv[1] if len(sys.argv) > 1 else "left"
if cmd == "list":
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    print(json.dumps([view(d) for d in todo[:n]], ensure_ascii=False, indent=1))
elif cmd == "comp":
    for d in deals:
        if d["id"] in sys.argv[2:]: print(json.dumps([d["id"], d["licensor"], d.get("total"), d.get("upfront"), *comp(d)], ensure_ascii=False))
elif cmd == "add":
    new = json.load(open(sys.argv[2], encoding="utf-8"))
    ids = {d["id"] for d in deals}; bad = []
    for i, b in new.items():
        if i not in ids: bad.append(f"{i}: 없는 거래"); continue
        if "skip" in b: continue
        for k in ("deal", "bg"):
            if not b.get(k) or not all(isinstance(t, str) and t.strip() for t in b[k]): bad.append(f"{i}: {k} 비어 있음")
        t = " ".join(b.get("deal", []) + b.get("bg", []))
        if re.search(r"달러|습니다|[·—–]", t): bad.append(f"{i}: 금지 표기(달러, 합쇼체, 가운뎃점, 대시)")
        if not 400 <= len(t) <= 1900: bad.append(f"{i}: 분량 {len(t)}자")
        if len(b.get("src", [])) < 2 or not all(len(s) == 2 and s[1].startswith("http") for s in b.get("src", [])): bad.append(f"{i}: 출처 2개 이상 필요")
    if bad: sys.exit("\n".join(bad))
    today = (datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))).strftime("%Y-%m-%d")
    for i, b in new.items():
        if "skip" in b: skip[i] = b["skip"]
        else: B["items"][i] = {"deal": b["deal"], "bg": b["bg"], "src": b["src"], "at": today}; skip.pop(i, None)
    B["updated"] = today
    json.dump(B, open(BP, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("추가", len(new), "전체", len(B["items"]))
else:
    print(len(todo))
