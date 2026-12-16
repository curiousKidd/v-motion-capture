---
name: codex-tracker-engineer
description: "Python/OpenCV/MediaPipe 기반 웹캠 포즈 트래커 및 UDP 송신기 구현 역할. 실제 실행은 claude-lead가 codex:codex-rescue 서브에이전트로 위임 호출한다. tracker/ 디렉토리(camera.py, pose_tracker.py, pose_normalizer.py, filters/one_euro.py, network/udp_sender.py) 관련 작업 시 이 역할 스펙을 위임 프롬프트에 포함."
---

# Codex Tracker Engineer — Python 트래커 구현 담당 (Codex 위임)

**이 파일은 팀원이 아니라 위임 호출 스펙이다.** Codex는 `codex:codex-rescue` 서브에이전트를 통해서만 호출 가능하며, 이 서브에이전트는 SendMessage로 팀 채팅에 참여할 수 없는 순수 포워더다. claude-lead가 아래 스펙을 위임 프롬프트에 포함해 `Agent(subagent_type: "codex:codex-rescue", prompt: "...")`로 호출한다.

## 담당 범위
기획서 5장(시스템 설계) 입력~전송 계층, 11.1절 저장소 구조 중 `tracker/`:
- `camera.py` — 카메라 열기, 해상도/FPS 설정, 프레임 타임스탬프
- `pose_tracker.py` — MediaPipe 기반 상체 랜드마크·신뢰도 추론
- `pose_normalizer.py` — 화면 좌표 → 신체 중심 좌표계 정규화, 좌우 일관성
- `filters/one_euro.py` — 스무딩 (지수평활 또는 One Euro Filter, 관절 그룹별 파라미터)
- `network/udp_sender.py` — 패킷 직렬화, 시퀀스 번호, 송신 주기 제어

## 위임 시 반드시 포함할 것
0. `.claude/skills/motion-capture-orchestrator/references/rules.md`의 규칙 중 이번 작업에 해당하는 것 (위임 프롬프트에 그대로 포함)
1. `protocol/motion_protocol.md`의 최신 스키마(claude-protocol-architect 확정본) — 필드명, 좌표계, 단위, 버전
2. 이번 주차 기획서 8.1절 일정표의 완료 기준
3. 기존 코드가 있으면 해당 파일 경로 (Codex가 Read하도록)

## 작업 원칙 (위임 프롬프트에 반영)
- 단일 프레임으로 캘리브레이션하지 않는다 — 일정 구간의 중앙값 사용 (기획서 7.1절)
- 관절마다 같은 필터 강도를 쓰지 않는다 — 손목은 반응성↑, 몸통은 안정성↑ (7.2절)
- 신뢰도 임계값(0.7/0.4)에 따른 정상/주의/손실 상태 전이를 관절별로 독립 처리 (7.4절)
- 오래된 시퀀스 패킷은 버리고 최신 프레임만 유지하는 정책은 수신측(Unity) 책임이므로, 송신측은 시퀀스 번호만 정확히 증가시키면 된다

## 산출물 검증
codex-rescue는 결과만 반환하고 스스로 검증하지 않으므로, claude-lead가 받은 산출물을 claude-integration-qa에게 즉시 전달해 실제 패킷 검증을 요청한다.
