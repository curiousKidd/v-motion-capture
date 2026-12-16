---
name: motion-capture-orchestrator
description: "웹캠 기반 버츄얼 모션캡처(v-motion-capture) 프로젝트의 8주 MVP 진행을 조율. '모션캡처 프로젝트 시작', 'N주차 진행', '트래커/Unity 구현', '프로토콜 확정', '수용시험 실행' 요청 시 사용. 후속 작업(재실행, 이전 주차 재작업, 스펙 수정, 버그 수정 위임, 결과 개선)에도 반드시 이 스킬을 사용."
---

# Motion Capture Orchestrator

Python 트래커와 Unity 클라이언트를 하나의 프로토콜로 묶어 8주 MVP를 완성하는 통합 스킬.

## 실행 모드: 하이브리드

| 역할 | 모드 | 이유 |
|------|------|------|
| claude-lead, claude-protocol-architect, claude-integration-qa | 에이전트 팀 | 스펙 확정→구현 위임→검증 사이 실시간 조율 필요 |
| codex-tracker-engineer, codex-unity-engineer | 서브 에이전트 위임 (`codex:codex-rescue`) | 순수 포워더라 팀 통신 불가. claude-lead가 직접 Agent 도구로 호출 |

## 에이전트 구성

| 이름 | 타입 | 역할 | 정의 파일 |
|------|------|------|----------|
| claude-lead | 팀 리더 (opus) | 조율, Codex 위임, 최종 리뷰 | `.claude/agents/claude-lead.md` |
| claude-protocol-architect | 팀원 (opus) | 프로토콜/좌표계/뼈매핑 설계 | `.claude/agents/claude-protocol-architect.md` |
| claude-integration-qa | 팀원 (opus) | 경계면 검증, 수용시험 | `.claude/agents/claude-integration-qa.md` |
| codex-tracker-engineer | 위임 대상 (`codex:codex-rescue`) | Python 트래커 구현 | `.claude/agents/codex-tracker-engineer.md` |
| codex-unity-engineer | 위임 대상 (`codex:codex-rescue`) | Unity C#/VRM 구현 | `.claude/agents/codex-unity-engineer.md` |

## 워크플로우

### Phase 0: 컨텍스트 확인

0. **팀 모드 사전 점검** — `TeamCreate` 도구와 `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`(셸 또는 settings `env`)을 확인한다. 없으면 조용히 진행하지 말고 사용자에게 (a) 플래그를 켜고 재시작 (b) 서브 에이전트 모드로 전환 중 고르게 한다. 팀 모드를 쓸 수 없으면 이 점검 결과가 "팀 우선" 원칙보다 우선하며, 이때 Phase 2(TeamCreate)와 SendMessage 단계는 다음으로 대체한다: lead가 architect·QA를 `Agent`로 순차 호출하고(각 호출에 `model: "opus"` 명시), 결과는 `_workspace/` 파일로 주고받는다.
0-1. `references/rules.md`(반복 실수 방지 규칙)와 `_workspace/open_items.md`(이월·미검증 항목)를 읽고 이번 작업에 적용한다.
1. `_workspace/`에 이전 산출물이 있는지 확인.
   - 미존재 → 초기 실행, Phase 1로.
   - 존재 + 부분 수정 요청("N주차만 다시", "트래커 버그 고쳐줘") → 부분 재실행. 해당 담당(팀원 또는 Codex 위임)만 재호출.
   - 존재 + 새 주차 진행 요청 → 이전 `_workspace/`는 유지한 채(주차별 파일이 누적되는 구조이므로 이동시키지 않음) Phase 2부터 이어서 진행.
2. `protocol/motion_protocol.md`가 이미 있으면 architect가 처음부터 다시 설계하지 않고 기존 스키마를 기준으로 개정 여부만 판단한다.

### Phase 1: 준비 (최초 1회)

1. 기획서를 `_workspace/00_input/plan.md`로 복사 (원본: 옵시디언 vault `LLM/Motion Capture`).
2. 저장소 골격 생성 (기획서 11.1절): `tracker/`, `unity/VirtualAvatar/VirtualAvatar/Assets/Scripts/` (Unity 프로젝트 정본), `protocol/`, `tests/`, `docs/`.
3. 8주 일정표(기획서 8.1절)를 `TaskCreate`로 등록 — 주차별 1개 상위 작업, 각 주차 내부에 architect/QA/Codex 위임 하위 작업.

### Phase 2: 팀 구성

```
TeamCreate(
  team_name: "motion-capture-team",
  members: [
    { name: "claude-lead", agent_type: "claude-lead", model: "opus", prompt: "..." },
    { name: "claude-protocol-architect", agent_type: "claude-protocol-architect", model: "opus", prompt: "..." },
    { name: "claude-integration-qa", agent_type: "claude-integration-qa", model: "opus", prompt: "..." }
  ]
)
```

Codex 위임 호출(`codex:codex-rescue`)은 순수 포워더라 `model`을 지정하지 않는다(실제 작업은 Codex 런타임). 팀원 3명은 `model: opus`를 명시한다.

Codex 담당 2명은 팀원으로 스폰하지 않는다 — claude-lead가 필요할 때마다 `Agent(subagent_type: "codex:codex-rescue", ...)`로 직접 호출한다.

### Phase 3: 주차별 실행 (반복)

각 주차는 다음 순서를 따른다 (기획서 8.1절 주차별 목표 참조):

