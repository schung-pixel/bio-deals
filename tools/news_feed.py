"""딜북 「뉴스」 탭: 바이오 전문지 RSS 헤드라인 자동 수집(토큰 없음).

- 결과: data/feed.json {"updated": ISO(KST), "sources": [...], "items": [...]}
- 항목: {"id", "rg": "kr"|"us", "src", "t": "YYYY-MM-DDTHH:MM"(KST), "cat", "title", "url"}
- 최근 7일, 최대 MAX_ITEMS 건 보관. 이전 파일과 합쳐 피드에서 밀려난 기사도 유지한다.
- 매체 RSS 가 없거나 막힌 곳은 목록 화면을 직접 읽고(RAW), 실패하면 Google News 사이트 검색(fallback)으로 받는다.
  sources 의 via 에 실제로 받은 경로("직접" 또는 "Google News")를 남긴다.
- 표준 라이브러리만 쓴다(GitHub Actions 에서 실행).
"""
import email.utils
import hashlib
import html
import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))

KST = ZoneInfo("Asia/Seoul")
ET_TZ = ZoneInfo("America/New_York")
OUT = Path(__file__).resolve().parent.parent / "data" / "feed.json"
KEEP_DAYS = 7
MAX_ITEMS = 1000  # 데일리팜, 바이오스펙테이터 추가로 800 이면 보관 기간이 4일 안팎으로 줄어 늘림

# 매체 추가는 여기 한 줄씩. tz: 피드 날짜에 시간대가 없을 때 쓸 시간대
GN = "https://news.google.com/rss/search?hl={hl}&gl={gl}&ceid={gl}:{hl}&q="
FEEDS = [
    {"src": "더바이오", "rg": "kr", "url": "https://www.thebionews.net/rss/allArticle.xml", "tz": KST, "ko_only": True},
    {"src": "히트뉴스", "rg": "kr", "url": "https://www.hitnews.co.kr/rss/allArticle.xml", "tz": KST, "ko_only": True},
    {"src": "바이오타임즈", "rg": "kr", "url": "https://www.biotimes.co.kr/rss/allArticle.xml", "tz": KST, "ko_only": True},
    # 아래 매체는 원래 Google News 사이트 검색으로 받다가 12/5 직접 수집으로 바꿈.
    # 직접 수집이 실패하거나 0건이면 fallback(Google News 사이트 검색)으로 받는다.
    {"src": "메디파나뉴스", "rg": "kr", "url": "https://www.medipana.com/rss/allArticle.xml", "tz": KST, "ko_only": True,
     "fallback": GN.format(hl="ko", gl="KR") + "site:medipana.com+when:3d"},
    {"src": "팜뉴스", "rg": "kr", "url": "https://www.pharmnews.com/rss/allArticle.xml", "tz": KST, "ko_only": True,
     "fallback": GN.format(hl="ko", gl="KR") + "site:pharmnews.com+when:3d"},
    # 데일리팜은 RSS 가 없어 전체 기사 목록 화면(한 쪽 10건, 최신순)을 앞 3쪽 읽는다.
    # 섹션 목록은 다른 섹션으로 분류된 제약 기사가 빠져서 쓰지 않고, 약국 기사는 PHARMACY 로 거른다.
    # Google News 는 기사 시각 대신 색인 시각을 주는 경우가 있어(12/4 기사가 12/5 오후로) 예비로만 쓴다
    {"src": "데일리팜", "rg": "kr", "html": "dailypharm", "tz": KST, "pages": 3,
     "url": "https://www.dailypharm.com/user/news?page={page}",
     "fallback": GN.format(hl="ko", gl="KR") + "site:dailypharm.com+when:3d"},
    # 바이오스펙테이터는 RSS 가 없어 전체 기사 목록 화면을 읽는다(Google News 는 www 를 붙여야 검색됨)
    {"src": "바이오스펙테이터", "rg": "kr", "html": "biospectator", "tz": KST,
     "url": "https://www.biospectator.com/section/section_list?MID=10000",
     "fallback": GN.format(hl="ko", gl="KR") + "site:www.biospectator.com+when:3d"},
    {"src": "Endpoints", "rg": "us", "url": "https://endpoints.news/feed/", "tz": ET_TZ},
    {"src": "STAT", "rg": "us", "url": "https://www.statnews.com/category/biotech/feed/", "tz": ET_TZ},
    {"src": "BioPharma Dive", "rg": "us", "url": "https://www.biopharmadive.com/feeds/news/", "tz": ET_TZ},
    {"src": "KoreaBiomed", "rg": "us", "url": "https://www.koreabiomed.com/rss/allArticle.xml", "tz": KST},
    # Fierce 공식 RSS 는 GitHub 서버에서는 받아지지만 막힐 때가 있어 Google News 를 예비로 둔다
    {"src": "Fierce Biotech", "rg": "us", "url": "https://www.fiercebiotech.com/rss/xml", "tz": ET_TZ,
     "fallback": GN.format(hl="en-US", gl="US") + "site:fiercebiotech.com+when:3d"},
    {"src": "Fierce Pharma", "rg": "us", "url": "https://www.fiercepharma.com/rss/xml", "tz": ET_TZ,
     "fallback": GN.format(hl="en-US", gl="US") + "site:fiercepharma.com+when:3d"},
]

