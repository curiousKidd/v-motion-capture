# 4주차 후속 — Unity 버그 2건 수정 코드 레벨 검증 (claude-integration-qa, 2026-10-19)

| 항목 | 내용 |
|------|------|
| 대상 | `unity/VirtualAvatar/VirtualAvatar/Assets/Scripts/HumanoidRetargeter.cs` (버그 A/B 수정본) |
| 판정 기준 | `protocol/motion_protocol.md` v1.0, `protocol/retargeting.md` r1.2 |
| 실행 환경 | `MonoBleedingEdge/bin/{mcs,mono,monodis}` (Unity 6000.3.4f1 번들) |
| 실행 여부 | 순수 계층 **실행 검증**, 어댑터 계층 **컴파일 검증**, Unity API 규약 **IL 역어셈블 검증** |

> ## 결론 — 수정 2건 자체는 PASS. 단 **신규 위험 3건(N-1/N-2/N-3)** 발견
> 버그 A/B 수정은 정합하며 4주차 순수 계층도 무영향(19/19 재실행 PASS).
> 그러나 **저장된 씬/컨트롤러에 사용자의 라이브 구성이 하나도 반영돼 있지 않다(N-1, 최우선)**.

---

## §1. 판정표

| ID | 검증 항목 | 판정 | 근거 |
|----|-----------|------|------|
| **A-1** | `MotionReceiver`가 `MonoBehaviour` 상속 | **PASS** | `MotionReceiver.cs:7` `public sealed class MotionReceiver : MonoBehaviour` |
| **A-2** | `public MotionPacket TakeLatest()` 위임 노출 | **PASS** | `MotionReceiver.cs:46` `public MotionPacket TakeLatest() { return core.TakeLatest(); }` |
| **A-3** | 호출부 `receiver.TakeLatest()` 타입 변경 후 컴파일 | **PASS** | 4파일 동시 컴파일 `Compilation succeeded`(§2.1). 반환형 `MotionPacket` 동일 → 호출부 무변경 타당 |
| **A-4** | `[SerializeField]`로 Inspector 노출 가능 | **PASS** | `MonoBehaviour` 파생 + `[SerializeField]` → private도 직렬화. 수정 전 `MotionReceiverCore`는 순수 클래스라 노출 불가였던 것이 맞음 |
| **B-1** | `OnAnimatorIK(int)` 시그니처가 Unity 콜백 규약 일치 | **PASS** | `void OnAnimatorIK(int layerIndex)` — MonoBehaviour 파생, 반환형 void, int 1개. 규약 정확히 일치 |
| **B-2** | `SetBoneLocalRotation`이 IK 패스를 실제로 요구 | **PASS** | IL 역어셈블: 메서드 **첫 명령**이 `call instance void Animator::CheckIfInIKPass()`(§2.2). 사용자가 본 경고의 엔진 측 발생원이며, `OnAnimatorIK` 전환이 **정식 해법임을 실증** |
| **B-3** | `TakeLatest` 소비 정책 × `OnAnimatorIK` 호출 빈도 충돌 | **조건부 위험** | 기전 재현됨 → **N-2** 참조. IK 레이어 1개면 무해, 2개 이상이면 실제 결함 |
| **C-1** | `RetargeterCore.cs` 코어 무변경 | **PASS** | 어댑터 2줄만 상이(§2.3). 코어·수신기 3파일 **바이트 동일** |
| **C-2** | 4주차 INV 01~13 + D1~D6 재실행 | **PASS (19/19)** | §2.4. 4주차 보고서와 **자릿수까지 일치** |
| **C-3** | `packet.body[...]` 8키 보장 (KeyNotFoundException) | **PASS** | 3계층 모두 강제(§2.5). 예외 위험 **없음** |
| **D-1** | 저장된 씬/컨트롤러에 라이브 구성 반영 | **FAIL** | **N-1** — 씬에 스크립트 부재, 컨트롤러 레이어 0개 |
| **RT 01~06** | 화면 거동 | **사용자 환경에서 육안 확인 완료** | 팔 실제 구동 확인. FAIL 아님 |

