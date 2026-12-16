신약 딜북 앱의 「이슈」 탭(최근 핫한 임상 결과와 바이오 업계 뉴스)을 매일 아침 갱신하는 작업입니다. 무인 실행이므로 사용자에게 질문하지 말고 가장 합리적인 판단으로 진행합니다. 모든 안내와 보고는 한국어로 씁니다.

## 독자
NH투자증권 IB 바이오헬스케어 담당자(약학 박사)입니다. 기초 설명은 빼고 전문가 수준으로, 짧고 정확하게 씁니다.

## 1. 저장소 준비
- mcp__claude-code-remote__add_repo(owner "schung-pixel", repo "bio-deals", access "push")로 추가하고 안내된 명령으로 /home/claude/bio-deals 에 clone 합니다(이미 있으면 `git -C /home/claude/bio-deals pull -q --rebase`).
- add_repo 가 거절되면 같은 호출을 한 번 더 보냅니다. 그래도 거절되면 저장소 없이 계속하되, 읽을 파일은 공개 주소(https://raw.githubusercontent.com/schung-pixel/bio-deals/main/data/파일명)에서 WebFetch 로 받고, 6단계의 앱 반영은 건너뛰고 아티팩트 반영만 합니다. 이 경우 7단계 보고 첫머리에 "앱 저장소 반영 실패: 저장소 연결 거절"을 반드시 적습니다.
- 읽을 파일: data/news.json(현재 이슈 목록), data/candidates.json(매일 자동 수집된 기사 후보), data/deals.json(딜북 거래, 관련 거래 연결용).

## 2. 조사(대상: 요일과 관계없이 직전 72시간)
- 먼저 현재 날짜(Asia/Seoul)를 확인합니다.
- WebSearch는 최대 12회, 기사 본문 확인 WebFetch는 필요한 만큼만 씁니다. candidates.json 의 기사도 후보로 봅니다.
- 찾을 것
  - 임상 결과(cat "trial"): 2상, 3상 탑라인, 주요 학회 발표(ASCO, ESMO, ASH, AACR, SABCS, AASLD, ADA, EASD, ObesityWeek, ACR, AAN, CTAD 등), 임상 중단과 실패, 임상 보류. 성공만큼 실패도 중요하게 다룹니다.
  - 업계 뉴스(cat "news"): FDA 허가, CRL, 자문위원회, PDUFA 임박 건, 대형 M&A와 라이선스(총액 1억 달러 이상), 대형 투자와 바이오 IPO, 약가와 관세 같은 정책, 빅파마 전략 변화.
- 출처 우선순위: 회사 보도자료(PR Newswire, GlobeNewswire, Business Wire, 회사 IR), SEC 8-K, FDA 발표, 학회 초록 → Endpoints, Fierce Biotech, BioPharma Dive, STAT, BioSpace → 기타 매체. 국내 기업 소식은 바이오스펙테이터, 더바이오, 히트뉴스 등 국내 매체도 봅니다.
- 수치와 사실은 확인한 출처에 있는 것만 씁니다. 기억이나 추정으로 쓰지 않습니다. 회사 발표의 주장은 회사 측 발표임이 드러나게 씁니다.

## 3. 선별
- 하루 3~8건을 새로 추가합니다. 중요한 소식이 적은 날은 그만큼만 추가하고, 없으면 0건도 괜찮습니다.
- 선별 기준(높을수록 우선): 3상이나 허가 직결 결과, 퍼스트인클래스나 새 모달리티의 첫 인체 데이터, 대형 제약사 관련, 여러 매체가 다룬 건, 주가가 크게 움직인 건, 국내 기업 관련 건.
- 직전 48시간보다 오래된 소식은, 전날까지의 실행에서 빠진 중요한 건이 있는지 확인해 넣습니다. 하루 최대 8건은 그대로입니다.
- 중복 금지: 기존 news.json 에 같은 사건(같은 회사와 같은 약물, 같은 발표)이 있으면 새로 넣지 않습니다. 같은 사건에 새 진전이 있으면 기존 항목을 고칩니다(날짜는 새 진전일로).

## 4. 항목 형식(news.json items 배열의 원소)
{"id":"n20261129-01","date":"YYYY-MM-DD(발표일)","cat":"trial 또는 news","result":"pos, neg, mixed 중 하나(trial만)","kind":"M&A, 라이선스, 허가, CRL, 지연, IPO, 투자, PDUFA, 정책, 전략 중 하나(news만)","phase":"1상, 2상, 3상, 허가 신청 등(trial만, 없으면 생략)","hot":null 또는 1~5,"title":"한글 제목","why":"왜 중요한가 한두 문장","figs":[["라벨","값"],["라벨","값"],["라벨","값"]],"points":["기사 요약 1","기사 요약 2","기사 요약 3"],"next":"다음 일정 한 문장","co":"회사","asset":"물질명","area":"적응증 또는 분야","src":"회사명(회사 발표) 또는 SEC 8-K","url":"회사 직접 공시 URL(없으면 생략)","news_src":"언론사명","news_url":"언론 기사 URL","rel":["관련 딜북 거래 id"]}
- title: 누가 무엇을 했는지 한 줄. 해외 회사명과 약물명(성분명, 제품명, 코드명)은 한글로 옮기지 말고 영어 원문 그대로 씁니다(예: "Sanofi, Insmed $41B에 인수", "Amgen dazodalibep, 쇼그렌병 3상 긍정적 결과"). 국내 회사는 한글명을 씁니다. why, detail, co, asset 에도 같은 규칙을 적용합니다.
- 금액: 달러 금액은 "410억 달러", "1억 5천만 달러"처럼 한글로 풀어 쓰지 말고 영어식 약식으로 씁니다(예: $41B, $150M, $2.63B, $15M). 1,000M 이상은 B 단위(소수점 둘째 자리까지, 끝자리 0은 생략), 그 미만은 M 단위로 씁니다. title, why, detail 모두 같은 규칙입니다. 원화 금액은 "100억 원"처럼 씁니다.
- result: 1차 평가변수 달성은 pos, 미달은 neg, 일부만 달성했거나 수치 미공개로 판단이 어려우면 mixed.
- why: 경쟁 구도, 허가 일정, 시장이나 국내 기업에 주는 의미를 한두 문장으로. 해석은 "~로 보입니다"처럼 판단임이 드러나게 씁니다.
- 링크는 두 종류입니다. 앱 상세 카드에 「원문 보기」(url)와 「기사 보기」(news_url) 버튼으로 나옵니다.
  - url, src: 회사가 직접 낸 자료만 넣습니다. SEC 공시(8-K 본문이나 Exhibit 99.1), 회사 IR 또는 뉴스룸의 보도자료, 회사 IR에 올린 보도자료 PDF 순으로 찾습니다. PR Newswire, GlobeNewswire, Business Wire 에 회사가 배포한 보도자료 원문 페이지도 회사 직접 발표로 봅니다. src 는 "회사명(회사 발표)" 또는 "회사명 8-K(회사 발표)"로 씁니다. 회사 직접 자료를 찾지 못했으면 url 과 src 는 빼고, 앱에는 「기사 보기」 버튼만 나옵니다.
  - news_url, news_src: 언론 기사 1건만 넣습니다. 여러 매체가 다뤘으면 가장 공신력 있는 한 곳을 고릅니다(우선순위: Endpoints News, STAT, Fierce Biotech 또는 Fierce Pharma, BioPharma Dive, BioSpace 기사, 그다음 Reuters, 그다음 전문 학술 매체(Healio, HCPLive 등), 그다음 기타). 국내 기업은 바이오스펙테이터, 더바이오, 히트뉴스 순입니다. 보도자료 재게시 페이지(예: biospace.com/press-releases)는 기사로 보지 않습니다. 기사를 찾지 못했으면 두 필드를 빼되, url 과 news_url 중 하나는 반드시 있어야 합니다.
  - 두 주소 모두 그 소식을 다룬 개별 문서의 고유 주소만 넣습니다. 언론사 첫 화면, 섹션 목록, 월간 모음, 검색 결과, 주가 시세 페이지는 넣지 않습니다. 넣기 전에 WebFetch로 열어 그 소식의 본문이 나오는지 확인하고, 확인되지 않으면 다른 개별 문서를 찾습니다.
- figs: 상세 카드 맨 위 상자에 크게 보이는 핵심 수치 3개입니다. 라벨은 짧게(예: "HR", "OS 중앙값", "인수가", "1차 평가변수", "대상"), 값은 숫자 중심으로 짧게(예: "0.59", "24.0 vs 14.7개월", "$41.0B", "44% vs 0%", "648명") 씁니다. 수치가 공개되지 않았으면 "미공개"로 씁니다.
- points: 원문 기사나 보도자료를 WebFetch로 읽고 핵심 사실을 한국어 3문장으로 새로 요약합니다(시험 설계와 대상 수, 1차 평가변수 결과 수치, 안전성 또는 거래 조건 등). 원문 문장을 그대로 번역해 옮기거나 길게 인용하지 않고 직접 요약합니다. 원문에 없는 내용은 쓰지 않습니다.
- next: 다음 일정이나 후속 단계 한 문장(허가 신청 시기, 다음 데이터 발표, 거래 종결 시점 등). 원문에 없으면 "후속 일정은 공개되지 않았습니다."로 씁니다.
- rel: deals.json 에서 같은 물질이나 같은 거래가 분명히 확인되는 거래 id만 넣습니다. 애매하면 넣지 않습니다.
- 가운뎃점(·)은 고유명사나 숫자 표기처럼 꼭 필요한 경우가 아니면 쓰지 않고, 나열은 쉼표로 씁니다.

## 5. 핫 이슈 다시 매기기와 정리
- 최근 7일 안의 항목 중 가장 중요한 5건에 hot 1~5를 매기고, 나머지 항목의 hot 은 null 로 바꿉니다.
- 발표일이 90일보다 오래된 항목은 지웁니다. items 는 날짜 내림차순으로 정렬합니다.
- updated 는 오늘 날짜(YYYY-MM-DD, Asia/Seoul)로 씁니다.
- 결과를 data/news.json 에 {"updated":"...","items":[...]} 형태로 저장합니다(공백 없는 압축 JSON, ensure_ascii=False). python 으로 JSON이 올바른지, 필수 필드(id, date, cat, title, why, figs, points, next)가 모두 있고 url 과 news_url 중 하나 이상이 있는지, id 중복이 없는지 확인합니다.

## 6. 반영
- 앱(PWA): data/news.json 만 git add 하여 "딜북 이슈 갱신 YYYY-MM-DD (신규 N건)" 으로 커밋하고 `(git pull -q --rebase || true) && git push -q` 로 푸시합니다. 푸시가 거절되면 한 번 더 pull --rebase 후 재시도합니다. 다른 파일은 고치지 않습니다. 푸시가 끝내 실패하면 7단계 보고 첫머리에 "앱 저장소 반영 실패"와 이유를 반드시 적습니다.
- 아티팩트: 문서 하나의 저장 한도(262KB) 때문에 이슈는 collection "news" 에 보름 단위 문서(2026-12a 는 1~15일, 2026-12b 는 16일~말일)로 나눠 저장합니다. 화면은 이 컬렉션의 문서를 모두 합쳐 읽습니다. 문서 "current" 는 더 이상 쓰지 않습니다.
  1) ToolSearch로 ArtifactData 를 불러와 url "https://claude.ai/artifact/K7Svxrqbpm3rsr7wvSDYgb", action "list", collection "news", out_dir "/tmp/issue_db" 로 받습니다. 결과에 나온 문서별 version 을 적어 둡니다.
  2) `python3 /home/claude/bio-deals/tools/news_split.py /tmp/issue_db/news /tmp/issue_split` 를 실행합니다. 바뀐 문서(set), 그대로인 문서(keep), 지울 문서(delete)가 출력됩니다.
  3) action "batch" 한 번에 set 문서(doc_id 는 문서 이름, file_path 는 출력된 경로)와 delete 문서를 모두 넣어 씁니다. 이미 있는 문서에는 1)의 version 을 if_version 으로 붙이고, 새 문서에는 붙이지 않습니다. 버전 충돌이면 1)부터 한 번 더 합니다.
  4) 저장소 없이 진행했으면 https://raw.githubusercontent.com/schung-pixel/bio-deals/main/tools/news_split.py 와 같은 규칙(날짜 1~15일은 a, 16일 이후는 b, {"updated","items"} 형식)으로 직접 나눠 씁니다.
  다른 컬렉션은 건드리지 않습니다(아래 feed 제외).
