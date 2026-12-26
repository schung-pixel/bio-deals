# 거래 등록 기준(매일 등록용)

주간 업데이트 작업(월 04:00 KST) 지시문의 「모달리티 분류표」와 「A. 기술거래」를 그대로 옮긴 사본입니다. 주간 작업의 기준이 바뀌면 이 파일도 같이 고칩니다.

매일 등록(07:23 KST 해설 작업)에서 다른 점은 다섯 가지입니다.
- 대상은 `python3 tools/cand_deals.py list` 에 나온 「새 소식」 후보뿐입니다. 누락 검색, 투자, 승인, 사후 경과는 월요일 주간 작업이 맡습니다.
- 후보 중 kind 가 `deal_lead` 인 것은 제목에 금액이 없는 거래 기사입니다(앱 새 소식에는 보이지 않음). 제목만으로 범위 밖(위탁생산, 공급, 의료기기, 신약과 무관한 회사)이 분명하면 원문을 읽지 않고 제외합니다. 나머지는 원문에서 금액을 확인해 기준에 맞으면 등록하고, 금액이 비공개이면 국내 기술수출 예외와 옵션 행사 규칙에 해당하는지만 보고 제외합니다.
- id 와 added 는 도구가 붙입니다(id `dYYYYMM-1NN`, added 「YYYY-MM-DD 신규 등록」). 주간 작업 번호와 겹치지 않습니다.
- 아티팩트 DB 는 월 문서가 아니라 `deals/YYYY-MMb` 문서에 넣습니다(국내 기술수출 예외도 같음). 앱은 컬렉션의 모든 문서를 합쳐 읽습니다.
- runs 에는 기록하지 않습니다. 기록하면 아직 확인하지 않은 후보와 투자, 승인 후보가 새 소식에서 사라집니다.

## 모달리티 분류표 (세 데이터셋 공통, 영문 그대로)
모든 신규 레코드에 modality(대분류), mod_sub(세부 유형), mod_src(모달리티 근거 URL)를 넣습니다. 값은 아래 철자 그대로, 세부 유형을 출처로 확인 못 하면 각 대분류의 마지막 값(Unspecified 또는 Other/Unspecified).
- Small Molecule: Kinase Inhibitor · RAS Inhibitor · Other Enzyme Inhibitor · GPCR/Receptor Modulator · Ion Channel/Transporter · PPI/Other · Unspecified
- Antibody: Monoclonal Antibody · Fragment/Nanobody · Masked/Conditional Antibody · Other/Unspecified
- Multispecific Antibody: T-Cell/Immune Cell Engager · Checkpoint/IO Bispecific · Tri/Multispecific · Other Bispecific · Unspecified
- ADC: Topo-I Payload · Microtubule Payload · Other Cytotoxic Payload · Novel Payload · Bispecific ADC · Unspecified
- Radiopharmaceutical: Radioligand Therapy · Radio-conjugate Antibody · Imaging/Diagnostic · Unspecified
- Protein Degrader: PROTAC/Bifunctional Degrader · Molecular Glue · Other Degrader · Unspecified
- Peptide: Incretin/Metabolic Peptide · Macrocyclic Peptide · Peptide Conjugate · Other Peptide · Unspecified
- Protein Therapeutic: Enzyme/Enzyme Replacement · Cytokine/Immunocytokine · Hormone/Insulin Analog · Fusion Protein · Other Protein · Unspecified
- RNA Therapeutics: siRNA/RNAi · ASO · mRNA · saRNA/circRNA · RNA Editing · Aptamer/Other · Unspecified
- Gene Therapy: AAV · Lentiviral/Retroviral · Oncolytic Virus · Non-viral/Other · Unspecified
- Gene Editing: CRISPR Nuclease · Base Editing · Prime Editing · Epigenetic Editing · Other Editing · Unspecified
- Cell Therapy: Autologous CAR-T · Allogeneic CAR-T · In Vivo CAR-T · NK/CAR-NK · TCR-T/TIL · Treg/Other Immune Cell · Stem Cell/iPSC · Other Cell/Tissue · Unspecified
- Vaccine: mRNA Vaccine · Protein/Subunit · Viral Vector/Live · Cancer/Neoantigen · Inactivated/Other · Unspecified
- Delivery/Formulation Platform: LNP/Nucleic Acid Delivery · BBB Shuttle · SC Formulation · Oral Delivery · Long-acting · Other Delivery · Unspecified
- Discovery/AI Platform: AI/ML Design · Target Discovery · Antibody Discovery · Chemistry Platform · Other Discovery · Unspecified
- Microbiome/Other: Live Biotherapeutic · Natural Product/Botanical · Device/Imaging Agent · Multiple Modalities · Unspecified
판정 규칙: 기술거래는 계약 대상 자산 기준(표적 발굴·AI 설계 역량 자체가 대상이면 Discovery/AI Platform, 전달 기술 자체면 Delivery/Formulation Platform, 서로 다른 모달리티 여럿이면 Microbiome/Other › Multiple Modalities). M&A는 피인수 회사의 리드 자산 기준. FDA는 승인 제품 자체. 투자 사례는 조달 시점의 리드 자산 기준(신약 외 회사는 Microbiome/Other › Device/Imaging Agent 또는 Unspecified). ADC·방사성·접합체가 항체·펩타이드보다 우선(이중표적 ADC → Bispecific ADC, 분해제-항체 접합체·면역자극·이중 페이로드 → Novel Payload, PBD 등 → Other Cytotoxic Payload). 3개 이상 표적 → Tri/Multispecific, CD3·NK 등 면역세포 인게이저 → T-Cell/Immune Cell Engager, PD-1×VEGF 등 → Checkpoint/IO Bispecific. Fc 융합·수용체 트랩 → Protein Therapeutic › Fusion Protein(사이토카인 활성이 핵심이면 Cytokine/Immunocytokine). PEG화 효소 → Enzyme/Enzyme Replacement. 펩타이드 GLP-1·아밀린 → Peptide › Incretin/Metabolic Peptide, 경구 저분자 GLP-1 → Small Molecule › GPCR/Receptor Modulator. 저분자: KRAS·pan-RAS → RAS Inhibitor, 키나아제 → Kinase Inhibitor, PARP·PRMT5·프로테아제 등 효소 → Other Enzyme Inhibitor, GPCR·핵수용체 → GPCR/Receptor Modulator, 이온채널·수송체 → Ion Channel/Transporter, 그 외 → PPI/Other. Ex vivo 편집 조혈모세포 → Gene Editing, in vivo로 CAR-T를 만드는 기술 → Cell Therapy › In Vivo CAR-T, mRNA 백신 → Vaccine › mRNA Vaccine. 영상 진단제·약물-기기 → Microbiome/Other › Device/Imaging Agent. Multiple Modalities로 판정한 레코드에는 출처에서 확인된 구성 모달리티를 위 대분류 이름 그대로 mod_multi 배열에 넣습니다(예: ["Small Molecule","Peptide"]; 구성을 확인 못 하면 생략). 기억이 아니라 출처(보도자료·FDA 라벨·회사 파이프라인) 본문으로 판정하고 그 URL을 mod_src에 넣습니다.

