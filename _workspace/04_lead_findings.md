# 4주차 lead 직접 검토 발견 (2026-09-22)

Codex 산출물을 QA에 넘기기 전 lead가 직접 코드를 읽고 실측한 결과.

## L-1 (구현 버그, 재작업 필요) — 굽힘 클램프의 반평행 NaN

**위치:** `RetargeterCore.cs:119`

```csharp
Vec3 perpendicular = Normalize(directionLower - directionUpper * Dot(directionUpper, directionLower));
```

**문제:** `dU`와 `dL`이 정확히 반평행(bend = 180°)이면 괄호 안이 정확히 영벡터가 된다.
`Normalize`는 `v * (1f / Length(v))`이고 영벡터 가드가 없다 → `1/0 = Inf` → `(NaN, NaN, NaN)`.

이 NaN이 `FromTo`로 들어가 NaN 쿼터니언이 되고, retargeting.md §2.4/INV 12가
막으려던 바로 그 실패("NaN 쿼터니언은 캐릭터를 사라지게 한다")가 발생한다.

**실측 재현 (Codex 파이프라인 그대로 — DampZ → Normalize → 클램프):**

입력 `S=(0.5,0,0)`, `E=(1.3,0,0)`, `W=(0.5,0,0)` (전완을 위팔 위로 정확히 접음)
```
dU = (1.0, 0.0, 0.0)
dL = (-1.0, 0.0, 0.0)
cos = -1.0  bend = 180.00deg  -> 150 제한 초과, 클램프 진입
perp = (0.0, 0.0, 0.0)   |perp| = 0.0
Normalize -> (nan, nan, nan)
```

**도달 가능성:** 깨끗한 float32 입력에서 도달한다. 특별한 반올림 사고가 필요 없다.

**왜 INV 01~12가 못 잡는가:** INV 07(클램프)은 `bend ≈ 169.98°`를 쓴다 —
`perp`가 살아 있어 정상 통과한다. INV 11(반평행)은 `qUpper`의 `FromTo`만 보고
클램프 경로를 타지 않는다. 즉 **스펙의 12개 불변식 어느 것도 이 경로를 밟지 않는다.**
Codex의 INV 01/02/05 자체 점검이 PASS인 것도 사실이고, 그 PASS는 이 버그와 무관하다.

**원인 분류: 구현 버그.** 스펙 §2.4는 `EPS_ZERO` 가드와 "NaN을 만들지 않는다"를
명시했고 §4.4는 "평면 안에서 되돌린다"고만 했다. Codex가 `FromTo`에는 degenerate
가드를 넣었으면서 자기가 추가한 클램프 경로에는 같은 가드를 빠뜨렸다.

**수정 방향(최소):** `perp` 길이가 `EPS_ZERO` 미만이면 `FromTo`의 `antiparallel()`과
같은 규칙으로 결정적 보조축을 고른다(`cross(dU, +Y)`, 평행하면 `cross(dU, +Z)`).
bend=180°는 물리적으로 전완이 위팔에 완전히 겹친 상태이므로 150°로 되돌릴 평면을
결정론적으로 하나 골라주면 된다.

## L-2 (스펙 공백, 재작업 아님) — 불변식이 클램프 degenerate를 안 덮는다

L-1이 통과한 근본 원인은 §7.2에 "클램프 경로의 반평행" 항목이 없다는 것이다.
INV 07(정상 초과)과 INV 11(FromTo 반평행)이 따로 있을 뿐, 둘의 **교집합**이 없다.
→ INV 13 신설 권고: `S=(0.5,0,0) E=(1.3,0,0) W=(0.5,0,0)`에서 NaN/Inf 없음 +
`|q| ≈ 1.0` + 결정적(같은 입력 2회 = 같은 값).

## L-1 수정 확인 (lead 직접 컴파일·실행, 2026-09-22)

Codex 수정본을 lead가 직접 `mcs`로 컴파일해 실행한 결과. **Codex 보고를 믿지 않고 재현함.**