# 바이오와 무관한 항목(채용, 기부, 화장품 시상 등)과 광고성 글
SKIP = re.compile(r"\[경력채용\]|\[채용\]|기부|어워즈|\[인사\]|\[부고\]|\[포토\]|/sponsored/|Layoff Tracker|Fundraising Tracker", re.I)

# 후원, 자료 내려받기, 웨비나 글(Google News 로 받은 Fierce 「Resources」 면 등. 12/13)
SPONSOR = re.compile(r", Free\b|studioID|\bwebinar\b|\bwhite ?paper\b|\be-?book\b|\bsponsored\b|^Precision for All:"
                     r"|How to build a successful launch|\[(?:AD|광고|후원)\]", re.I)


# 참고용(수집에서는 쓰지 않음, 12/13 복원). 신약 개발, 거래와 무관한 국내 기사(12/13): 부고, 수상, 시상, 표창, 인사(취임, 선임), 동문회, 송년회 같은 행사,
# 일반 건강정보, 병원 시술 건수, 약사 단체 기사. 주가, 임상, 허가, 거래, 투자, 상장 낱말이 있으면 남긴다(부고, 행사는 무조건 거름)
MISC = re.compile(
    r"모친상|부친상|빙부상|빙모상|장인상|장모상|별세|부음|부고|화촉|결혼식"
    r"|수상|시상식?|표창|포상(?!금)|우수상|최우수상|학술상|공로상|감사패|공모전|경진대회|수출의 ?탑|어워드"
    r"|취임(?!\s?\d)|선임|연임|당선|위촉|임명|신임 (?:회장|원장|병원장|이사장)"
    r"|송년회|신년회|동문회|총동문|동창회|체육대회|봉사활동|기념식|발대식|정기총회|창립 ?\d+주년|헌혈"
    r"|의심해야 할|아닐 수도|예방법|건강 ?(?:정보|상식|칼럼|관리법)|증상(?:은|과|이라면)|(?:\d+만?\d*\s?건|\d+례)\s?(?:돌파|달성|넘어)"
    r"|실천약|(?<![가-힣])건약(?![가-힣])|약준모|(?<=[가-힣])구약\s|약사회")
MISC_HARD = re.compile(r"모친상|부친상|빙부상|빙모상|장인상|장모상|별세|부음|부고|화촉|결혼식|송년회|신년회|동문회|총동문|동창회|체육대회")
MISC_KEEP = re.compile(r"\[주식\]|주가|사임|급락|급등|임상|[123]상|허가|승인|\bFDA\b|기술이전|기술수출|라이선스|(?<!장)인수|합병"
                       r"|투자 ?유치|상장|코스닥|IPO|신약|파이프라인|\bphase\b|trial|licens|acqui", re.I)


def is_misc(title):
    return bool(MISC_HARD.search(title)) or (bool(MISC.search(title)) and not MISC_KEEP.search(title))


def is_noise(title):
    """기사가 아닌 항목: 후원 글, 회사명이나 학회명만 있는 영문 제목(태그 면)"""
    if SPONSOR.search(title):  # MISC 는 12/13 사용자 결정으로 수집에서 거르지 않고 앱의 주제 숨김, 모델 분류로 처리
        return True
    return not re.search(r"[가-힣]", title) and len(title.split()) <= 2


# Google News 경유 매체 중 기사가 아닌 곳(데일리팜 채용 사이트 등)
SKIP_SRC = {"팜리쿠르트"}

