"""금액 정의 정비(2026-12-13). 한 번 실행용이며 다시 실행해도 결과가 같다.

정의
- total: 선급금 + 마일스톤(옵션료 포함) 합계. 로열티 추정치, 지분투자는 넣지 않는다.
  로열티 추정이나 이전 계약 가치까지 넣은 헤드라인은 total_headline 에 옮기고 total 은 비운다.
- total_basis: 기본값(선급+마일스톤)은 적지 않는다.
    hr  = 헤드라인에 로열티 추정 등 포함(total 비움, 통계 제외)
    mo  = 마일스톤만(선급 비공개라 실제보다 작음)
    amb = 원문상 구성 불명확(통계 포함, 표시만)
    opt = 옵션 행사료만(원계약 총액은 원계약 레코드에)
- near_term: 선급금을 뺀 근시일 지급(단기 마일스톤, 1주년 지급 등)만.
  남은 마일스톤 전체(total - upfront)를 담았던 값은 지운다.
- upfront_near: 선급금과 근시일 지급을 합쳐서만 공개한 경우의 합계(이때 upfront 는 비움).
- 투자 sector: 비어 있는 건을 채운다(신약 개발사는 「신약」).
"""
import json, re, os

ROOT = os.path.join(os.path.dirname(__file__), "..", "data")
NEAR = re.compile(r"near|근시일|단기|근접|anniversary|주년", re.I)

HR = {  # 로열티 추정 등 포함 헤드라인: total 비움
    "d202504-007": "계약금, 마일스톤, 로열티 추정치를 합친 헤드라인 6.5조원",
    "d202606-007": "선급금, 마일스톤, 로열티를 합친 헤드라인",
    "d202603-000": "로열티까지 합친 누적 최대액",
    "d202510-017": "EUR 640M 헤드라인에 로열티 포함",
    "d202508-006": "선급, 지분, 마일스톤, 로열티를 합친 표현",
    "d202502-003": "옵션료, 마일스톤, 로열티를 합친 조건부 지급 총액",
    "d202401-007": "마일스톤과 로열티를 합친 잠재 가치",
    "d202311-009": "마일스톤과 로열티를 합친 약 $500M 포함",
    "d202307-008": "프로그램당 마일스톤과 로열티를 합친 헤드라인",
    "d202501-006": "기존 $260M AI Lab 협력 가치 포함 누적 헤드라인",
}
MO = ["d202409-002", "d202312-009", "d202311-010", "d202303-017"]
AMB = ["d202506-011", "d202508-003", "d202505-001", "d202512-015", "d202310-008", "d202602-004", "d202208-007", "d202507-007"]

# near_term 개별 정정: id -> (upfront, near_term, upfront_near)
NT_FIX = {
    "d202611-009": (15, 23, None),      # 선급 포함 단기 $38M → 선급 제외 23
    "d202501-019": (6, 30, None),       # 초기 지급 합계 $36M(서명 시 $6M 포함)
    "d202602-012": (240, 20, None),     # $335M = 현금 240 + 지분 75 + 마일스톤 20
    "d202510-006": (35, 30, None),      # 선급·단기 합산 $65M
    "d202506-012": (None, None, 47),    # 선급+근시일 합계 $47M(분리 비공개)
    "d202607-001": (None, None, 60),    # 착수금, 근시일, 마일스톤 합계 $60M
    "d202408-002": (10, 40, None),      # 선급 $10M, 합산 최대 $50M
    "d202407-017": (None, None, 15),    # 선급과 근시일 합산 $15M
    "d202212-013": (67, 41.1, None),    # CHF 38.4M 2년 내 개발 earn-out, 1.07 환산(추정)
    "d202605-006": (600, 350, None),    # $950M = 선급 600 + 1·2주년 지급 각 175
}
# 근시일이 아니라 개발·허가 마일스톤 묶음 전체나 인수 대금을 담고 있던 건
NT_DROP = {"d202604-017", "d202509-020", "d202409-014", "d202210-014", "d202210-012", "d202111-021", "d202111-020",
           "d202106-015", "d202411-014", "d202509-021", "d202207-007", "d202202-012", "d202101-020", "d202202-011"}
LE_TYPE = {"기타 대형,중견 제약": "기타 대형·중견 제약", "금융,로열티 투자사": "금융·로열티 투자사", "바이오텍,기타": "바이오텍·기타"}
STAGE = {"허가신청,승인": "허가신청·승인", "허가신청승인": "허가신청·승인", "허가신청, 승인": "허가신청·승인"}
CLS_FIX = {"d202409-020": "옵션 행사", "d202203-010": "옵션 행사"}

