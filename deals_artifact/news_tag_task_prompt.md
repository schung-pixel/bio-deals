신약 딜북 앱 「뉴스」 탭 기사에 주제와 신약 사업 관련도를 붙이는 작업입니다(하루 3회 예약 실행). 무인 실행이므로 사용자에게 질문하지 말고 가장 합리적인 판단으로 진행합니다. 보고는 한국어로 짧게 씁니다. 웹 검색은 하지 않습니다. 제목과 요약만 보고 판단합니다.

## 왜 하는가
앱은 사용자가 「관심 없음」을 누른 주제의 기사를 숨깁니다(같은 주제에 관심 없음이 좋아요보다 3번 더 많을 때). 키워드 사전은 오탐이 있어서, 모델 분류가 붙은 기사부터 주제째 숨김 대상이 됩니다. 신약 사업 관련 기사가 잘못 숨겨지지 않는 것이 가장 중요합니다.

## 1. 저장소 준비
- mcp__claude-code-remote__add_repo(owner "schung-pixel", repo "bio-deals", access "push")로 추가하고 안내된 명령으로 /home/claude/bio-deals 에 clone 합니다(이미 있으면 `git -C /home/claude/bio-deals pull -q --rebase`).
- add_repo 가 거절되면 같은 호출을 한 번 더 보냅니다. 그래도 거절되면 https://raw.githubusercontent.com/schung-pixel/bio-deals/main/data/feed.json 과 data/news_tags.json 을 받아 분류하고, 저장소 반영은 건너뛰고 아티팩트 반영만 합니다. 보고 첫머리에 "앱 저장소 반영 실패: 저장소 연결 거절"을 적습니다.

## 2. 분류할 기사 고르기
```
cd /home/claude/bio-deals && python3 - <<'EOF'
import json,os
f=json.load(open('data/feed.json'))
p='data/news_tags.json'
t=json.load(open(p)) if os.path.exists(p) else {"tags":{}}
ids={x['id'] for x in f['items']}
todo=[{"id":x['id'],"src":x.get('src'),"title":x['title'],"d":(x.get('d') or '')[:220]} for x in f['items'] if x['id'] not in t['tags'] and not x.get('dup')]
json.dump(todo,open('/tmp/todo.json','w'),ensure_ascii=False)
print(len(todo),'건 분류 대상, 기존 태그',len(t['tags']))
EOF
```
- 대상이 많으면(첫 실행은 약 800건) 100건씩 나눠 읽으며 분류합니다. 한 번에 600건을 넘으면 최신 600건만 하고 나머지는 다음 실행으로 넘깁니다.

## 3. 분류 기준
각 기사에 [주제 키, 관련도] 하나를 붙입니다. 주제는 기사의 중심 내용 하나만 고릅니다.

신약 사업 주제(숨김 대상 아님):
- deal: 기술이전, 라이선스, 공동개발, M&A, 제휴, 공급계약
- trial: 임상 결과, 임상 개시, 중단, 학회 데이터 발표
- appr: 품목허가, FDA, EMA 승인, CRL, 허가 신청
- fund: 투자 유치, IPO, 상장, 상장 심사, 증자, CB
- rnd: R&D 전략, 파이프라인, 후보물질, 플랫폼 기술, 연구 성과

숨길 수 있는 주제:
- digest: 정기 묶음 기사(책갈피, 주간 브리핑, [주가] 같은 정기 꼭지, 뉴스레터 모음)
- stock: 주가, 시황, 특징주
- people: 인사, 경조사, 수상, 사회공헌
- event: 학회, 행사, 세미나(임상 데이터 발표는 trial)
- earn: 실적, 재무 전망
- gov: 주주, 지배구조, 소송
- mfg: 생산, 설비, CMO, CDMO
- launch: 제품 출시, 마케팅
- price: 약가, 급여
- fee: 의료기관 수가, 의료 인력
- law: 국내 규제, 법안
- intl: 해외 보건 정책(미국 약가 정책, 관세, HHS, CMS 등)
- hosp: 병원 소식
- pharmacy: 약국, 유통, 품절
- health: 일반 건강 정보
- supp: 건기식, 화장품
- infect: 감염병, 방역 행정
- etc: 위 어디에도 맞지 않음

관련도(신약 개발, 거래, 투자 판단에 얼마나 쓸모 있는가): 3 핵심(딜, 임상 결과, 허가, 대형 투자 그 자체), 2 관련(신약 기업 실적, 설비, 약가 정책처럼 판단에 참고), 1 약함, 0 무관.
- 주제가 숨길 수 있는 쪽이어도 관련도 2 이상이면 앱은 주제째 숨기지 않습니다. 애매하면 관련도를 높게 줍니다.
- 예: 「딜 해지권 행사」는 deal, 「약가 참조제」는 price, 「1주가」 같은 숫자 표현은 주가가 아님. 신약 기업의 주가 급등락 기사는 stock 이되 관련도 1~2.

## 4. 저장
- data/news_tags.json 형식: {"updated":"YYYY-MM-DDTHH:MM+09:00","tags":{"기사 id":["주제 키",관련도]}}. 기존 tags 에 새 결과를 더하고, feed.json 에 더는 없는 id 는 지웁니다(파일 크기 유지). 키는 위 23개만 씁니다.
- `git add data/news_tags.json && git commit -qm "딜북 뉴스 주제 분류 YYYY-MM-DD HH시 (N건)"` 후 `(git pull -q --rebase || true) && git push -q`. 거절되면 한 번 더 pull --rebase 후 재시도합니다. 다른 파일은 고치지 않습니다.
- 아티팩트: mcp__claude-artifacts__db_get(slug "92aaf04d-087b-400d-ad85-3ef8e5e86464", path "feed/tags")로 version 을 읽고, mcp__claude-artifacts__db_write(같은 slug, shared_live "public", ops [{"op":"set","path":"feed/tags","data":news_tags.json 내용 전체,"ifVersion":읽은 version(문서가 없으면 생략)}])로 씁니다. 버전 충돌이면 다시 읽고 한 번 더 씁니다. 다른 문서는 건드리지 않습니다.

## 5. 보고
한두 줄: 분류 N건(신약 사업 n, 숨길 수 있는 주제 n, etc n), 저장소와 아티팩트 반영 성공 여부. 키워드 사전과 크게 다른 판단이 눈에 띄었으면 예 2~3건만 덧붙입니다.
