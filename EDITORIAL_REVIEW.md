# 지원금 글 발행 검증

뉴스/RSS 게시 날짜는 실제 지원사업 신청 기간과 별개입니다. 지원금·환급·신청/접수·기한 등 민감한 주장에 대해 공식 공고 확인 기록이 없거나 당일 검증되지 않으면 자동으로 Blogger 임시저장합니다. 일반 생활경제 글과 기존 스케줄은 유지합니다. Gemini가 만들어 낸 URL이나 문장은 확인 기록으로 사용하지 않습니다.

* 공식 공고의 신규 프로그램/회차와 기한을 직접 확인한 관리자가 `data/verified_notices.json`에 아래 항목을 추가할 수 있습니다. 기본값은 빈 배열(검증된 사업 없음)입니다. 이 기능 자체가 자동 공식 홈페이지 조회를 수행하지는 않습니다.
* 필드: news_url, news_title (원 RSS 기사와 정확 일치), official_url (HTTPS .go.kr 공식 공고), checked_on (KST 당일 YYYY-MM-DD), jurisdiction, program (회차 포함), eligibility, amount, application_start, application_end, use_end (확인된 경우), status (신청 예정/신청 가능/신청 종료).
* 확인된 공고만 확정된 기간과 상태를 고정 양식으로 작성합니다. 종료된 신청을 새 지급/접수로 표현하지 않습니다. 사용 기한은 신청 기한과 구분합니다.
* 검토 초안은 `data/review_drafts.json`의 Blogger ID를 통해 기존 게시물로 검토·수정·공개하세요. 같은 RSS 글을 다시 삽입하지 않습니다. 검토한 글의 상태는 기록에서 pending을 reviewed/published로 변경할 수 있습니다.
* 공식 공고에 신청 시각·예외·변경 공지가 있다면 사람이 대조한 뒤 공개하세요.