판정 집계: **PASS 11 / FAIL 1(N-1) / 조건부 1(N-2) / 육안확인 6**

---

## §2. 실행 근거

### 2.1 어댑터 계층 컴파일 (A-3)

4파일 동시 컴파일 — 버그 A의 타입 변경이 실제로 타입 체크를 통과하는지가 핵심:

```
mcs -noconfig -nostdlib -r:netstandard.dll -r:UnityEngine.CoreModule.dll \
    -r:UnityEngine.AnimationModule.dll -r:Newtonsoft.Json.dll -target:library \
    RetargeterCore.cs HumanoidRetargeter.cs MotionReceiverCore.cs MotionReceiver.cs
-> Compilation succeeded - 1 warning(s)   (CS1701 netstandard 버전 가정, 무해)
```

4주차 F-6에서 누락됐던 `AnimationModule.dll`을 포함했고, 이번에는 `MotionReceiver.cs`까지 넣어 **`receiver.TakeLatest()`가 새 타입에서 해소되는지 실제로 확인**했다. 통과.

### 2.2 `SetBoneLocalRotation`의 IK 패스 강제 (B-2)

`monodis`로 `UnityEngine.AnimationModule.dll` IL 확인:

```
.method public hidebysig instance default void
       SetBoneLocalRotation (valuetype UnityEngine.HumanBodyBones humanBoneId,
                             valuetype UnityEngine.Quaternion rotation) cil managed
{
    IL_0000:  nop
    IL_0001:  ldarg.0
    IL_0002:  call instance void class UnityEngine.Animator::CheckIfInIKPass()   <-- 첫 명령
    ...
}
```

메서드 본문 **최초 실행 명령**이 `CheckIfInIKPass()`다. 사용자가 본 경고 문구의 발생원이 이 지점이며, `LateUpdate`에서는 이 검사를 통과할 수 없다. **버그 B의 진단과 수정 방향이 둘 다 정확하다** — 경고를 억제한 우회가 아니라 엔진이 요구하는 정식 호출 지점으로 옮긴 것이다.

### 2.3 코어 무변경 확인 (C-1)

`Assets/Scripts/`(구 사본)와 `VirtualAvatar/Assets/Scripts/`(실 프로젝트) `diff`:

| 파일 | 결과 |
|---|---|
| `RetargeterCore.cs` | **identical** |
| `MotionReceiverCore.cs` | **identical** |
| `MotionReceiver.cs` | **identical** |
| `HumanoidRetargeter.cs` | 2줄만 상이 — `public MotionReceiverCore receiver;` → `[SerializeField] MotionReceiver receiver;`, `void LateUpdate()` → `void OnAnimatorIK(int layerIndex)` |

보고된 수정 **정확히 2건 외에 다른 변경 없음**. 어댑터만 바뀌고 코어는 무변경이라는 요건 충족.

### 2.4 4주차 단위시험 재실행 (C-2)

`RetargeterCore.cs`가 바이트 동일이라는 사실만으로 통과를 주장하지 않고, 불변식을 재구성해 **실제 실행**했다:

```
PASS INV 01  rot(90y,(0,0,1))=(1.000000,0.000000,0.000000)
PASS INV 02  upper=(0,0,0,1.000000) lower=(0,0,0,1.000000)
PASS INV 03  upper=(0,0,0,1.000000)
PASS INV 04  R=(0,0,-0.707107,0.707107) 90.00deg / L=(0,0,0.707107,0.707107)
PASS INV 05  lower=(0,0,-0.707107,0.707107) lowerIsIdentity=False
PASS INV 06  90.0000 90.0000 90.0000
PASS INV 07  clamped=150.0000deg unclamped=90.0000deg
PASS INV 08  c=0.39 held=True ; c=0.40 (boundary >=) updated=True
PASS INV 09  upperHeld=True lowerHeld=True
PASS INV 10  rightFrozen=True leftMoved=True
PASS INV 11  (0,0,1.000000,0) 180.00deg deterministic=True
PASS INV 12  bad=0 max||q|-1|=1.192E-007
PASS INV 13  (0,0,0.965926,0.258819) 150.0000deg |q|=1.00000000
PASS D1..D6  전부 유한, |q|=1 (D3~D6 0.99999990, 허용오차 내)
TOTAL pass=19 fail=0
```