```
PASS  INV13 finite         qLower=(0,0,0.9659259,0.258819)
PASS  INV13 |q|=1          |q|=1
PASS  INV13 bend=150       angle=150
PASS  INV13 deterministic  bitwise equal
PASS  INV07 clamp=150      angle=150        (회귀 유지)
PASS  INV05 qUpper         z=0.7071068 w=0.7071068
PASS  INV05 qLower         z=-0.7071068 w=0.7071068   (부모 상쇄 유지)
```

수정 방식도 적절하다: 클램프 경로에 **명시적 분기**를 넣었고 `Normalize`는 건드리지 않았다
(영벡터 가드를 `Normalize`에 넣었다면 다른 호출 지점에서 조용히 `(0,0,0)`이 되어 더
찾기 어려운 형태로 터졌을 것 — 재작업 지시에 이 점을 명시했고 그대로 반영됨).

## D1~D6 (r1.1 신설) lead 직접 검증

architect가 r1.1에서 추가한 degenerate 목록 6건을 현재 구현에 직접 실행:

```
PASS  D1 fromTo antiparallel  U=(0,0,1,0)              L=(0,0,0,1)              bendL=0.00
PASS  D2 clamp antiparallel   U=(0,0,0,1)              L=(0,0,0.965926,0.258819) bendL=150.00
PASS  D3 clamp dU=+Y (+Z br)  U=(0,0,0.707107,0.707107) L=(0,-0.965926,0,0.258819) bendL=150.00
PASS  D4 zero E-S             U=(0,0,0,1)              L=(0,0,0,1)              bendL=0.00
PASS  D5 zero W-E             U=(0,0,0,1)              L=(0,0,0,1)              bendL=0.00
PASS  D6 pure +Z              U=(0,-0.707107,0,0.707107) L=(0,0,0,1)            bendL=0.00
```
전부 유한, `|q|=1.000000`, 결정적(2회 호출 비트 단위 동일).
**D3(보조 벡터 `+Z` 분기)가 INV 13에 안 덮이는 경로인데 정상 동작 확인** — D2와 D3 둘 다
`bendL=150.00`으로 실제 클램프가 일어난다(NaN만 없고 보정을 생략한 구현이면 180.00이 나온다).

## r1.1 개정 경위 (architect)

내가 L-1을 보고하자 architect가 자기 r1.0 수식도 같은 입력에서 틀렸음을 발견했다 —
Codex는 NaN으로 즉시 들켰지만, **r1.0 수식은 `cross(dU,dL)=0` 가드에 걸려 보정을 생략하고
`bend=180°`를 그대로 통과시켰다.** 예외도 시각적 이상도 없어 테스트 없이는 영원히
발견되지 않는, NaN보다 위험한 실패 모드다. 그래서 INV 13은 "NaN 없음"이 아니라
**`angleOf(qLower)=150.00°`까지** 검사한다.

추가로 §7.2 전수 감사에서 3건 더 발견: INV 12의 "어떤 입력에서도"를 D1~D6 명시 목록으로,
INV 06의 "임의의 자세들"을 명시 3자세로, INV 04의 왼팔 입력 누락을 보완.
§7.2.2에 불변식 작성 규칙(normalize 호출 지점마다 degenerate 시험 / "어떤 입력에서도" 금지)을 신설.

## 확인된 사항 (문제 없음)

- 순수 계층 `RetargeterCore.cs`에 `UnityEngine` 참조 **0건** (grep 확인) — §1.1 준수
- 어댑터 `HumanoidRetargeter.cs`에 회전 수학 **0건** — 변환·대입만
- §4.3 부모 상쇄 `Rotate(Conjugate(upper), directionLower)` 존재 (line 122) — architect가
  경고한 최대 리스크는 올바르게 구현됨
- §6.2 LowerArm의 UpperArm 종속 `lowerApplied = upperApplied && ...` (line 111) 존재
- 상수 4개(`EPS_PARALLEL`, `EPS_ZERO`, `Z_WEIGHT`, `C_MIN`) 명명 상수로 노출
- `LateUpdate` + `SetBoneLocalRotation` 사용, `TakeLatest()` null이면 미적용 (§6.4)