## A. 기술거래(deals)
- **수록 기준(2026-12-17 사용자 결정):** 총액 US$100M 이상(선급금, 마일스톤, 지분투자, 인수가 등 거래 금액을 모두 합친 발표 총액 기준). 2021년 이후 전 세계 바이오·제약 거래.
- **국내 기술수출 예외:** 라이선서가 한국 기업이고 상대방이 해외 기업인 기술수출(신약 후보물질, 플랫폼, 개량신약의 라이선스, 기술이전, 자산 양도)은 총액 US$100M 미만이거나 금액 비공개여도 모두 수록하고 `stat_ex: true` 를 붙여 해당 연도 "kr-YYYY" 문서에 넣습니다. id 는 "dYYYYMM-kNN"(같은 달 k 번호 기존 최대+1). 총액 US$100M 이상인 국내 기술수출은 예외가 아니라 일반 거래로 월 문서에 넣습니다. 국내사 간 거래(kr_dom)는 이 예외에 넣지 않습니다. 제외: 의료기기, 진단, 완제품 공급·유통만 있는 계약, 바이오시밀러 판권 판매, 물질이전(MTA), 권리 이전 없는 MOU. 한 계약에 상대방이 여럿이어도 공시가 하나면 1건. 원화로만 공개된 금액은 total 을 비우고 currency_note(필요하면 total_krw)에 원문을 적습니다. 국내 매체(바이오스펙테이터, 데일리팜, 더바이오, 히트뉴스)의 기술수출 기사와 DART 「기술도입·이전·제휴계약」 공시를 반드시 확인합니다.
- **거래 구분(deal_class)**을 모든 신규 레코드에 넣습니다. 값은 아래 철자 그대로이며, 앱은 "라이선스"만 통계에 쓰고 나머지는 목록에 배지로 보여 줍니다.
  - "라이선스": 신약 라이선스 인/아웃, 옵션부 라이선스, 공동개발, 플랫폼 이전, NewCo 이전, 개발 단계 프로그램의 자산 인수(asset acquisition). 기존 레코드는 이 값이 없으면 라이선스로 간주합니다.
  - "M&A": 회사 인수·합병. licensor=피인수 회사, licensee=인수 회사, total=인수 총액(equity value, CVR 최대치 포함), upfront=클로징 시 현금 대가, notes에 주당 가격과 프리미엄, CVR 조건, asset=피인수사 리드 자산, stage=리드 자산 단계.
  - "로열티 매각": 로열티 또는 매출 연동 수익권 매각. licensor=매도자, licensee=매수자(Royalty Pharma 등), upfront=선지급, total=최대 총액, asset=대상 제품.
  - "판권 이전": 승인된 제품의 판매 권리나 제품 자체 매각.
  - "지분투자": 라이선스 없는 전략적 지분 취득(제약사→바이오텍 등). licensor=피투자사, licensee=투자사.
  - "옵션 행사": 기존 계약의 옵션 행사. 금액이 없어도 원계약 총액이 US$100M 이상이면 수록하고(total은 비움, notes에 원계약), 원계약 레코드가 DB에 있으면 그 레코드 events에도 기록합니다.
  - "제네릭/바이오시밀러": 제네릭, 바이오시밀러 라이선스나 공동개발.
  - "진단/기기": 동반진단, 진단, 의료기기, 약물-기기 플랫폼 거래.
  - 계속 제외: CDMO 위탁생산 계약, 금액이 없는 단순 제휴(옵션 행사와 국내 기술수출 예외 제외), 순수 연구 지원금.
