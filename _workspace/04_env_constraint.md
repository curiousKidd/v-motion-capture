# 4주차 환경 제약 실측 (claude-lead, 2026-09-22)

스펙 확정·구현 위임 **전에** lead가 직접 실행해서 확인한 사실. 추측 아님.

## 1. Unity 에디터는 설치돼 있다

- `/Applications/Unity/Hub/Editor/6000.3.4f1`, `/Applications/Unity/Hub/Editor/2022.3.62f3`
- 번들 Mono: `/Applications/Unity/Hub/Editor/6000.3.4f1/Unity.app/Contents/Resources/Scripting/MonoBleedingEdge/bin/{mcs,mono,monodis}`
- 단, **프로젝트가 없다**: `ProjectSettings/`, `.unity` 씬, VRM 모델 전무. 3주차와 동일.

## 2. 핵심 발견 — UnityEngine 수학 API는 헤드리스로 실행 불가

`UnityEngine.CoreModule.dll`을 참조해서 **컴파일은 된다**. 그러나 **실행이 안 된다.**

실측 재현:
```
mcs -noconfig -nostdlib -r:netstandard.dll -r:UnityEngine.CoreModule.dll probe.cs   # 컴파일 성공
mono probe.exe
  -> cant resolve internal call to "UnityEngine.Quaternion::Internal_FromToRotation_Injected"
```

두 가지 별개 원인이 겹쳐 있다:

| DLL 위치 | 결과 |
|---|---|
| `Resources/Scripting/Managed/UnityEngine/UnityEngine.CoreModule.dll` | **참조 전용(reference assembly)** — 메서드 본문 자체가 없음. 런타임 `FileNotFoundException` |
| `PlaybackEngines/MacStandaloneSupport/Variations/mono/Managed/UnityEngine.CoreModule.dll` | 본문은 있으나 네이티브 엔진 바인딩에 의존 — `*_Injected` internal call 해소 실패 |

`monodis`로 IL을 직접 확인한 결과:
```
FromToRotation -> Internal_FromToRotation -> Internal_FromToRotation_Injected  (네이티브, 관리 본문 없음)
Slerp          -> Internal_Slerp          -> Internal_Slerp_Injected           (동일)
```
`FromToRotation`, `Slerp`, `LookRotation`, `AngleAxis`, `Euler`는 전부 네이티브 엔진 구현이다.
**엔진 프로세스 밖에서는 절대 실행되지 않는다.**

## 3. 설계에 미치는 영향 (이번 주차 필수 제약)

QA가 회전 계산을 단위 테스트하려면, 회전 수학이 UnityEngine API를 **호출하지 않아야** 한다.

따라서 `HumanoidRetargeter.cs`는 다음과 같이 분리해야 한다:

- **순수 계층** — UnityEngine 타입/API 의존 0. 자체 `struct Vec3`/`struct Quat` + 직접 구현한
  외적·내적·정규화·쿼터니언 곱. 여기에 모든 회전 수식이 들어간다. `mcs`로 컴파일·실행·테스트 가능.
- **어댑터 계층** — `UnityEngine.Vector3`/`Quaternion` ↔ 순수 타입 변환, `Animator.SetBoneLocalRotation`
  적용. 한 줄짜리 변환만 있고 수학은 없다. 헤드리스 실행 불가 — 에디터 확보 후 검증.

즉 3주차 `MotionReceiverCore`(엔진 비의존) / `MotionReceiver`(MonoBehaviour 래퍼) 분리 패턴을
**한 단계 더 강하게** 적용한다: 3주차는 "MonoBehaviour만 분리"면 충분했지만, 4주차는
**UnityEngine 타입 자체가 순수 계층에 들어오면 안 된다.**

`Quaternion.FromToRotation`을 순수 계층에서 쓰면 QA는 단위 테스트를 **한 건도** 실행할 수 없다.

## 4. QA 컴파일 레시피 (검증된 것)

순수 계층(UnityEngine 참조 없음) — 3주차와 동일, 확실히 동작:
```
MBE=/Applications/Unity/Hub/Editor/6000.3.4f1/Unity.app/Contents/Resources/Scripting/MonoBleedingEdge/bin
$MBE/mcs -out:test.exe RetargeterCore.cs test.cs && $MBE/mono test.exe
```

어댑터 계층 — 컴파일 가능 여부까지만(실행 불가):
```
S=/Applications/Unity/Hub/Editor/6000.3.4f1/Unity.app/Contents/Resources/Scripting
NJ=$(find /Applications/Unity/Hub/Editor/6000.3.4f1 -name Newtonsoft.Json.dll | head -1)
$MBE/mcs -noconfig -nostdlib \
  -r:$S/NetStandard/ref/2.1.0/netstandard.dll \
  -r:$S/Managed/UnityEngine/UnityEngine.CoreModule.dll \
  -r:$S/Managed/UnityEngine/UnityEngine.AnimationModule.dll \
  -r:"$NJ" \
  -target:library -out:/tmp/adapter.dll \
  RetargeterCore.cs HumanoidRetargeter.cs MotionReceiverCore.cs
```

> **수정 (QA F-6, 2026-09-22):** 최초 작성한 레시피에는 `UnityEngine.AnimationModule.dll`이
> 빠져 있었다. `Animator`는 `CoreModule`이 아니라 `AnimationModule`에 있어서 그대로 실행하면
> `CS0246: The type or namespace name 'Animator' could not be found`로 실패한다.
> QA가 지적했고 lead가 직접 재현·수정 확인했다 — 위 레시피로 `Compilation succeeded`
> (`CS1701` netstandard 버전 가정 경고 1건만, 무해). **구현 결함이 아니라 이 문서의 오류였다.**