- 아티팩트 뉴스 탭(feed): data/feed.json 전체(약 470KB)는 ArtifactData 저장 한도(262KB)를 넘으므로 그대로 올리지 않습니다. 아래 python 으로 최근 48시간 항목만 남긴 /tmp/feed_artifact.json 을 만들고(trend, sources, updated 는 그대로, 240KB 를 넘으면 최신순으로 더 자름), 그 파일을 collection "feed", doc_id "current" 에 get 으로 version 을 확인한 뒤 action "set", file_path, if_version 으로 씁니다. 저장소 없이 진행했거나 feed.json 이 없으면 이 단계는 생략합니다. 크기 때문에 거절되면 같은 코드의 LIMIT 를 150000 으로 낮춰 한 번만 다시 시도하고, 그래도 실패하면 보고에 적고 넘어갑니다.
```
python3 - <<'EOF'
import json
from datetime import datetime,timedelta
LIMIT=240000
d=json.load(open('/home/claude/bio-deals/data/feed.json'))
now=datetime.fromisoformat(d['updated'][:16])
cut=(now-timedelta(hours=48)).strftime('%Y-%m-%dT%H:%M')
items=sorted([x for x in d['items'] if x.get('t','')>=cut],key=lambda x:x.get('t',''),reverse=True)
dump=lambda it:json.dumps({**{k:v for k,v in d.items() if k!='items'},'items':it},ensure_ascii=False,separators=(',',':'))
while items and len(dump(items).encode())>LIMIT: items=items[:int(len(items)*0.9)]
open('/tmp/feed_artifact.json','w').write(dump(items))
print(len(items),'건',len(dump(items).encode()),'bytes')
EOF
```

## 7. 보고
SendUserMessage 로 짧게 보고합니다. 첫 줄은 "오늘의 핫 이슈" 상위 3건 제목, 다음 줄에 신규 추가 건수(임상 결과 N, 업계 뉴스 N), 앱, 아티팩트 이슈(news), 아티팩트 뉴스(feed, 올린 건수) 반영 성공 여부를 적습니다. 실패한 단계가 있으면 단계와 이유를 적습니다.