INV_SECTOR = {  # 섹터 미기재 중 신약 아닌 건
    "i4ef73101": "AI 플랫폼", "i5b63178a": "AI 플랫폼", "i409c1345": "AI 플랫폼", "i6d3e04b8": "AI 플랫폼",
    "i83c052f4": "AI 플랫폼", "ia8811e00": "AI 플랫폼", "i1d28425c": "AI 플랫폼",
    "i9ffd5bf5": "디지털헬스",
}


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def close(a, b):
    return abs(a - b) <= max(1.0, 0.01 * abs(b))


def deals():
    p = os.path.join(ROOT, "deals.json")
    D = json.load(open(p))
    st = {"hr": 0, "mo": 0, "amb": 0, "nt_combined": 0, "nt_remaining": 0, "nt_fix": 0, "nt_zero": 0}
    for d in D["deals"]:
        i = d["id"]
        if d.get("le_type") in LE_TYPE:
            d["le_type"] = LE_TYPE[d["le_type"]]
        if d.get("stage") in STAGE:
            d["stage"] = STAGE[d["stage"]]
        if i in CLS_FIX:
            d["deal_class"] = CLS_FIX[i]
        # total basis
        if i in HR and d.get("total") is not None:  # d202506-011 은 2026-12-17 HR 에서 AMB 로 옮김(total 1315)
            d["total_headline"] = d["total"]
            d["total"] = None
            d["total_basis"] = "hr"
            d["total_note"] = HR[i]
            st["hr"] += 1
        elif i in MO:
            d["total_basis"] = "mo"; st["mo"] += 1
        elif i in AMB:
            d["total_basis"] = "amb"; st["amb"] += 1
        if i == "d202504-007" and d.get("upfront") is None:
            d["upfront"] = 21  # 계약금 300억원, 1,430원/$ 환산(추정)
            d["total"] = 49  # 계약금 300억원 + NDA까지 마일스톤 400억원 = 700억원
            d.pop("total_basis", None)
            d["notes"] = (d.get("notes") or "") + " [2026-12 정비] 선급 $21M, 총액 $49M은 계약금 300억원과 NDA까지 마일스톤 400억원(합 700억원)을 1,430원/$로 환산한 추정치(계약금은 보도 시점 미수령). 로열티 추정 포함 헤드라인 $4,545M은 total_headline."
        if i == "d202503-024" and d.get("total") == 605.5:
            d["total"] = 85
            d["total_basis"] = "opt"
            d["total_note"] = "옵션 행사료만. $605.5M은 2023 원계약(d202312-001) 총액"
        # near term
        nt = d.get("near_term")
        if i in NT_FIX:
            u, n, un = NT_FIX[i]
            d["upfront"], d["near_term"] = u, n
            if un is not None:
                d["upfront_near"] = un
            for k in ("upfront", "near_term"):
                if d[k] is None:
                    d.pop(k)
            st["nt_fix"] += 1
            continue
        if i in NT_DROP and nt is not None:
            d.pop("near_term"); st["nt_remaining"] += 1; continue
        if isinstance(nt, str):
            d.pop("near_term"); st["nt_remaining"] += 1; continue  # 원 통화 마일스톤 전체 서술
        if not num(nt):
            continue
        if nt == 0:
            d.pop("near_term"); st["nt_zero"] += 1; continue
        u, t = d.get("upfront"), d.get("total")
        if u is None:
            if t is not None and close(nt, t):  # 총액 전체가 마일스톤
                d.pop("near_term"); st["nt_remaining"] += 1; continue
            d["upfront_near"] = nt
            d.pop("near_term"); st["nt_combined"] += 1; continue
        txt = " ".join(str(d.get(k) or "") for k in ("notes", "t_miles"))
        if t is not None and close(u + nt, t) and not NEAR.search(txt):
            d.pop("near_term"); st["nt_remaining"] += 1
    json.dump(D, open(p, "w"), ensure_ascii=False, separators=(",", ":"))
    return st


def invest():
    p = os.path.join(ROOT, "invest.json")
    D = json.load(open(p))
    n = 0
    for a in D["items"]:
        if a.get("stage") in STAGE:
            a["stage"] = STAGE[a["stage"]]
        if not a.get("sector"):
            a["sector"] = INV_SECTOR.get(a["id"], "신약")
            n += 1
    json.dump(D, open(p, "w"), ensure_ascii=False, separators=(",", ":"))
    return n


if __name__ == "__main__":
    print("deals", deals())
    print("invest sector filled", invest())
