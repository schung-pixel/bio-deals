"""국내 기술수출 예외 수록(2026-12-17 사용자 결정).

라이선서가 한국 기업인 해외 기술수출은 Total $100M 미만이거나 금액 비공개여도 수록한다.
이런 건은 stat_ex=true 로 표시해 전 세계 통계(KPI, 차트, 통계 탭)에서 뺀다.
국내 기업끼리의 거래(kr_dom)는 대상이 아니다.

입력: 조사 결과 JSON 배열 파일들(필드: date, lr_ko, licensor, licensee, le_ko, le_country, asset,
modality, target, indication, area, stage, deal_type, territory, upfront, total, total_krw,
undisclosed, royalty, src1, src2, quote, verified)
사용: python3 tools/add_kr_exports.py 결과1.json [결과2.json ...]  → data/deals.json 에 추가하고
추가한 id 를 출력한다. 같은 라이선서(한글)와 같은 라이선시가 60일 안에 이미 있으면 건너뛴다.
"""
import json, os, sys, re, datetime

ROOT = os.path.join(os.path.dirname(__file__), "..", "data", "deals.json")
TAG = "2026-12-17 국내 기술수출 소급"
MOD = {"small molecule": "Small Molecule", "antibody": "Antibody", "adc": "ADC", "bispecific": "Multispecific Antibody",
       "multispecific antibody": "Multispecific Antibody", "cell therapy": "Cell Therapy", "gene therapy": "Gene Therapy",
       "rna": "RNA Therapeutics", "rna therapeutics": "RNA Therapeutics", "peptide": "Peptide", "protein": "Protein Therapeutic",
       "protein therapeutic": "Protein Therapeutic", "vaccine": "Vaccine", "delivery/formulation platform": "Delivery/Formulation Platform",
       "discovery/ai platform": "Discovery/AI Platform", "protein degrader": "Protein Degrader", "radiopharmaceutical": "Radiopharmaceutical"}
BIG = re.compile(r"pfizer|merck|msd|johnson|janssen|roche|genentech|novartis|astrazeneca|medimmune|sanofi|gsk|glaxo|bristol|bms|abbvie|lilly|amgen|gilead|novo nordisk|bayer|takeda|boehringer|daiichi|astellas|vertex|biogen|regeneron", re.I)
CN = re.compile(r"china|중국|hong kong", re.I)


def norm_mod(m):
    if not m:
        return "Microbiome/Other"
    k = m.strip().lower()
    if k in MOD:
        return MOD[k]
    if "platform" in k:
        return "Discovery/AI Platform"
    return "Microbiome/Other"


def le_type(r):
    if BIG.search(r.get("licensee") or ""):
        return "글로벌 빅파마(Top20)"
    if CN.search(r.get("le_country") or ""):
        return "중국 제약·바이오"
    return "바이오텍·기타"


def main(paths):
    d = json.load(open(ROOT))
    D = d["deals"]
    used = {x["id"] for x in D}
    added = []
    for p in paths:
        for r in json.load(open(p)):
            if not r.get("date") or not r.get("lr_ko"):
                continue
            dt = datetime.date.fromisoformat(r["date"][:10])
            dup = False if not r.get("force") else None
            for x in (D if dup is False else []):
                if x.get("lr_region") != "한국":
                    continue
                try:
                    xd = datetime.date.fromisoformat(x["date"][:10])
                except Exception:
                    continue
                if abs((xd - dt).days) <= 60 and (r["lr_ko"].split()[0] in x["lr_ko"]) and \
                   (r["licensee"].split()[0].lower() in (x["licensee"] or "").lower() or (r.get("le_ko") or "@").split()[0] in (x.get("le_ko") or "")):
                    dup = True
                    break
            if dup:
                print("skip dup", r["date"], r["lr_ko"], r["licensee"])
                continue
            ym = r["date"][:7].replace("-", "")
            n = 0
            while f"d{ym}-k{n:02d}" in used:
                n += 1
            i = f"d{ym}-k{n:02d}"
            used.add(i)
            total = r.get("total")
            note = []
            if r.get("quote"):
                note.append("근거: " + r["quote"])
            if r.get("total_krw"):
                note.append("원화 공시 금액 " + r["total_krw"])
            if r.get("undisclosed"):
                note.append("계약 금액 비공개")
            rec = {
                "added": TAG, "id": i, "date": r["date"][:10],
                "lr_ko": r["lr_ko"], "licensor": r["licensor"], "lr_country": "South Korea", "lr_region": "한국",
                "licensee": r["licensee"], "le_ko": r.get("le_ko") or r["licensee"], "le_country": r.get("le_country"),
                "le_type": le_type(r), "asset": r["asset"], "modality": norm_mod(r.get("modality")), "mod_sub": "Unspecified",
                "target": r.get("target"), "indication": r.get("indication"), "area": r.get("area"),
                "stage": r.get("stage") or "미상", "deal_type": r.get("deal_type") or "Exclusive license",
                "deal_class": "라이선스", "platform": "Y" if "platform" in (r.get("deal_type") or "").lower() else "N",
                "territory": r.get("territory"), "upfront": r.get("upfront"), "total": total,
                "royalty": r.get("royalty"), "src1": r["src1"], "src2": r.get("src2"),
                "kw": " ".join(filter(None, [r["lr_ko"], r.get("le_ko"), r["licensor"], r["licensee"]])),
                "notes": ". ".join(note),
                "qa": "출처 확인(국내 기술수출 소급)" if r.get("verified") == "read" else "검색 결과 요약 기준, 원문 미열람",
            }
            if r.get("total_krw") and total is None:
                rec["currency_note"] = "KRW " + r["total_krw"]
            if total is None or total < 100:
                rec["stat_ex"] = True
            D.append({k: v for k, v in rec.items() if v is not None})
            added.append(i)
    D.sort(key=lambda x: x["date"], reverse=True)
    d["count"] = len(D)
    json.dump(d, open(ROOT, "w"), ensure_ascii=False, separators=(",", ":"))
    print("added", len(added), added)


if __name__ == "__main__":
    main(sys.argv[1:])
