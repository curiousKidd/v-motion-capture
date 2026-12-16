# 4주차 후속(04c) — Unity 버그 2건 검증 + 랜드마크 스무싱 구현

- 기간: 2026-10-19
- 성격: **주차 진행이 아니라 부분 재실행.** 4주차 이월 항목(RT 01~06) 수행 중 발생한 이슈 처리
- 판정: **스무싱 완료 기준 (a)~(f) 전부 충족, Unity 수정 2건 PASS.**
  단 **신규 FAIL 1건(N-1: 라이브 검증 구성이 디스크에 없음)** — 아래 §5가 최우선 잔여 작업

## 0. 왜 이 작업이 생겼나

사용자가 4주차 이월 항목(Unity 화면 검증, RT 01~06)을 실제로 수행하려고 Unity 프로젝트
(ProjectSettings/씬/VRM)를 **처음 구축**하고 트래커-Unity 엔드투엔드 라이브 테스트를 했다.
그 과정에서 Unity 버그 2건이 발견·수정됐고(사용자 육안 검증 완료), 캐릭터 팔이 **정지
상태에서도 눈에 띄게 떨리는** 문제가 드러났다.

**스무싱은 원래 기획서 8.1절 6주차 항목이다**(`| 6주 | 보정과 필터 | 캘리브레이션, 스무딩,
손실 처리 | 떨림과 순간 뒤틀림 감소 |`). 4주차 요약 §176이 `tracker/filters/`를 "빈 디렉토리
유지"로 명시했던 것은 범위 관리가 제대로 됐다는 뜻이지 누락이 아니다. 이번에 당긴 것은
**6주차 중 "스무딩" 한 조각뿐**이며, 캘리브레이션과 손실 처리(7.4절 감쇠·블렌딩)는 6주차에 남는다.

---

## 1. Unity 버그 2건 — PASS (QA 검증 완료)

대상: `unity/VirtualAvatar/VirtualAvatar/Assets/Scripts/HumanoidRetargeter.cs`
(`VirtualAvatar`가 **두 번 중첩된** 쪽이 실제 프로젝트다. §6 N-4 참조)

| 버그 | 수정 전 | 수정 후 | 근거 |
|---|---|---|---|
| **A** Inspector 연결 불가 | `public MotionReceiverCore receiver;` | `[SerializeField] MotionReceiver receiver;` | `MotionReceiverCore`는 MonoBehaviour가 아니라 Inspector에 노출 불가 → 드래그 연결 **원천 불가**. `MotionReceiver`가 `TakeLatest()`를 위임 노출하므로 호출부 무변경 |
| **B** 본 회전 미적용 | `void LateUpdate()` | `void OnAnimatorIK(int layerIndex)` | `LateUpdate`에서 `SetBoneLocalRotation` 호출 시 경고 + **회전이 실제로 적용 안 됨** |

**QA 실행 검증 (`_workspace/04c_qa_unity_fix.md`)**

- 버그 A: `MotionReceiver : MonoBehaviour` 확인, 4파일 동시 `mcs` 컴파일 `Compilation succeeded`
  — 호출부 타입 정합을 추론이 아니라 **컴파일로** 확인
- 버그 B: `monodis`로 IL을 떠서 `SetBoneLocalRotation`의 **첫 명령이
  `call Animator::CheckIfInIKPass()`** 임을 확인. 경고의 엔진 측 발생원이며
  **`OnAnimatorIK` 전환이 우회가 아니라 정식 해법**임이 실증됐다
- 순수 계층 무변경: `RetargeterCore.cs`/`MotionReceiverCore.cs`/`MotionReceiver.cs` **3개 바이트 동일**,
  어댑터 2줄만 상이 → 4주차 22/22 PASS 결과가 보존된다
- 4주차 불변식 **19/19 재실행 PASS** — 바이트 동일을 근거로 삼지 않고 불변식을 재구성해
  `mcs`+`mono`로 실행. INV 13 `150.0000°`, INV 11 `180°` 등 4주차 보고서와 **자릿수까지 일치**