# 약국, 약사 단체 기사(약국 경영, 약사회 회무, 한약사 문제, 약대 입시 등)는 거른다.
# 「제약사」, 「약사법」은 남기고, 상장, 투자, 인수 같은 딜 기사는 약국 업체라도 남긴다
PHARMACY = re.compile(r"약국|(?<![제한])약사(?!법)|한약사|약대|약학대|대체조제|팜엑스포"
                      r"|(?:서울시|부산시|대구시|인천시|광주시|대전시|울산시|세종시|경기도|강원도|충북도|충남도|전북도|전남도|경북도|경남도|제주도)약")
PHARMACY_KEEP = re.compile(r"코스닥|코스피|상장|\bIPO\b|투자|인수|합병|기술이전|임상|\bGMP\b")


def is_pharmacy(title):
    return bool(PHARMACY.search(title)) and not PHARMACY_KEEP.search(title)


# 분류 규칙: 위에서부터 먼저 맞는 것
RULES = [
    ("규제", r"commissioner|국장|처장|직무대행|장관"),
    ("허가", r"\bapprov|\bCRL\b|complete response|PDUFA|accelerated approval|green light|on the market|FDA (?:delays|decision|clears|rejects)|marketing authori|품목허가|허가|승인|가속승인|\bEUA\b"),
    ("임상", r"\bASH\b|\bASCO\b|\bESMO\b|\bAACR\b|\bSABCS\b|\bEASL\b|\bAAN\b|preclinical|biomarker|전임상|비임상|학회서|발표 예정|초록|\bphase\s?[123]|\bph[123]\b|\btrial\b|topline|readout|\bdata\b|efficacy|임상|[123]상|탑라인|\bORR\b|\bOS\b|\bPFS\b|유효성|투약"),
    ("딜", r"acqui|\bbuy(?:s|out)?\b|takeover|merger|\bM&A\b|licens|\bdeals?\b|dealmak|\bpact\b|partner|collaborat|alliance|option to|royalt|co-?develop|joint develop|rights to|divest|spin ?off|인수|합병|기술이전|기술수출|라이선스|공개매수|계약|협력|제휴|도입|공동 ?개발|공동 ?연구|(?<!양도)양도(?!양수)|판권|독점 ?공급|독점 ?판매|코프로모션|공동 ?판매|매각|분할"),
    ("시장", r"\[주식\]|주가|급등|급락|shares? (?:jump|soar|sink|fall|plunge|rise)|stock (?:sinks|soars|jumps|falls|plunges)"),
    ("투자", r"\braises?\b|series [a-f]\b|financing|funding|venture|\bround\b|private placement|\bPIPE\b|(?:gets|reloads|banks|bags|nets|secures|lands|lines up|collects|closes)\b.*\$\d|emerges? from stealth|stealth|\bseed\b|\$\d+(?:\.\d+)?\s?[MB]\b.*(?:raise|round|launch|debut)|(?:launch|debut)s? with \$|투자 유치|투자유치|시리즈 ?[a-f]|유상증자|전환사채|\bCB\b|\bBW\b|납입|프리 ?IPO|자금 조달|펀딩"),
    ("상장", r"\bIPO\b|go(?:es|ing)? public|\bSPAC\b|상장|공모|코스닥|코스피|기술특례|기술성 ?평가|예비심사|실질심사"),
    ("규제", r"\bHHS\b|\bCMS\b|\bDEA\b|\bMFN\b|most favored|tariff|policy|regulat|guidance|\brule\b|\bIRA\b|Medicare|Medicaid|\bPBM|drug pric|price negotiat|lawmakers|Congress|Senate|lawsuit|litigation|court|식약처|복지부|심평원|건보공단|정책|규제|약가|급여|수가|가이드라인|법안|특사경|국회|시행령|고시|특허 ?(?:소송|분쟁|심판)|소송|판결|재판"),
]
RULES = [(c, re.compile(p, re.I)) for c, p in RULES]


def classify(title):
    for c, rx in RULES:
        if rx.search(title):
            return c
    return "업계"