- 조사 출처(후보는 candidates.json과 ②·③에서 넓게 찾고, 금액·당사자·날짜는 ①로 확정):
  ① 1차 원문: 회사 보도자료(Business Wire·PR Newswire·GlobeNewswire·회사 IR 페이지), SEC EDGAR 8-K·SC TO·DEFM14A, HKEXnews 공시(홍콩), TDnet 적시공시(일본), London Stock Exchange RNS(유럽), DART 「기술도입·이전·제휴계약」·주요사항보고서(한국).
  ② 글로벌 업계지: Fierce Biotech, Endpoints News, BioSpace, BioPharma Dive(M&A 트래커 포함), STAT, BioCentury, Evaluate Vantage, GEN.
  ③ 지역 매체: 한국 — 바이오스펙테이터, 더벨, 히트뉴스, 데일리팜, 약업신문, 더바이오 / 중국 — 医药魔方(PharmCube), 动脉网(VCBeat), Endpoints China, BioCentury China, DealStreetAsia / 일본 — Nikkei Biotech.
  유료 DB(Cortellis·DealForma·Citeline)는 쓰지 않습니다. 중국 out-licensing·NewCo 거래가 많으므로 HKEXnews와 중국 매체를 반드시 한 번 이상 확인합니다.
- 금액 규칙: upfront=선급금(현금·주식 선급 포함, 지분투자 제외), equity=지분투자 별도, total=발표 총액(라이선스는 upfront+마일스톤, 지분투자가 함께 발표되면 notes에 구분), near_term=명시된 단기 마일스톤. 매체 헤드라인이 마일스톤만인 경우가 있으므로 회사 보도자료·SEC 공시·HKEX 공시 우선. 외화는 발표 시점 환율 환산, 원 통화는 currency_note.
- 필드: id "dYYYYMM-NNN"(월 문서 내 기존 최대+1; 국내 기술수출 예외는 위의 k 번호), date, deal_class, licensor, lr_country, lr_region(미국/중국/유럽/한국/일본/기타/미상), lr_ko, le_ko, kw, licensee, le_country, le_type(글로벌 빅파마(Top20)/기타 대형·중견 제약/바이오텍·기타/중국 제약·바이오/NewCo·VC 설립사/금융·로열티 투자사), asset, modality, mod_sub, mod_src, mod_multi(위 분류표), modality_detail(자유 영문 설명 한 구절), platform(Y/N), target, indication, area(Oncology/Immunology/Neurology/Metabolic/Cardiovascular/Infectious disease/Respiratory/Ophthalmology/Hematology/Nephrology/Hepatology/Dermatology/Rare disease 중 해당, 복수면 "/"로 연결), stage(Discovery/Preclinical/Phase 1/Phase 2/Phase 3/허가신청·승인/복수 단계/미상, 계약 시점 기준), deal_type(영문 자유 표기, 예 Exclusive license, Acquisition, Royalty sale), territory, total, upfront, near_term, equity, royalty, currency_note, stat_ex(국내 기술수출 예외만 true), notes, qa("출처 확인" 또는 확인 못 한 사항을 구체적으로), src1, src2, added("YYYY-MM-DD 주간 업데이트"). 값이 없으면 필드 생략. 기억에 의존한 값 금지.
- 사후 경과: 같은 기간에 보도된 기존 거래의 권리반환·종료·옵션 행사·계약 확장·허가·인수 등을 확인(WebSearch 5회 이내, 대상 기간이 14일을 넘으면 8회 이내, A 예산에 포함)해 해당 거래의 events 배열에 {date,type,text,src}를 추가하고 status를 "유형 YYYY-MM"으로 갱신, status_checked 갱신.
