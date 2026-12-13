# 신약 딜북 수정 작업 안내 (새 세션용)

이 저장소(bio-deals)는 「신약 딜북」 앱 전용입니다. 저장소 루트가 설치형 웹앱이고, 같은 화면이 두 곳에 있으니 수정은 항상 두 파일에 똑같이 넣습니다. 상장 심사 사례집은 별도 저장소 kosdaq-cases 에 있으며 여기서는 다루지 않습니다.

## 파일 지도
| 무엇 | 위치 |
|---|---|
| 설치형 웹앱(PWA) 화면 | `index.html` |
| 아티팩트 화면 원본 | `deals_artifact/dealbook.html` → https://claude.ai/artifact/K7Svxrqbpm3rsr7wvSDYgb |
| 서비스워커(캐시 버전) | `sw.js` 2번째 줄 `VERSION` |
| 앱 설정 | `manifest.webmanifest` (orientation 은 일부러 넣지 않음: 휴대폰 회전 설정을 따르게) |
| 데이터 | `data/` deals.json(기술거래), fda.json, invest.json, news.json(이슈 탭), feed.json(뉴스 탭), candidates.json(매일 자동 수집 후보), runs.json |
| 뉴스 탭 RSS 수집 | `tools/news_feed.py` (GitHub Actions `news-feed.yml`, 30분마다, 토큰 없음. GitHub 예약 실행은 몇 분 늦어질 수 있음). 매체 추가는 FEEDS 목록에 한 줄 |
| 아티팩트 뉴스 데이터 | 아티팩트에 같이 올린 `data/feed.json` 파일(게시할 때의 스냅샷). ArtifactData collection `feed`, doc `current` 가 있으면 그쪽을 우선 읽음. feed.json 전체(약 470KB)는 저장 한도 262KB 를 넘어 실패하므로, 이슈 갱신 예약 작업이 매일 아침 최근 48시간 항목만 잘라(240KB 이하) 올림(12/5 프롬프트 반영) |
| 매일 수집 스크립트 | `tools/daily_collect.py` (GitHub Actions) |
| 이슈 탭 매일 갱신 예약 작업 | trigger `trig_01LMuvsA678W6sYvwnMtMNd5`(12/5 bio-deals 기준으로 새로 만듦, 옛 `trig_01QYWjkd2Zakss3jZ42ykEU4` 는 삭제), 매일 05:47 KST, 프롬프트 사본 `deals_artifact/issue_task_prompt.md`. 12/5 이전 kosdaq-cases 에 쓰던 딜북 파일은 모두 이 저장소로 옮기고 그쪽에서는 삭제함. 12/1~12/3 실행은 아티팩트에만 쓰고 저장소 push 를 못 함(무인 실행의 저장소 연결 거절로 추정). 12/3 수동 동기화. 앱 news.json 이 아티팩트보다 뒤처지면 db news/current 를 data/news.json 으로 복사 |
| GitHub 예약 실행 | 이 저장소에서 수 시간~하루씩 밀리거나 누락됨(12/3 확인). 외부 스케줄러(cron-job.org)로 workflow_dispatch 호출 설정 중 |
| 아티팩트 이슈 데이터 | ArtifactData collection `news`, doc `current` (get 으로 version 확인 후 if_version 으로 set) |

## 두 파일의 차이
- 아티팩트 쪽은 머리말이 압축 스켈레톤이고, `claude.use("db")`(이슈와 별표), `claude.use("sample")`(AI 검색 버튼), `claude.use("user")` 를 씁니다. PWA 에는 AI 버튼이 나오지 않습니다.
- 아티팩트를 로컬에서 열면 DB 에 못 붙어 데이터가 비어 보입니다. 화면 확인은 PWA(저장소 루트)로 합니다.