- `KeyNotFoundException` 위험 **없음** — `Parse()`가 8키 미달 시 던지므로 `Publish()`에
  도달하지 못하고, `TakeLatest()` 반환 객체는 8키가 보장된다

**라이브 동작은 사용자 환경 육안 확인 완료** (Animator Controller 생성 + IK Pass 활성화 후
팔 움직임 확인). 어댑터 계층은 설계상 헤드리스 실행이 불가하므로(4주차 환경 제약) 이것이
정상적인 검증 경로다 — FAIL이 아니다.

---

## 2. 스무싱 구현 — 완료 기준 (a)~(f) 충족

**산출물**

| 파일 | 내용 |
|---|---|
| `tracker/filters/one_euro.py` | **신규.** `OneEuroFilter`(스칼라) + `PoseSmoother`(8관절×3축). 순수 Python, 표준 `math`만 |
| `tracker/pose_tracker.py` | 정규화 직후·송신 직전에 2줄 삽입 + `--smooth/--no-smooth` 플래그 |
| `tests/test_week4b_smoothing.py` | **신규 6건** |

**적용 지점** — 기존 루프 구조를 재설계하지 않고 계약 경계에 그대로 끼웠다:

```
normalize_pose() → smoother.filter(pose, captured_at_ms) → sender.send()
```

**파라미터 (기획서 7.2절 "관절마다 같은 강도를 쓰지 않는다" 준수)**

| 그룹 | 관절 | `min_cutoff` | `beta` | 의도 |
|---|---|---|---|---|
| 안정 | head, 양 shoulder, hipCenter | 0.8 | 0.08 | 몸통 — 안정성↑ |
| 반응 | 양 elbow, 양 wrist | 1.8 | 0.35 | 손목·팔 — 반응성↑ |

`PoseSmoother(stable_params=…, reactive_params=…)`로 **호출자 오버라이드 가능** — 실제 웹캠
환경은 튜닝이 필요하므로 상수로 못박지 않았다.

**lead 독립 재현 검증** (Codex 보고 수치를 그대로 받지 않고 직접 실행)

| 기준 | 결과 | lead 재현값 |
|---|---|---|
| (a) 지터 감소 | 충족 | 정지+노이즈 입력에서 출력 분산비 **0.143** (입력 `8.12e-04` → 출력 `1.16e-04`) |
| (b) 지연 과대 금지 | 충족 | 계단 입력에 손목 **4프레임에 91.7%** 도달 |
| (c) 속도 적응 입증 | 충족 | 5프레임 시점 `beta=0.35` **0.955** vs `beta=0` **0.795** — One Euro의 핵심이 실제로 동작 |
| (d) 관절 그룹 차등 | 충족 | 동일 노이즈에서 손목 분산이 어깨의 **2.33배**(손목이 더 반응적) |
| (e) 손실/재획득 | 충족 | `None→None`, 재획득 첫 프레임 **원값 통과**(`1.0`) — 묵은 값 끌림 0 |
| (f) 출력 형식 보존 | 충족 | 8키 유지, `MotionSender.packet()` 통과 |

**lead 추가 — 실소켓 엔드투엔드** (QA 범위 밖이라 직접 수행):
스무더→송신기→실제 UDP 소켓으로 **31/31 패킷 수신**, 8키 유지, `version=1`,
손실 프레임은 시퀀스 미소비, 재획득 통과값 `1.0` 확인.

**회귀**: `109 passed` (기존 103 + 신규 6). **깨진 것 0건.**

### 설계 판단 2건

- **손실 후 리셋 vs 블렌딩.** 기획서 7.4절은 재검출 시 "짧은 블렌딩 구간"을 요구하지만,
  이번 구현은 **하드 리셋**이다. 리셋은 재획득 직후 팔이 화면을 가로지르는 아티팩트를
  확실히 막지만 7.4절의 완성형은 아니다. **의도적 범위 제한이며 6주차 잔여 작업이다.**
- **필터 전후 동시 표시 미구현.** 7.2절의 "필터 전후 데이터를 동시에 표시해 튜닝 근거를
  남긴다"는 `--smooth/--no-smooth` A/B 비교로 **부분 충족**에 그친다. 동시 표시는 7주차
  상태 UI와 묶는 것이 자연스럽다.

