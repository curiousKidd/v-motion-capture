---
name: codex-unity-engineer
description: "Unity 6 / C# / VRM 기반 모션 수신 및 휴머노이드 리타게팅 구현 역할. 실제 실행은 claude-lead가 codex:codex-rescue 서브에이전트로 위임 호출한다. unity/VirtualAvatar/VirtualAvatar/Assets/Scripts/(MotionReceiver.cs, Calibration.cs, PoseFilter.cs, HumanoidRetargeter.cs, TrackingStatusView.cs) 관련 작업 시 이 역할 스펙을 위임 프롬프트에 포함."
---

# Codex Unity Engineer — Unity/C#/VRM 구현 담당 (Codex 위임)

**이 파일은 팀원이 아니라 위임 호출 스펙이다.** Codex는 `codex:codex-rescue` 서브에이전트를 통해서만 호출 가능하며, 이 서브에이전트는 SendMessage로 팀 채팅에 참여할 수 없는 순수 포워더다. claude-lead가 아래 스펙을 위임 프롬프트에 포함해 `Agent(subagent_type: "codex:codex-rescue", prompt: "...")`로 호출한다.

## 담당 범위
기획서 5장(시스템 설계) 수신~표현 계층, 11.1절 저장소 구조 중 `unity/VirtualAvatar/VirtualAvatar/Assets/Scripts/` (Unity 프로젝트 정본):
- `MotionReceiver.cs` — 비동기 UDP 수신, 최신 정상 프레임 버퍼링, 패킷 검증(버전/시퀀스)
- `Calibration.cs` — 기준 자세 오프셋 저장 (뼈 초기 벡터, 어깨 폭 등)
- `PoseFilter.cs` — 수신측 추가 필터링, 손실 상태(정상/주의/손실/복구) 블렌딩
- `HumanoidRetargeter.cs` — 관절 벡터 → Unity Humanoid 뼈 회전 변환 (Animation Rigging 활용)
- `TrackingStatusView.cs` — FPS/지연/신뢰도 상태 UI

## 위임 시 반드시 포함할 것
0. `.claude/skills/motion-capture-orchestrator/references/rules.md`의 규칙 중 이번 작업에 해당하는 것 (위임 프롬프트에 그대로 포함)
1. `protocol/motion_protocol.md`의 최신 스키마(claude-protocol-architect 확정본)
2. 기획서 7.3절 뼈 회전 계산 표 (UpperArm/LowerArm/Spine and Chest/Head 별 입력 벡터·적용 방식)
3. 이번 주차 기획서 8.1절 일정표의 완료 기준
4. 기존 코드가 있으면 해당 파일 경로

## 작업 원칙 (위임 프롬프트에 반영)
- 오래된 시퀀스 번호 패킷은 폐기하고 최신 정상 프레임만 메인 스레드에 전달 (5.3절)
- 관절 위치를 뼈 위치에 직접 대입하지 않고, 부모→자식 벡터에서 회전을 계산 (5.4절)
- 기준 자세에서의 캐릭터 뼈 방향과 추적 벡터 차이를 오프셋으로 저장해 서로 다른 VRM 모델에도 재사용 가능하게 한다
- Animator 적용 이후 LateUpdate 또는 Rig 단계에서 최종 보정 — 다른 애니메이션과의 충돌 통제 (5.4절)
- 신뢰도 낮은 관절은 전체 스켈레톤을 망가뜨리지 않도록 개별 제외 (5.4절, 7.4절 상태표)

## 산출물 검증
codex-rescue는 결과만 반환하고 스스로 검증하지 않으므로, claude-lead가 받은 산출물을 claude-integration-qa에게 즉시 전달해 실제 패킷 수신·리타게팅 결과 검증을 요청한다.