INV 13 `(0,0,0.965926,0.258819)` 150.0000°, INV 11 180°, D6 `(0,-0.707107,0,0.707107)` 등 **4주차 보고서 §1 수치와 자릿수까지 일치**. 신뢰도 경계(0.39/0.40)와 L-1 회귀(INV 13)도 재확인. 어댑터 변경이 순수 계층에 **영향 없음**을 실행으로 증명.

### 2.5 8키 보장 — KeyNotFoundException 위험 (C-3)

`packet.body["leftShoulder"]` 직접 인덱싱은 **안전하다**. 3계층이 독립으로 강제한다:

| 계층 | 강제 지점 |
|---|---|
| 계약 | `motion_protocol.md:215` "`body` 객체 **정확히 8키**", `:348` "8키 중 하나라도 없으면 규격 위반 → 파싱 실패 처리" |
| 송신 | `udp_sender.py:29` `if set(pose) != set(KEYS):` 로 거부 |
| 수신 | `MotionReceiverCore.Parse()` — `body.Count != Keys.Length` → `JsonException`, 이어서 `RequiredObject(body, name)`를 8키 전부에 대해 호출 |

핵심은 **`Parse()`가 던지면 `Publish()`에 도달하지 못한다**는 점이다(`HandleDatagram`의 `catch { discardedParse++; return; }`). 따라서 `latestFrame`에 들어간 패킷은 8키 완비가 보장되고, `TakeLatest()`가 반환하는 객체도 마찬가지다. 또한 `§6`에 따라 저신뢰 관절도 키를 생략하지 않고 낮은 `c`와 함께 보내므로, 가림 상황에서도 키가 사라지지 않는다. **조치 불요.**

---

## §3. 신규 위험 (별도 분리 — 수정은 lead 판단)

### N-1 (최우선, FAIL) 라이브 검증 구성이 디스크에 저장되지 않았다

사용자가 육안 확인한 구성이 **저장된 에셋 어디에도 없다.** 실측:

| 확인 대상 | 디스크 상태 |
|---|---|
| `Assets/Scenes/SampleScene.unity` 의 GameObject | `Main Camera`, `Directional Light`, `Global Volume` **3개뿐** |
| 씬 내 `HumanoidRetargeter`(guid `f61cd82…`) | **없음** |
| 씬 내 `MotionReceiver`(guid `514b1f2…`) | **없음** |
| 씬 내 `Animator` 컴포넌트 | **0개** (`grep -c "^Animator:"` = 0) |
| 씬 내 VRM 캐릭터 | **없음** (`Assets/VRM/*.vrm` 파일은 임포트돼 있으나 씬에 배치 안 됨) |
| `Assets/AvatarController.controller` | `m_AnimatorLayers: []` — **레이어 0개** |
| `SampleScene.unity` 수정 시각 | **2025-01-31** (Unity 템플릿 원본 그대로) |

씬의 MonoBehaviour 3건은 GUID 대조 결과 전부 URP의 Camera/Light/Volume 컴포넌트였다.

**모순의 의미:** 레이어가 0개면 IK 패스가 존재하지 않아 `OnAnimatorIK`는 **절대 호출되지 않는다**. 씬에 Animator도 스크립트도 없다. 즉 디스크 상태 그대로 Unity를 열면 **캐릭터는 움직이지 않는다** — 사용자가 본 동작은 에디터 인메모리 상태였고, 씬(Cmd+S)과 컨트롤러가 저장되지 않았다.

> `AvatarController.controller`는 21:48에 **쓰였는데도** 레이어가 비어 있다. 생성만 되고 레이어 추가분이 저장되지 않은 것으로 보인다.

**영향:** 재현 불가. 에디터를 닫는 순간 라이브 검증 결과가 소실되며, RT 01~06의 "육안 확인 완료"를 **누구도 다시 확인할 수 없다**. 8주차 회귀 시험의 기준점이 사라진다.