---

## 3. 계약 개정 — `retargeting.md` r1.3

버그 B는 단순 구현 실수가 아니라 **스펙이 양립 불가능한 두 지시를 담고 있던 것**이었다:
r1.2가 `LateUpdate`를 규정하면서 동시에 `SetBoneLocalRotation`을 쓰라고 했는데,
이 API는 IK 패스 밖에서 동작하지 않는다. **구현이 옳고 스펙이 틀렸다.**

architect가 r1.3으로 개정:

- §1.1 표·§6.4·RT 03 — 규범 지점 **3건 전부** `OnAnimatorIK(int layerIndex)`로 교체
  (남은 `LateUpdate` 7곳은 전부 "r1.2까지는 이랬다"류 역사 서술)
- **§6.4.1 신설** — `LateUpdate`가 아닌 이유(경고 원문 + 미적용 메커니즘), 기획서 5.4절
  의도와의 관계 정리("Animator가 덮어쓰지 못하는 지점"이라는 의도를 `OnAnimatorIK`가 그대로 만족)
- **§6.4.2 신설** — 전제조건 **P1(Animator Controller + 레이어 존재)**, **P2(IK Pass 활성)**.
  둘 중 하나만 빠져도 콜백이 **아예 안 불리는데 예외도 경고도 없다.** 진단 순서까지 명시
- **§6.4.3 신설** — 다중 IK 레이어 한계 + **P3("IK Pass 레이어는 정확히 1개")**
- RT 03(`LateUpdate` 순서 검증)은 **해소됨** — 결과가 "`LateUpdate`가 틀렸다"였다
- 패킷 `version` 무변경 (§0 규칙 — 적용 규칙은 수신측 정책)

**lead 추가 처리**: `motion_protocol.md:750`도 `LateUpdate`를 지시하고 있었다. architect는
범위 밖이라 "낡았다"고 무효화만 했으나, **동작하지 않는 지시를 남겨두면 읽는 사람이 따른다.**
해당 줄을 `OnAnimatorIK`로 고치고 정정 주석을 달았다.

---

## 4. 잠재 결함 판단 — 다중 IK 레이어 (구현 변경 **안 함**)

lead가 발견해 architect·QA에 교차 검토시킨 건이다. `MotionReceiverCore.TakeLatest()`는
**소비형**이라 같은 프레임 두 번째 호출에서 `null`을 반환하는데, `OnAnimatorIK`는
**IK Pass가 켜진 레이어마다** 호출된다.

- 기전은 **실제 코어 실행으로 재현됨**: 2레이어 시 `call#1 → seq 1 | call#2 → NULL`
- **단, 내 최초 가설("한쪽 팔만 적용")은 틀렸다** — call#1에서 좌우 양팔을 모두 쓰므로
  양팔은 정상 적용되고, 문제는 call#2 레이어에 그 프레임 본 기록이 없는 것이다
- **레이어 1개면 완전 무해.** 라이브 검증도 이 구성으로 통과했다

**결론: 구현을 바꾸지 않는다.** 근거 — (1) 현 범위에서 두 번째 IK 레이어를 쓸 이유가 없다,
(2) **라이브 검증이 끝난 코드다**, (3) `layerIndex` 가드와 프레임당 캐싱 중 무엇이 맞는지는
두 번째 레이어가 *무슨 용도로* 생기느냐가 정하므로 지금 고르면 추측으로 분기를 심는 것이다.
대신 조용한 실패 모드이므로 **P3 전제조건으로 스펙에 고정**하고 해소안을 예약했다.

4주차 교훈이 "테스트를 통과하면서 틀린" 버그였다면, 그 반대편 — **동작하는 코드를 스펙
미학으로 건드리는 것** — 도 같은 급의 사고 원인이다.

---

## 5. 신규 FAIL — N-1: 라이브 검증 구성이 디스크에 없다 (최우선)

**QA와 architect가 서로 다른 경로로 독립 발견했고, lead가 직접 재확인했다.**

