## 하네스: 웹캠 기반 버츄얼 모션캡처

**목표:** 웹캠 한 대로 상체 포즈를 추적해 Unity VRM 캐릭터에 실시간 반영하는 8주 MVP.

**트리거:** 이 프로젝트 관련 작업(주차 진행, 트래커/Unity 구현, 프로토콜 확정, 수용시험, 버그 수정 위임, 재작업) 요청 시 `motion-capture-orchestrator` 스킬을 사용하라. 단순 질문은 직접 응답 가능.

**팀 구성:** claude-lead(조율), claude-protocol-architect(프로토콜/좌표계), claude-integration-qa(경계면 검증) 3명은 에이전트 팀. codex-tracker-engineer(Python 구현), codex-unity-engineer(Unity/C# 구현) 2명은 `codex:codex-rescue` 서브에이전트를 통한 위임 호출 대상 — SendMessage 불가, claude-lead가 직접 Agent 도구로 호출.

**규칙·미결:** 반복 실수 방지 규칙은 `.claude/skills/motion-capture-orchestrator/references/rules.md`, 이월·미검증 항목은 `_workspace/open_items.md`. 에이전트는 작업 시작 시 `rules.md`를 읽는다.

**변경 이력:** (상세 전문은 `_workspace/change-history.md`, 주차별 근거는 `_workspace/{week}_*_summary.md`)
| 날짜 | 변경 내용 | 대상 | 사유 |
|------|----------|------|------|
| 2026-09-17 | 초기 구성 (5-agent 하이브리드) | 전체 | 기획서 기반 신규 프로젝트, Codex=구현/Claude=설계·통합 |
| 2026-09-17 | 1주차 완료 (랜드마크 오버레이 뷰어) | tracker/, tests/ | 기획서 8.1절 1주차. 라이브 imshow는 웹캠 환경 1회 확인 필요 |
| 2026-09-17 | pose_tracker를 mp.tasks.PoseLandmarker로 마이그레이션 | tracker/pose_tracker.py | mediapipe 0.10.30에서 mp.solutions 제거 |
| 2026-09-17 | 2주차 완료 (좌표계 계약 v0.3, normalizer, 테스트 103건) | protocol/, tracker/ | architect v0.2의 자기모순 3건을 구현 위임 전 반송 |
| 2026-09-17 | 좌우 부호 전제 웹캠 실측 PASS | tracker/check_handedness.py | 2주차 최대 잔여 리스크 해소 |
| 2026-09-17 | 3주차 완료 (UDP 봉투 v1.0, 송수신 구현) | protocol/, tracker/network/, unity/ | 기획서 3주차. 미검증 3건은 8주차 이월 |
| 2026-09-22 | 4주차 완료 (리타게팅 r1.1, QA 22/22 PASS) | protocol/, unity/ | Unity 프로젝트 부재로 화면 검증은 단위시험으로 대체, RT 01~06 이월 |
| 2026-09-22 | retargeting r1.2 (INV 06 허용오차 구간별 개정) | protocol/retargeting.md | 스펙이 float64 유도값을 float32에 적용한 문제 |
| 2026-10-19 | Unity 버그 2건 수정, retargeting r1.3 (`OnAnimatorIK`), N-1 FAIL | unity/, protocol/ | r1.2가 양립 불가한 두 지시를 담음 — 구현이 옳고 스펙이 틀렸다 |
| 2026-10-19 | One Euro 스무싱 구현 (6주차 일부 앞당김) | tracker/filters/ | 정지 상태 팔 떨림. 6주차 잔여: 캘리브레이션, 재획득 블렌딩 |
| 2026-10-20 | N-1 재검증 PASS (컨트롤러·씬 영속화) | unity/ | Play 모드 편집은 Stop 시 폐기됨 |
| 2026-12-16 | 하네스 점검: git 추적·무시 해제, CLAUDE.md 축약, rules.md·run-log·증거 관문 추가, 낡은 Unity 사본 삭제 | 전체 | 하네스 저장소 감사(11/14) 결과 반영 |