**권고:** 사용자에게 (1) 씬 저장, (2) Animator Controller에 Base Layer + **IK Pass 체크 저장**, (3) `unity/`를 git 추적으로 전환(현재 전체 untracked라 before/after 대조가 불가능했던 원인). 저장 후 **N-2의 레이어 수를 확정**할 수 있다.

### N-2 (조건부 결함) IK 레이어 2개 이상이면 한쪽 팔이 적용되지 않는다

lead의 가설은 **기전상 정확하다.** `MotionReceiverCore.cs:102-113`의 `TakeLatest()`는 소비형이며, 반환 직전 `appliedSessionId`/`appliedSequence`를 갱신해 같은 프레임 재호출 시 `null`을 반환한다. 실제 코어를 실행한 재현:

```
=== Scenario 2: TWO IK layers (2 OnAnimatorIK calls/frame) ===
  frame 1 call#1 -> seq 1 | call#2 -> NULL  <-- early-return, bones NOT written
  frame 2 call#1 -> seq 2 | call#2 -> NULL
  frame 3 call#1 -> seq 3 | call#2 -> NULL
```

`HumanoidRetargeter.cs:13`의 `if (packet == null) return;`가 두 번째 호출을 즉시 종료시킨다.

**다만 "한쪽 팔만 움직인다"는 아니다.** 현재 구현은 call#1 하나에서 좌우 양팔을 모두 쓰므로(`:14-15`), 레이어가 2개여도 call#1에서 양팔이 정상 적용된다. 문제는 **call#2에 해당하는 레이어에 그 프레임의 본 기록이 없다**는 것이고, 증상은 레이어 가중치 구성에 따라 떨림/블렌딩 약화로 나타난다. 레이어가 1개면 **완전히 무해**하다.

**현재 디스크 상태는 레이어 0개**라 확정이 불가능하다(N-1 선결). 저장 후 Base Layer 1개뿐이라면 **조치 불요**다.

**선제 조치가 필요하다면 가장 짧은 수정** — 프레임당 1회만 소비하고 결과를 재사용:

```csharp
int lastIkFrame = -1;

void OnAnimatorIK(int layerIndex)
{
    if (receiver == null) return;
    if (lastIkFrame != Time.frameCount)      // 프레임당 1회만 소비
    {
        MotionPacket packet = receiver.TakeLatest();
        if (packet != null) { /* Apply 2회 */ }
        lastIkFrame = Time.frameCount;
    }
    // 캐시된 회전을 매 호출 재적용
}
```

> ponytail 관점: 레이어가 1개로 확정되면 이 코드는 **쓰지 않는 게 맞다**. 발생하지 않는 조건을 위한 상태 변수는 YAGNI다. N-1 저장 후 레이어 수를 보고 결정할 것을 권고한다.

### N-3 (계약 불일치) 두 계약 모두 `LateUpdate`를 명시 — 개정 필요

이번 수정은 코드를 고쳤지만 **계약 문서는 그대로다.** 현재 구현과 계약이 어긋난다:

| 문서 | 문구 |
|---|---|
| `motion_protocol.md:750` | "4주차 리타게터는 **`LateUpdate`에서** `TakeLatest()`를 호출한다" |
| `retargeting.md:49` | 어댑터 계층 책임에 "**`LateUpdate` 생명주기**" 명시 |
| `retargeting.md:452` | "`motion_protocol.md` §14.2 마지막 줄이 이미 확정: 어댑터 계층은 **`LateUpdate`에서** `TakeLatest()`를 호출한다 … `Update`에서 하면 Animator가 그 뒤에 덮어쓴다" |