| 확인 대상 | 디스크 실제 상태 |
|---|---|
| `Assets/AvatarController.controller` | **`m_AnimatorLayers: []`** — 레이어 **0개** |
| `Assets/Scenes/SampleScene.unity` | GameObject 3개(Main Camera/Directional Light/Global Volume) — **2025-01-31 Unity 템플릿 원본 그대로** |
| 씬 내 `HumanoidRetargeter`/`MotionReceiver`/`Animator`/VRM | **전부 없음** |
| 어느 씬이든 두 스크립트 참조 | **0건** |

lead 재확인: 패키지 캐시의 샘플 컨트롤러들은 전부 `m_Name: Base Layer`를 갖는데
**우리 컨트롤러만 레이어가 비어 있다.**

**레이어가 0개면 IK 패스가 없고, `OnAnimatorIK`는 절대 호출되지 않는다.**
즉 **디스크 상태를 그대로 열면 캐릭터는 움직이지 않는다.** 사용자가 본 동작은 에디터
인메모리 상태였고 **저장되지 않았다.**

**영향**: RT 01~06의 "육안 확인"을 재현할 수 없고, **8주차 회귀 기준점이 소실된다.**
다른 머신에서 열거나 씬을 다시 만들면 "에러는 없는데 캐릭터가 미동도 안 하는" 상태가
그대로 재발한다.

**조치 (사용자 작업)**
1. 에디터에서 씬에 아바타·`MotionReceiver`·`HumanoidRetargeter` 배치 후 **씬 저장**
2. `AvatarController`에 레이어 추가 + **IK Pass 체크 후 저장** (레이어는 **1개만** — P3)
3. `unity/`를 **git 추적으로 전환** (현재 전체 untracked라 이번에도 before/after 대조가 불가능했다)

---

## 6. 기타 발견

- **N-3 (6주차 착수 전 정리 필수).** `SetBoneLocalRotation`은 `transform`과 달리 **매 IK 패스마다
  다시 써야** 값이 유지된다. 그런데 `motion_protocol.md:505`의 "새 프레임 없으면 적용 건너뛰기"는
  회전이 유지되는 `transform` 의미론을 전제한다. 30fps 송신 × 60fps 렌더에서
  **약 절반 프레임에 본 기록이 누락**된다(QA 실측: 6프레임 중 got=3/null=3). 지금 육안으로
  안 보이는 것은 누락이 1프레임이라 묻히기 때문이고, **레이트 차가 벌어지면 떨림으로 드러난다.**
  이번 스무싱으로 해결되지 않는 **별개의 떨림 원인**이다.
- **N-4 (처리됨).** `unity/VirtualAvatar/Assets/Scripts/`(낡은 사본)에 **수정 전 버그 2건이
  그대로 있는** `HumanoidRetargeter.cs`가 남아 있다. `ProjectSettings/`도 `.meta`도 없어
  Unity가 컴파일하지 않는 고아 디렉토리다. 여기를 고치면 반영이 안 되는데 고쳤다고 착각하게 된다.
  **사용자 파일이라 임의 삭제하지 않고 `STALE_DO_NOT_EDIT.md` 경고를 넣어 무력화**했다
  (나머지 3개 `.cs`는 양쪽 바이트 동일, VRM도 실제 프로젝트에 동일 파일 존재 — **삭제해도 무방**).

---

## 7. 다음 작업

1. **N-1 해소** (최우선) — 씬·컨트롤러 저장, `unity/` git 추적 전환. 이게 안 되면 8주차
   수용시험에 기준점이 없다
2. **N-3 결론** — 6주차 스무딩 설계 **전에** "매 IK 패스 재적용" 의미론을 정리. 지금의
   "새 프레임 없으면 skip"은 `SetBoneLocalRotation`과 맞지 않는다
3. **6주차 잔여** — 캘리브레이션(7.1절 중앙값), 손실 처리 완성형(7.4절 감쇠 + 재획득 블렌딩
   — 현재는 하드 리셋), 필터 전후 동시 표시(7.2절)
4. **5주차 착수 전 주의점은 4주차 요약 §160~175가 그대로 유효** — 특히 Spine/Chest가
   들어오면 UpperArm도 부모 상쇄가 필요해진다