def text(el):
    if el is None:
        return ""
    s = "".join(el.itertext()) if len(el) else (el.text or "")
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def parse_date(s, tz):
    s = (s or "").strip()
    if not s:
        return None
    try:  # RFC 822 (Endpoints)
        d = email.utils.parsedate_to_datetime(s)
        if d.tzinfo is None:
            d = d.replace(tzinfo=tz)
        return d.astimezone(KST)
    except (TypeError, ValueError):
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%b %d, %Y %I:%M%p", "%Y-%m-%dT%H:%M:%S%z"):
        try:
            d = datetime.strptime(s, fmt)
            if d.tzinfo is None:
                d = d.replace(tzinfo=tz)
            return d.astimezone(KST)
        except ValueError:
            continue
    return None


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (dealbook news feed; +https://schung-pixel.github.io/bio-deals/)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def raw_rss(feed):
    """RSS(매체 직접 또는 Google News) → (매체명, 제목, 링크, 날짜 문자열, 설명)"""
    root = ET.fromstring(fetch(feed["url"]))
    for it in root.iter("item"):
        title = text(it.find("title"))
        src = feed["src"]
        desc = ""
        if feed.get("gnews"):  # 제목 끝 " - 매체명" 을 떼고 매체명은 source 에서
            src = text(it.find("source")) or src
            title = re.sub(r"\s+-\s+" + re.escape(src) + r"$", "", title)
        else:  # 매체가 RSS 로 내보낸 범위 안에서 가장 긴 글(일부 매체는 content:encoded 에 첫 문단을 넣음)
            desc = text(it.find("description"))
            ce = text(it.find("{http://purl.org/rss/1.0/modules/content/}encoded"))
            if len(ce) > len(desc):
                desc = ce
        yield src, title, text(it.find("link")), text(it.find("pubDate")), desc


def strip_tags(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def lead(s, n=300):
    """목록 화면의 기사 앞부분은 본문 전체가 들어 있기도 해서 RSS 국내 매체 수준(약 300자)으로 자른다"""
    s = re.sub(r"^\[[^\]]{1,30}\]\s*", "", s)  # [데일리팜=기자명 기자]
    if len(s) <= n:
        return s
    cut = s[:n]
    m = re.search(r".*[.!?다]\s", cut)  # 문장 끝에서 자른다
    return (m.group(0).strip() if m and len(m.group(0)) > n * 0.5 else cut.rstrip() + "…")


def raw_dailypharm(feed):
    for n in range(1, int(os.environ.get("DEALBOOK_PAGES") or feed.get("pages", 1)) + 1):
        page = fetch(feed["url"].format(page=n)).decode("utf-8", "replace")
        for li in re.findall(r"<li[^>]*>(.*?)</li>", page, re.S):
            m = re.search(r'href="(https://www\.dailypharm\.com/user/news/\d+)"', li)
            t = re.search(r'class="lin_title">(.*?)</div>', li, re.S)
            d = re.search(r'class="lin_data">\s*<div>([^<]+)</div>', li)
            if not (m and t and d):
                continue
            c = re.search(r'class="lin_cont[^"]*">(.*?)</div>', li, re.S)
            yield feed["src"], strip_tags(t.group(1)), m.group(1), d.group(1), lead(strip_tags(c.group(1)) if c else "")


def raw_biospectator(feed):
    page = fetch(feed["url"]).decode("utf-8", "replace")
    for li in re.findall(r"<li[^>]*>(.*?)</li>", page, re.S):
        t = re.search(r'class="article_tit[^"]*">\s*<a href="(/news/view/\d+)">(.*?)</a>', li, re.S)
        d = re.search(r'class="date">([^<]+)<', li)
        if not (t and d):
            continue
        title = strip_tags(re.sub(r'<span class="pay-icon">.*?</span>', "", t.group(2)))
        c = re.search(r'class="article_txt">(.*?)</p>', li, re.S)
        yield feed["src"], title, "https://www.biospectator.com" + t.group(1), d.group(1), lead(strip_tags(c.group(1)) if c else "")


RAW = {"dailypharm": raw_dailypharm, "biospectator": raw_biospectator}


def collect(feed, since):
    out = []
    raw = RAW[feed["html"]](feed) if feed.get("html") else raw_rss(feed)
    for src, title, link, date_s, desc in raw:
        if src in SKIP_SRC:
            continue
        if not title or not link or SKIP.search(title) or SKIP.search(link) or is_pharmacy(title) or is_noise(title):
            continue
        if feed.get("ko_only") and not re.search(r"[가-힣]", title):
            continue  # 국내 매체의 영문판 기사는 국문 기사와 겹치므로 뺀다
        d = parse_date(date_s, feed["tz"])
        if d is None or d < since or d > datetime.now(KST) + timedelta(hours=1):
            continue
        desc = re.sub(r"^(?:STAT\+:|\[[^\]]{1,15}\])\s*", "", desc)
        desc = re.sub(r"([.!?])(?=[가-힣A-Z“\"‘])", r"\1 ", desc)  # 국내 RSS 는 문장 사이 띄어쓰기가 빠져 있음
        desc = re.sub(r"^Want to stay on top of .{0,160}?inbox\.\s*", "", desc)
        desc = re.sub(r"\s*(?:The post .{0,200} appeared first on .{0,80}|Continue (?:reading|to STAT\+).*|Read more.*)$", "", desc, flags=re.S)[:800]
        out.append({
            "id": hashlib.sha1(link.encode()).hexdigest()[:10],
            "rg": feed["rg"],
            "src": src,
            "t": d.strftime("%Y-%m-%dT%H:%M"),
            "cat": classify(title),
            "title": title[:240],
            "url": link,
            **({"d": desc} if desc else {}),
        })
    return out


def main():
    now = datetime.now(KST)
    since = now - timedelta(days=KEEP_DAYS)
    old = []
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8")).get("items", [])
        except (ValueError, OSError):
            old = []
    items, ok, fail = {}, [], []
    for x in old:
        if x.get("t", "") >= since.strftime("%Y-%m-%dT%H:%M") and x.get("src") not in SKIP_SRC \
                and not is_pharmacy(x.get("title", "")) and not is_noise(x.get("title", "")):
            x["cat"] = classify(x.get("title", ""))  # 분류 규칙이 바뀌면 보관분도 다시 분류
            items[x["id"]] = x
    for f in FEEDS:
        got, via, err = None, "직접", None
        try:
            got = collect(f, since)
            if not got and f.get("fallback"):
                err = "0건"
                got = None
        except Exception as e:  # 한 매체가 실패해도 나머지는 반영
            err = str(e)[:120]
        if got is None and f.get("fallback"):  # 직접 수집이 막히면 Google News 사이트 검색으로
            print(f"{f['src']}: 직접 수집 실패({err}), Google News 로 받음", file=sys.stderr)
            try:
                got = collect({**f, "url": f["fallback"], "gnews": True, "html": None, "tz": timezone.utc}, since)
                via = "Google News"
            except Exception as e:
                err = f"{err} / Google News {str(e)[:80]}"
        if got is None:
            fail.append(f["src"])
            print(f"{f['src']}: 실패 {err}", file=sys.stderr)
            continue
        for x in got:
            items[x["id"]] = x
        ok.append(f["src"])
        f["_via"], f["_err"] = via, (err if via != "직접" else None)
        print(f"{f['src']}: {len(got)}건 ({via})")
    if not ok:
        print("모든 매체 수집 실패, 파일을 바꾸지 않습니다.", file=sys.stderr)
        return 1
    # 같은 매체의 같은 제목(주소만 다른 재게시)은 하나만
    key = lambda x: (x["src"], re.sub(r"\W+", "", x["title"]).lower())
    direct = {key(x) for x in items.values() if "news.google.com" not in x["url"]}
    seen, uniq = set(), []
    for x in sorted(items.values(), key=lambda x: x["t"], reverse=True):
        k = key(x)
        if "news.google.com" in x["url"] and k in direct:
            continue  # 직접 수집으로 바꾸기 전 Google 경유로 받아 둔 같은 기사
        if k in seen:
            continue
        seen.add(k)
        uniq.append(x)
    try:
        from trending import compute as trend_compute
        trend = trend_compute(uniq[:MAX_ITEMS], now)
    except Exception as e:  # 트렌딩 계산이 실패해도 수집 결과는 저장
        print(f"트렌딩 계산 실패 {e}", file=sys.stderr)
        trend = []
    try:  # 다른 매체가 같은 사건을 제목만 바꿔 낸 기사는 dup 으로 표시(앱 목록에서 숨김, 트렌딩 계산 뒤에 해서 매체 수는 그대로)
        from dedup import mark as dedup_mark
        print(f"중복 기사 {dedup_mark(uniq[:MAX_ITEMS])}건 표시")
    except Exception as e:
        print(f"중복 판정 실패 {e}", file=sys.stderr)
    data = {
        "updated": now.strftime("%Y-%m-%dT%H:%M+09:00"),
        "trend": trend,
        "sources": [{"src": f["src"], "rg": f["rg"], "ok": f["src"] in ok,
                     **({"via": f["_via"]} if f.get("_via") else {}), **({"err": f["_err"]} if f.get("_err") else {})}
                    for f in FEEDS if f["src"] in ok or not f.get("quiet")],
        "items": uniq[:MAX_ITEMS],
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"저장 {len(data['items'])}건, 실패 매체 {fail or '없음'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