`retargeting.md:452`의 근거(기획서 5.4절 "Animator 적용 이후 LateUpdate에서 최종 보정")는 `transform.localRotation` 직접 대입을 전제한 서술이다. 그러나 같은 문서 `:454`가 `SetBoneLocalRotation`을 쓰라고 지정했고, 이 API는 §2.2에서 확인했듯 **IK 패스 밖에서는 동작 자체가 불가능**하다. 즉 **r1.2는 내부적으로 양립 불가능한 두 지시를 담고 있었고**, 버그 B는 구현 실수라기보다 **이 스펙 모순이 발현된 것**이다. 원인 분류는 **"스펙 자체의 모호함"** 쪽이 더 정확하다.

추가로 소비 정책의 전제가 바뀐 점을 짚어 둔다. `motion_protocol.md:505`는 새 프레임이 없으면 적용을 건너뛰도록 정하고 그 이유를 "같은 값 재적용은 필터를 왜곡한다(6주차)"로 밝혔다. 이는 **한 번 쓴 회전이 유지되는** `transform` 의미론에서 성립한다. `SetBoneLocalRotation`은 IK 패스마다 다시 써야 하는 API이므로, 새 프레임이 없는 프레임(30fps 송신 × 60fps 렌더에서 약 **절반**)에 본 기록이 누락된다:

```
=== Scenario 4: 6 render frames, 3 packets (60fps render / 30fps feed) ===
  got=3 null=3
```

**6주차 스무딩 설계 전에 반드시 정리해야 한다.** 매 IK 패스에 "마지막으로 계산된 회전"을 재적용할지(권장), 아니면 보간할지를 architect가 정해야 하며, 어느 쪽이든 `:505`의 "적용을 건너뛴다"는 문장은 개정 대상이다. 현재 육안으로 문제가 없어 보이는 것은 30fps 송신과 렌더 레이트가 가까울 때 누락 프레임이 1프레임짜리라 시각적으로 묻히기 때문으로, 레이트가 벌어지면 떨림으로 드러날 수 있다.

**→ architect 협의 대상** (r1.3 / motion_protocol §12.3 개정).

### N-4 (경미) 중복 스크립트 사본이 혼동을 유발한다

`unity/VirtualAvatar/Assets/Scripts/`(구 사본, 9/22)와 `unity/VirtualAvatar/VirtualAvatar/Assets/Scripts/`(실 프로젝트, 10/19)가 공존하며, 구 사본은 **수정 전 코드**를 담고 있다(`MotionReceiverCore receiver` + `LateUpdate`). Unity가 읽는 것은 후자뿐이다. 이번에는 이 차이가 before/after 대조에 유용했으나, 앞으로 **구 사본을 수정하고 반영이 안 된다고 오진할 위험**이 크다. 삭제 권고.

---

## §4. 미검증 항목 및 사유

| 항목 | 사유 |
|---|---|
| RT 01~06 (화면 거동) | **사용자 환경 육안 확인 완료** — FAIL 아님. 단 N-1로 재현 불가 |
| `OnAnimatorIK` 실제 호출 횟수 | Unity 에디터 런타임 필요. 현 디스크 상태는 레이어 0개라 정적 판정 불가(N-1 선결) |
| 어댑터 런타임 동작 | `*_Injected` 네이티브 의존으로 헤드리스 실행 불가(4주차 `04_env_constraint.md` §2에서 기확인). 컴파일까지만 검증 |
| 30분 연속 가동 / MonoBehaviour 생명주기 | 3주차부터 8주차 이월 유지 |

---

## §5. 원인 분류 요약 (재위임 판단용)

| 발견 | 원인 | 수신자 |
|---|---|---|
| 버그 A 수정 | 구현 — **수정 완료, 정합 확인** | — |
| 버그 B 수정 | **스펙 모호**(r1.2가 `LateUpdate`와 `SetBoneLocalRotation`을 동시 지시) — 코드는 수정됨 | architect(문서 개정) |
| **N-1** 저장 누락 | **사용자 작업 환경** | 사용자 (씬·컨트롤러 저장 + git 추적) |
| **N-2** 다중 IK 레이어 | 구현 — **N-1 해소 후 조건부** | lead (레이어 수 확정 후 판단) |
| **N-3** 계약 불일치 | **스펙** | architect (r1.3 / §12.3) |
| **N-4** 중복 사본 | 작업 위생 | lead |