## 수정 방법 (토큰 절약)
- 두 HTML 은 각각 약 320KB 입니다. **파일 전체를 Read 하지 않습니다.** `grep -n` 으로 위치를 찾고 `sed -n 'a,bp'` 로 필요한 줄만 봅니다.
- 고칠 때는 python 으로 두 파일에 같은 치환을 넣고 `assert s.count(old)==1` 로 확인합니다.
- 새 CSS 는 `<style id="biotheme">` 블록 끝(`</style>` 바로 앞)에 덧붙입니다. 이 블록이 body 에 있어 head 의 규칙보다 늦게 적용됩니다. id 선택자(`#fsMode` 등)가 걸린 옛 규칙은 클래스 규칙으로 못 이기니 id 를 넣어 덮습니다.
- 디자인이나 UI 를 바꾸는 요청은 바로 고치지 말고 시안 4개 이상을 먼저 보여줍니다(실제 앱에 CSS 와 JS 를 주입해 Playwright 로 찍고, 비공개 아티팩트 한 장에 모아 보여주기). 버그 수정은 시안 없이 바로 고칩니다.
- 사용자에게 정할 것을 물을 때는 AskUserQuestion 버튼으로 묻습니다. 답변과 안내는 한국어로 씁니다.

## 확인
```
python3 -m http.server 8765 &   # 세션이 바뀌면 다시 띄움
```
Playwright `devices['iPhone 13']` 로 `http://localhost:8765/` 를 열어 확인합니다(Chromium 기본 설치됨). 이슈 탭은 `#issue`, 상세 팝업은 카드를 클릭해서 엽니다.

## 배포 순서
1. `sw.js` 의 VERSION 을 `dealbook-YYYY-MM-DD-<짧은이름>` 으로 바꿉니다.
2. `git add ... && git commit` → `(git pull -q --rebase || true) && git push -q` (매일 자동 수집 커밋과 겹치면 rebase 로 풀림. sw.js 충돌이면 새 VERSION 을 남김)
3. 아티팩트: Artifact publish, `file_path` = `deals_artifact/dealbook.html`, `url` = 위 주소. 승인 분류기 때문에 첫 호출이 거절되면 같은 호출을 한 번 더 보내면 됩니다. icon 은 넘기지 않습니다.
4. 아티팩트 원본을 고쳤으면 `deals_artifact/dealbook.html` 도 커밋해 둡니다.
5. news.json 을 고쳤으면 ArtifactData `news/current` 도 같은 파일로 set 합니다.