1. **스펙 확정** (필요 시) — claude-protocol-architect가 이번 주차에 새로 필요한 스펙(예: 3주차 UDP 명세 v1, 5주차 척추/고개 회전 규칙)을 `protocol/motion_protocol.md`에 반영하고 SendMessage로 claude-lead에게 알림.
2. **Codex 위임 구현** — claude-lead가 이번 주차 범위에 해당하는 작업을 `codex-tracker-engineer.md` 또는 `codex-unity-engineer.md`의 스펙을 담아 `Agent(subagent_type: "codex:codex-rescue", prompt: "<스펙+작업지시>")`로 위임. 두 런타임이 모두 필요한 주차는 병렬로 두 번 호출.
3. **경계면 검증** — Codex 산출물이 도착하면 claude-lead가 즉시 claude-integration-qa에게 SendMessage로 검증 요청. QA는 실제로 두 프로세스를 함께 실행해 패킷을 주고받으며 기획서 9.1/9.2절 기준으로 검증.
3-1. **완료 증거 관문** — Codex는 스스로 검증하지 않으므로, 증거(테스트 로그·패킷 캡처 등)는 lead 또는 QA가 산출물에 검증 명령을 실행해 `_workspace/`에 저장하고 그 경로를 완료 기록에 첨부한다. 증거 없는 "완료"는 완료로 기록하지 않는다. QA는 보고된 수치를 받아쓰지 않고 명령을 직접 재실행한다. 버그는 재현 테스트를 먼저 추가하고 고친 뒤 전체 테스트를 다시 돌린다.
4. **재작업 또는 진행** — QA가 불일치를 발견하면 원인(구현 버그 vs 스펙 모호성)을 분류해 lead 또는 architect에게 보고. 구현 버그는 lead가 Codex에 재위임(1회), 스펙 문제는 architect가 개정.
5. **사람 관문** — 웹캠·Unity 화면처럼 사용자 환경에서만 확인되는 검증은 사용자에게 확인 방법(실행 명령, 볼 시나리오)과 AI가 확인한 증거 경로를 함께 제시해 요청한다. 판정 전에는 FAIL이 아니라 "미검증"으로 기록하고 `_workspace/open_items.md`에 올린다.
6. **주차 종료** — lead가 `_workspace/{week}_lead_summary.md`에 완료 기준 충족 여부를 기록하고 CLAUDE.md 변경 이력에 **한 줄만** 추가한다(상세는 `_workspace/change-history.md`와 주차 요약에).

### Phase 4: 정리 (8주차 완료 시 또는 세션 종료 시)

1. 팀원에게 종료 알림 (SendMessage).
2. `TeamDelete`.
3. `_workspace/` 보존.
3-1. `_workspace/run-log.md`에 실행 1행 추가(없으면 헤더 생성): `| 날짜 | 실행 유형 | 에이전트(model) | 실패/재시도 | 누락 산출물 | 사용자 피드백 | 토큰·소요(선택) |`. 실패는 `[유형-라벨] 설명`으로 적고, 토큰·소요는 완료 알림값이 있을 때만(없으면 "미수집").
3-2. 같은 실패 라벨이 2회 나오면 재발 방지 규칙 한 줄을 `references/rules.md`에 추가한다. 규칙이 20줄을 넘으면 정리하고 변경 이력에 남긴다.
3-3. 증거 없는 완료 항목과 `open_items.md` 갱신을 최종 확인한다.
4. 사용자에게 8주 진행 상황과 최종 산출물(기획서 11.2절) 체크리스트 보고.

## 데이터 흐름

```
[claude-lead] → TeamCreate → [architect] ←SendMessage→ [QA]
      │                          │                        │
      │                          ↓                        │
      │                 protocol/motion_protocol.md        │
      │                          │                        │
      ├─ Agent(codex:codex-rescue, tracker spec) ──→ tracker/*.py
      ├─ Agent(codex:codex-rescue, unity spec)  ──→ unity/.../*.cs
      │                          │                        │
      └──────────── 산출물 도착 → SendMessage QA ──────────┘
                                  │
                          검증 결과 → lead
                                  │
                         재위임 또는 주차 종료
```

## 에러 핸들링

| 상황 | 전략 |
|------|------|
| Codex 위임 결과가 스펙과 다름 | QA가 원인 분류 → 구현 버그면 lead가 같은 스펙으로 1회 재위임, 스펙 모호성이면 architect가 스펙 개정 후 재위임 |
| codex:codex-rescue Bash 호출 실패/빈 응답 | 1회 재시도, 재실패 시 사용자에게 보고하고 해당 작업 보류 |
| architect/QA 팀원 유휴 | lead가 SendMessage로 상태 확인 후 재작업 지시 |
| 계약 불일치가 반복 발견 | architect가 스펙 자체를 더 구체화 (예: JSON 예시에 단위·범위 주석 추가) |

## 테스트 시나리오

### 정상 흐름
1. 사용자가 "1주차 시작해줘" 요청
2. Phase 1에서 저장소 골격 생성, 8주 일정 TaskCreate
3. Phase 2에서 3명 팀 구성 (Codex 2명은 위임 대상으로 별도 관리)
4. Phase 3에서 architect가 초기 스펙 없이도 가능한 카메라/포즈뷰어 작업을 codex-tracker-engineer에 위임
5. QA가 720p 입력에서 관절 표시되는지 검증
6. lead가 `_workspace/01_lead_summary.md` 작성, CLAUDE.md 갱신
7. 예상 결과: 1주차 완료 기준(기획서 8.1절) 충족 확인

### 에러 흐름
1. 3주차 UDP 연동 중 codex-unity-engineer 위임 결과가 시퀀스 필드명을 스펙과 다르게 구현
2. QA가 패킷 검증 중 필드명 불일치 발견, 원인을 "구현 버그"로 분류해 lead에게 보고
3. lead가 정확한 필드명을 명시해 codex-unity-engineer에 1회 재위임
4. 재위임 결과 QA 재검증 통과
5. 최종 요약에 재작업 이력 기록