## 지금까지 정한 것 (바꾸지 말 것)
- 색: 남색 앱바 `--appbar:#1E2A78`(다크 `#141B4A`), 민트 강조 `#3CC5A0`/`#9EF0D6`. 리퀴드 글래스 없음. 앱 아이콘은 흰 바탕, 남색 BIO, 민트 점.
- 탭 순서와 이름: 뉴스, 이슈, 거래, 투자, 승인(위쪽 탭과 하단 탭 모두). 앱을 열면 첫 화면은 뉴스(주소에 #issue 같은 해시가 있으면 그 탭). 머리글 큰 제목은 기술거래, FDA 승인, 투자 사례 그대로.
- 하단 탭: 글자만, 탭 사이 끝까지 이어진 아주 얇은 음각선. 선택 표시는 탭 위 4px 민트 막대 하나(`#tabbar>.ind`)가 다른 메뉴처럼 스프링으로 미끄러져 이동. 이슈 탭 분류 메뉴(`.nw-chips`)도 같은 방식(`.ind`)으로 이동하고 글자 크기는 다른 메뉴와 같은 12.5px. 정보 탭은 없고 정보는 업데이트 날짜를 누르면 가운데 팝업으로 뜸.
- 상세 팝업: 머리 부분은 남색 그라데이션, 열릴 때 검색 헤더가 위로 올라가며 흐려지고 닫힐 때 내려옴. 핸들로 끌어 닫을 때는 두 번째 닫기 애니메이션을 건너뜀(`dragging` 클래스 확인).
- 이슈 탭: 해외 회사명과 약물명은 영어, 달러는 $41B 식. 상세 카드에 「원문 보기」(url, 회사 공시만)와 「기사 보기」(news_url, 공신력 있는 기사 1건) 버튼. 회사 공시가 없으면 기사 보기만.
- 뉴스 탭: 날짜별 타임라인. 머리는 거래 페이지와 같은 구성(남색 머리 안 검색창 `.srow[data-pg=news]`, 필터 버튼 `#nfBtn`), 그 아래 별표 둥근 버튼 `#nStarBtn` + 지역 밑줄 탭(국내, 해외 두 개, 건수 포함, `#nchips`. 12/13 「전체」 탭 없애고 기본값 국내 `RG="kr"`. 별표 보기는 지역과 무관하게 모두 보임. 다른 지역 기사로 바로 가는 링크를 누르면 그 기사의 지역 탭으로 바뀜). 분류(딜, 임상, 허가와 규제, 투자와 상장, 업계, 여러 개 선택)는 필터 패널 `#npanel` 안. 오늘과 어제 묶음, 상대 시각. 줄을 누르면 그 자리에서 요약(d)과 「원문 보기」, 「별표」가 펼쳐짐(펼침 시안 B). 읽음/안읽음 구분과 「안 읽은 기사 n건」, 「모두 읽음으로」는 12/13 없앰(옛 `dealbook.news.read` 는 실행 시 지움). 별표는 localStorage(`dealbook.news.star`)에만 저장하고, 별표는 지역 탭 왼쪽 둥근 별 버튼으로 모아 봄. 「새로고침」 버튼(PWA만)은 수집 결과 파일을 캐시 없이 다시 읽고 새 기사 건수를 알려 줌(즉시 재수집은 아님). 앱을 10분 넘게 쉬었다 돌아오면 자동으로 다시 읽음. 헤드라인은 원문 그대로 두고 요약하지 않음. Google News 경유 매체를 12/5 모두 직접 수집으로 바꿈: 메디파나뉴스, 팜뉴스, Fierce Biotech, Fierce Pharma 는 매체 RSS, 데일리팜은 전체 기사 목록 화면 앞 3쪽(`?page=n`, 한 쪽 10건. 섹션 목록은 다른 섹션으로 분류된 제약 기사가 빠져서 안 씀. 몰아서 받을 때는 환경변수 `DEALBOOK_PAGES=15`. Google News 는 색인 시각을 기사 시각으로 주는 경우가 있어 예비로만 씀), 바이오스펙테이터는 전체 기사 목록 화면(section_list?MID=10000)을 읽음(`RAW` 파서, 목록 앞부분은 약 300자로 자름). 직접 수집이 실패하거나 0건이면 각 매체의 `fallback`(Google News 사이트 검색 RSS)으로 받고, feed.json sources 의 `via`, `err` 에 경로와 실패 사유를 남김. 같은 매체 같은 제목은 직접 링크 쪽을 남김. 다른 매체가 같은 사건을 제목만 바꿔 낸 기사는 `tools/dedup.py`(12/10)가 대표가 아닌 쪽에 `dup`(대표 id)을 붙이고 앱은 목록, 건수에서 숨김(기사는 지우지 않아 트렌딩 매체 수 유지). 판정(12/11 보강, 자세한 기준은 dedup.py 머리말): 같은 언어, 36시간 이내, 대표와 같은 고유명사(사전, 물질 코드, INN, 영문 대문자 단어, 사전 밖 국내 회사는 제목 첫 단어) + 묶음 안 어느 기사와든 제목 2글자 단위 겹침과 요약 앞 200자 겹침이 기준 이상. 같은 매체끼리는 거의 같은 글일 때만, 제목 날짜가 다르면([주가] 12월 10일/11일) 묶지 않음. 12/10 처음 규칙은 단어가 정확히 같아야 하고 같은 매체가 이미 묶음에 있으면 못 넣어 중복이 남았음. 대표는 TPRI 순서. 확인은 `cd tools && python3 dedup.py`. 작업 공간(Claude 세션)에서는 Fierce 가 403 이지만 GitHub 서버에서는 받아짐. 보관 상한 `MAX_ITEMS` 1000(12/5, 800 에서 늘림). 약국, 약사 단체 기사는 제목 키워드로 거름(`PHARMACY`, 12/5. 「제약사」, 「약사법」은 남기고, 상장, 투자, 인수, 임상, GMP 가 들어간 제목은 예외로 남김 `PHARMACY_KEEP`). 국내: 더바이오, 히트뉴스, 바이오타임즈, 메디파나뉴스, 팜뉴스, 데일리팜, 바이오스펙테이터(12/5 추가) / 해외: Endpoints, STAT, BioPharma Dive, KoreaBiomed, Fierce Biotech, Fierce Pharma. 항목 d 는 매체가 RSS 로 내보낸 설명문 전체(description 과 content:encoded 중 긴 쪽, 최대 800자, STAT 뉴스레터 머리말과 꼬리 제거). 국내 매체는 약 300자, Endpoints 와 BioPharma Dive 는 약 200자, STAT 는 약 300~700자, Google News 경유 매체는 요약 없음. 기사 본문 전체는 저작권 문제로 수집하지 않음.
- 뉴스 탭 「많이 다뤄지는 기사」 상자(시안 B, 이름은 트렌딩 대신 이 표현): 목록 맨 위에 상위 4개를 순위 번호로, 「전체 n건」으로 최대 10개. 휴대폰은 줄을 누르면 시안 D(12/9): 매체 칩(가로 스크롤, 같은 매체 2건 이상이면 건수)과 선택 매체 기사 제목, 요약(d), 「원문 보기」, 「별표」가 펼쳐지고 같은 매체 여러 건은 「1/2 ›」로 넘김(`TSRC`, `TIDX`, `.ntr-v`). 데스크탑은 묶인 기사 목록을 누르면 오른쪽 칸에 표시. 매체 순서와 대표 기사는 영향력 순서 `TPRI`(Endpoints, STAT, Fierce Biotech, Fierce Pharma, BioPharma Dive, 바이오스펙테이터, 데일리팜, 히트뉴스, 메디파나뉴스, 더바이오, 팜뉴스, KoreaBiomed, 바이오타임즈). 검색 중이거나 별표 보기에서는 숨김. 데이터는 `tools/trending.py`가 계산해 feed.json `trend`에 저장(72시간, 12/6 주말에 상자가 비어 48시간에서 늘림, 서로 다른 매체 3곳 이상, Fierce Biotech/Pharma 는 한 곳으로 셈, 같은 고유명사 + 제목 내용 겹침으로 묶음, 고유명사 사전은 deals.json, invest.json 회사명과 EXTRA 별칭).
- 데스크탑(821px 이상) 뉴스, 이슈 탭: 왼쪽 목록 + 오른쪽 고정 미리보기 칸(`#nsPane`, `#isPane`, 시안 B). 뉴스는 줄을 누르면 펼치지 않고 오른쪽에 요약, 원문 보기, 별표, 같은 매체 최근 기사를 보여 주며 위아래 화살표(j, k)로 이동. 이슈는 상세 팝업 대신 같은 내용을 오른쪽 칸에 띄움. 휴대폰 화면은 기존 그대로.
- 뉴스, 이슈 자동 태그(12/9): `ntTags(id,text)`(공통, taInv 바로 아래)가 모달리티(`NT_MOD` 키워드, 거래 탭 대분류 체계), 치료영역(기존 `taFromText`), 타겟을 붙임. 물질명 사전은 앱이 이미 읽은 거래(ALL, 물질명이 하나인 거래만), 승인(FDA, 모달리티 우선, moa 에서 타겟), 투자 파이프라인으로 실행 시 만들고, 국내 기사용 한글 약물 별칭은 `NT_KO`. 기사 원문 데이터(feed.json, news.json)는 바꾸지 않음. 검색창은 태그(타겟, 물질명, 모달리티 한글명)까지 대조해 약물명만 나온 기사도 타겟 검색에 걸림. 키워드 방식이라 일부 오분류 있음. 필터(시안 B, 12/9): 뉴스 필터 창 `#nTa`, `#nMod`(적용 전 `PT`, `PM` → 적용 `TAS`, `MODS`), 이슈 필터 창 `#isTa`, `#isMod`(`ITA`, `IMOD`, 바로 적용). 공통 `ntChips`가 건수 많은 6개 먼저, 고른 칩은 늘 보이고 나머지는 「+n 더 보기」. 건수는 다른 칸의 선택을 반영한 교차 건수. 태그 없는 기사는 필터를 켜면 빠짐. 항체 약물접합체 이름(deruxtecan 등)의 앞 단어(trastuzumab)는 사전에 따로 넣지 않음.
- 데스크탑(821px 이상) 거래, 투자, 승인 탭(시안 A, 12/9): 왼쪽 필터 칸 없앰. 검색창 오른쪽 필터 버튼(`#fBtn`, `#ffBtn`, `#iBtn`)을 누르면 버튼 아래 2열 말풍선(`.fpanel.dpop`, 위치는 `--dpt`, `--dpr`)으로 뜨고 바깥 클릭, Esc 로 닫힘. 통계와 차트는 전체 너비 그대로, 목록 구간만 `.lsplit`(실행 시 각 ledger 를 감쌈) 왼쪽 카드 목록 + 오른쪽 상세 칸 `.dlhost`. 상세는 기존 `#sheet` 를 칸 안으로 옮겨(`.inpane`) 그대로 씀(openSheet, openFda, openInv 를 맨 끝 스크립트에서 감쌈). 탭을 열면 마지막으로 본 항목, 없으면 첫 항목을 띄움. 정보 팝업은 가운데 그대로. 데스크탑 목록은 표 대신 카드(`useCards`). 휴대폰은 기존 그대로.
- 상세 시트 하단 버튼 줄(`.sact`, 휴대폰 거래, 이슈 탭, 12/13 시안 B): 알약형 44px, 주 버튼(`#sSim`, 마지막 `.nw-go`)은 민트 `#3CC5A0` 채움 남색 글자, 보조 버튼(담기, 원문 보기)은 흰 바탕 회색 테두리, 닫기는 ✕ 원형 버튼(aria-label 닫기).
- 12/13 화면 사용성(시안 페이지 https://claude.ai/artifact/Bu6ZrA79estG9NRv9Fepao): 거래, 투자, 승인 탭 머리 날짜는 「MM-DD 확정본」(added 의 「주간 업데이트」 최대 날짜), KPI 카드 ⓘ를 누르면 정의 하단 시트 `#kdSheet`(G1-C). 투자 안내문은 한 줄 + 「통계 기준」. 데스크탑은 KPI 4칸 한 줄 띠, 차트는 `.kfold` 「펼치기」 뒤(G2-A, 상태 `dealbook.kfold`). 거래 상세 금액 칸은 `.terms.six` 6칸(Total, Upfront, Upfront 비중, 단계, 권리지역, Royalty), 결측은 `NA()` 로 「🔒 비공개」(계약상)와 기울임 「미확인」(미수집) 두 가지, 수집 메모와 데이터 상태는 「수집 메모, 데이터 상태」 접기(G3-A). 휴대폰 검색, 필터 버튼은 아래로 스크롤하면 숨고 위로 올리면 나옴(`html.fabhide`, G4-D). 휴대폰 뉴스 탭도 지역 밑줄 탭을 목록 위에 보임. 금액 용어는 영문 Upfront, Total, Near-term, Royalty 로 통일(AI 프롬프트 안 문장은 그대로). 투자, 승인 상세에도 하단 버튼 줄(담기 + 원문 보기/승인 원문).
- 기술거래 통계 카드 첫 칸 라벨은 「라이선스 거래」. 목록 제목 아래 통계 기준 설명은 없앰(`kBasis` 는 빈 값).
- 문서와 화면 글에서 가운뎃점(·)은 꼭 필요한 경우가 아니면 쓰지 않고 쉼표로 씁니다.
- 12/13 레이아웃 점검(시안 https://claude.ai/artifact/TRbmWNQ7P43AcYKfSvNZ3w): 승인 상세 탭(`#ptabs`)은 휴대폰, 데스크탑 모두 밑줄 탭(간격 9px, 12px 글자, 오른쪽 끝 흐림, 시안 C). 휴대폰 검색, 필터 떠 있는 버튼은 스크롤 숨김이 있어 그대로 둠. 핫 이슈 카드는 가운데 정렬 스냅 유지(넘길 때 자연스러움), 순위 숫자는 배지 줄에 있어 제목 오른쪽 여백 없음. 데스크탑 `.kfold` 는 카드 묶음의 `data-pg` 를 물려받아 자기 탭에서만 보임.
