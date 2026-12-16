# 3주차 QA 보고서 — UDP 연동 경계면 검증

| 항목 | 값 |
|---|---|
| 판정 기준 | `protocol/motion_protocol.md` **v1.0** §10~§15 |
| 완료 기준 (기획서 8.1절 3주차) | "Unity에서 최신 프레임 수신" + "패킷 유실·순서 확인" |
| 검증 대상 | `tracker/network/udp_sender.py`, `tracker/pose_tracker.py`, `unity/VirtualAvatar/Assets/Scripts/MotionReceiverCore.cs`, `MotionReceiver.cs` |
| 검증일 | 2026-09-17 |
| **종합 판정** | **완료 기준 충족.** 실행 범위 17/20 항목 PASS, FAIL 0건. 미검증 3건(UDP 18/19/20)은 환경 제약 |

## 0. 요약

- **컴파일 상태: 정상.** 반송된 `MotionReceiverCore.cs:139` CS1501은 수정되어 있다. `RequiredNumber(RequiredProperty(source, "c"))`(1인자 오버로드)로 해결됐고, 두 파일 동시 컴파일이 **에러 0건**(경고는 CS1701 netstandard 버전 가정 1건뿐)으로 성공한다. 컴파일 불가 상태로 판정한 항목은 없다.
- **진짜 상호운용 성립.** Python `MotionSender`가 만든 실제 바이트열을 실제 `MotionReceiverCore`에 주입해 `accepted=5, parse=0`, `body` 8키가 `Dictionary`에 채워짐을 확인했다. 추가로 **실제 UDP 소켓을 경유한 라이브 송수신**(30fps, 60패킷)에서 `accepted=60`, 전 폐기 카운터 0을 확인했다. 11.2절 "Python과 Unity 예제 일치"는 문서 대조가 아니라 실행으로 성립한다.
- **FAIL 0건.** 구현 버그로 분류할 결함은 없다.
- **결함 아님 / 주의 2건**을 §4에 기록했다: (D-1) `catch { }`가 어셈블리 로드 실패를 `discardedParse`로 오집계하는 진단 함정, (D-2) JSON 중복 키 처리가 스펙 미정의.
- **2주차 회귀 없음.** `pytest tests/ -q` **103 passed**, W/H 순서·미러링 없음·stats 스로틀 모두 재확인.

## 1. §15 UDP 01~20 판정표

| ID | 항목 | 판정 | 근거 실측값 |
|---|---|---|---|
| UDP 01 | 스키마 왕복 | **PASS** | 실제 송신 바이트열 5패킷 주입 → `accepted=5 parse=0 range=0 version=0 oversize=0`. §11.1 5필드 타입·범위 전부 통과 |
| UDP 02 | 필드명 일치 | **PASS** | 최상위 키 `['version','sessionId','sequence','capturedAtMs','body']` 정확히 5개·스펙 순서. `body` 키 집합이 §11.6 8키와 일치, 수신측 `body.Count=8`, 각 `p.Length=3`. 대소문자 검증: `hipCenter`→`hipcenter`로 바꾼 패킷은 `parse=1`로 폐기(EDGE-D) |
| UDP 03 | 패킷 크기 | **PASS** | 실측 **462 바이트** × 5패킷 전부. ≤1200(상한) 및 ≤600(전형값 기준) 충족. 스펙 실측 범위 447~488 안 |
| UDP 04 | 소수 자리수 | **PASS** | 직렬화된 와이어 텍스트에 정규식 `-?\d+\.\d+` 적용 → 소수부 4자리 이상 **0건**. 공백 문자 0개(`separators=(',',':')` 준수) |
| UDP 05 | 시퀀스 단조 증가 | **PASS** | 5패킷 `sequence` = `0,1,2,3,4`. 수신측이 읽은 값도 `0,1,2,3,4`. **실패 프레임 혼입 시에도 번호 안 빔**: 라이브 60패킷 중 `send(None,...)` 3회 삽입 → `final_sequence=60`, `normalize_fail=3`, 수신측 `gaps=0` (§13 준수) |
| UDP 06 | 중복 폐기 | **PASS** | 동일 패킷 2회 → `accepted=1 discardedDuplicate=1 discardedOutOfOrder=0`. 카운터 **분리** 확인 |
| UDP 07 | 역전 폐기 | **PASS** | `seq 0,1,3,2` → `accepted=3 discardedOutOfOrder=1 sequenceGaps=1 discardedDuplicate=0`. 중복과 역전이 각각 자기 카운터로만 증가 |
| UDP 08 | 유실 관측 | **PASS** | `seq 0,1,5` → `accepted=3 sequenceGaps=3`. 갭이 있어도 채택(최신성 우선, §12.1) |
| UDP 09 | 재시작 회복 | **PASS** | `sid=111, seq 0..100` 뒤 `sid=222, seq 0`(더 큰 `capturedAtMs`) → `accepted=102 sessionResets=2`, `TakeLatest()`가 `sid=222/seq=0` 반환. 폐기되지 않음 |
| UDP 10 | 낙오 세션 거부 | **PASS** | 위 직후 `sid=111, seq=101, capturedAtMs`를 B보다 작게 → `discardedStaleSession=1`, `TakeLatest()`가 `null`(슬롯이 세션 B에 그대로 머묾) |
| UDP 11 | 버전 불일치 | **PASS** | `version=2` → `discardedVersion=1 accepted=1`(직전 정상분). v2 주입 후 `TakeLatest()`는 `null` — **슬롯 미갱신 증명**. `version=0`/`-1`도 각각 폐기(`discardedVersion=2`, EDGE-N) |
| UDP 12 | 파싱 실패 | **PASS** | 4종 각각 `discardedParse +1`: 잘린 JSON=+1, `body` 7키=+1, `p` 길이 2=+1, `capturedAtMs` 문자열=+1. 합계 `parse=4 accepted=0` |
| UDP 13 | 범위 위탈 | **PASS** | `p=11.0` → `discardedRange +1`, `c=1.5` → `discardedRange +1`. 합계 `range=2 accepted=0`, `TakeLatest()=null`. **경계 포함 확인**: `p=±10.0`, `c=0.0/1.0`은 채택(`accepted=2 range=0`) |
| UDP 14 | 과대 패킷 | **PASS** | 1300바이트 → `discardedOversize=1`, **`discardedParse=0`**(파싱 시도 없음). 경계: 정확히 1200바이트는 채택(`accepted=1`), 1201바이트는 `oversize=1` — §11.8 "1200 **초과** 폐기" 정확히 구현 |
| UDP 15 | 최신 프레임만 적용 | **PASS** | 한 프레임 동안 5패킷(`seq 0..4`) 도착 → `TakeLatest()`가 `sequence=4` 반환, `accepted=5`. 크기 1 슬롯이 미읽은 값을 덮어씀(§12.3) |
| UDP 16 | 재적용 방지 | **PASS** | 새 패킷 없이 `TakeLatest()` 2회 → 2번째 `null`. `sessionId`+`sequence` 동시 비교로 판정 |
| UDP 17 | `capturedAtMs` 폭 | **PASS** | `1790000000123` (13자리) > `int.MaxValue` = `True`. C# `long`으로 왕복 후 값 **완전 보존**. `sessionId` 실측 `2484948725` 역시 int32 초과 → §14의 `uint` 지정이 필수임을 재확인 |
| UDP 18 | 30분 연속 | **미검증** | §3 참조 — 30분 실행은 이 세션에서 수행하지 않았다. 대리 측정: 2초 라이브 30fps 60패킷에서 `parse=0 oversize=0 version=0`, `sequence` 최대 59 (int32 범위의 2.7×10⁻⁶%) |
| UDP 19 | `JsonConvert` 역직렬화 | **부분 검증 / 에디터 재확인 필요** | Unity 번들 `Newtonsoft.Json.dll`을 실제 참조해 `JObject.Parse` 경로로 실제 송신 바이트열의 `body` 8키를 `Dictionary<string,Joint>`에 채우는 것까지 **실행 확인**. 단 구현이 `JsonConvert.DeserializeObject<Packet>`이 아니라 `JObject.Parse` 수동 검증이며(§5 참조), Unity **런타임**(IL2CPP/Mono 플레이어)에서의 동작은 에디터 재확인 대상 |
| UDP 20 | 스레드 종료 | **부분 검증 / 에디터 재확인 필요** | `MonoBehaviour` 없이 `Start`/`OnDestroy` **본문과 동일한 소켓·스레드 시퀀스**를 재현: `Bind(127.0.0.1)` 성공(`ReceiveBufferSize=1048576`), 종료 시 `Join(200)` → **22ms에 종료**, `IsAlive=False`, 직후 **같은 포트 재바인드 성공**. 단 실제 `MonoBehaviour` 생명주기·에디터 재생 반복은 미검증 |

**실행 집계: PASS 17 / FAIL 0 / 미검증·부분검증 3 (UDP 18, 19, 20).**

## 2. 추가 경계값 검증 (§15 외 — 스펙 경계 확인차 자발 수행)

폐기 정책의 경계는 §15에 항목이 없어도 오탐·미탐이 숨기 쉬운 지점이므로 직접 주입해 확인했다. **전부 스펙대로 동작.**

| 케이스 | 기대 | 실측 | 판정 |
|---|---|---|---|
| `sequence=2147483648` (int32 초과) | `parse` | `parse=1` | OK |
| `sequence=-1` | `parse` | `parse=1` | OK |
| `sequence=1e3` (지수 표기) | `parse` (§11.1 타입 엄격성) | `parse=1` | OK |
| `sessionId=4294967295` (uint32 max) | 채택 | `accepted=1`, `sessionId=4294967295` | OK |
| `sessionId=4294967296` (초과) | `parse` | `parse=1` | OK |
| `sessionId=0` (§11.1 금지) | `parse` | `parse=1` | OK |
| `version=1.0` (소수 리터럴) | `parse` (§11.1) | `parse=1` | OK |
| `body=null` | `parse` | `parse=1` | OK |
| 잘못된 UTF-8 바이트 | `parse` | `parse=1` (strict `UTF8Encoding(false,true)`) | OK |
| `length`가 배열보다 짧음(절단) | `parse` | `parse=1` | OK |
| **모르는 최상위 키** 추가 (`"hands":{...}`) | **무시하고 채택** (§11.1) | `accepted=1 parse=0` | OK — 6.2절 전방 호환 성립 |
| `p=NaN` 베어 리터럴 | 폐기 | `range=1` (`parse`가 아니라 `range`) | OK — 사유 귀속만 다르고 폐기됨. §4 D-3 참조 |
| `p=1e400` (Infinity 오버플로) | 폐기 | `parse=1` | OK |
| 새 세션, `capturedAtMs` **같음** | 채택 (§12.2는 `<`만 거부) | `resets=2`, `sid=222` 채택 | OK — 스펙과 일치 |

## 3. 실행하지 못한 항목과 이유

**실행하지 못한 것을 통과로 적지 않았다.** 아래가 이 보고서의 핵심 한계다.

| 항목 | 왜 실행 못 했는가 | 언제 해소되는가 |
|---|---|---|
| **UDP 18 (30분 연속)** | 30분 실질 실행 시간이 이 검증 세션 예산을 넘는다. 또한 웹캠이 없어 30분 분량의 실제 추적 입력을 만들 수 없고, 합성 입력 30분은 MediaPipe 추론 부하를 재현하지 못해 "30분 연속 실행" 시험의 의미(추론+송신+수신 동시 부하 하의 안정성)를 충족하지 못한다 | 8주차 장시간 시험. 웹캠 확보 후 실기 수행 필요 |
| **UDP 19 (`JsonConvert`)** | (a) `unity/VirtualAvatar`는 **실제 Unity 프로젝트가 아니다** — 씬·`ProjectSettings`·`.meta` 파일이 없다. (b) Unity Hub만 설치돼 있고 GUI 에디터를 띄우지 않는다. 따라서 Unity 런타임(에디터 Mono / 플레이어 IL2CPP)에서의 역직렬화 동작은 재현 불가. 번들 Mono + 번들 `Newtonsoft.Json.dll`로 대리 실행까지가 한계 | 실제 Unity 프로젝트 생성 후 에디터에서 재확인 |
| **UDP 20 (스레드 종료)** | `MonoBehaviour`는 엔진 없이 **인스턴스화·실행이 불가**하다(타입 체크만 가능). `Start()`/`OnDestroy()`가 Unity 생명주기에 의해 호출되는 경로, 에디터 재생 반복 시의 바인드 실패는 에디터에서만 관측된다. 소켓·스레드 시퀀스 자체는 동일 코드로 대리 검증했다(§1 UDP 20 행) | 에디터에서 재생·정지 반복 시험 |
| 웹캠 실입력 | 환경에 웹캠을 가정하지 않았다(2주차와 동일). 합성 랜드마크(`types.SimpleNamespace`) 및 정적 이미지 픽스처로 대체 | 실기 확보 시 |
| 9.2절 종단 지연 | 스펙 §11.5가 명시적으로 **3주차 측정 불가**로 선언(적용=리타게팅이 4주차) | 4주차 |

**소켓 바인드 제약 여부:** 내 샌드박스에서는 UDP 루프백 바인드가 **막히지 않았다.** `127.0.0.1:19720/19721/19997/19998`에 바인드 성공했고 `SO_RCVBUF=1048576` 설정도 반영됐다. 따라서 바이트 직접 주입 우회를 쓸 필요가 없었고, **실소켓 경유 검증과 직접 주입 검증을 모두** 수행해 두 경로의 결과가 일치함을 확인했다(`accepted=5` / `accepted=60`).

## 4. 발견 사항과 원인 분류

FAIL은 없으나 기록할 사항 3건. **구현 버그 0건**, 진단 함정 1건, 스펙 모호성 2건.

### D-1 (진단 함정 / 구현 견고성) — `catch { }`가 어셈블리 로드 실패를 `discardedParse`로 오집계

`MotionReceiverCore.cs:66-67`

```csharp
try { packet = Parse(data, length); }
catch { counters.discardedParse++; return; }
```

**재현:** `Newtonsoft.Json.dll`이 실행 경로에 없는 상태로 하네스를 돌리면 정상 패킷 5개가 전부 `accepted=0 parse=5`로 집계된다. 실측:

```
FAIL UDP 01/02 interop | accepted=0 parse=5 range=0 version=0 oversize=0
```

**원인 분류: 구현 견고성 문제(버그 아님).** 스펙 §12.1이 `discardedParse`의 조건을 "UTF-8 디코드 실패, JSON 문법 오류, 필수 필드 누락, 타입 불일치, `body` 키 개수 ≠ 8, `p` 길이 ≠ 3"으로 열거했는데, 베어 `catch`는 그 열거에 없는 `FileNotFoundException`/`TypeLoadException`/`OutOfMemoryException`까지 흡수한다. 스펙 위반은 아니다(스펙은 예외 필터를 규정하지 않는다). 그러나 **패킷 내용 문제와 환경·설치 문제가 같은 카운터로 합쳐져** §12.1이 카운터를 분리한 목적("원인이 구분되지 않으면 순서 문제인지 파싱 문제인지 버전 문제인지 판정할 수 없다")이 이 경로에서만 무너진다.

claude-lead도 이 함정에서 한 번 잘못된 결론을 냈다고 보고했고, 나도 재현했다. **QA가 두 번 오진할 수 있는 지점은 실사용에서도 오진된다** — 4주차에 Unity 패키지 의존이 늘면 재발 확률이 오른다.

**권고(3주차 필수 아님, 4주차 착수 전 처리 권장):** `catch (JsonException)` + `catch (DecoderFallbackException)` + `catch (ArgumentException)`으로 좁히고, 그 밖의 예외는 삼키지 않거나 별도 카운터/로그로 분리한다. 한 줄 변경 수준이다.

### D-2 (스펙 모호성) — JSON 중복 키 처리 미정의

동일 패킷에 `"sequence"`가 두 번 나타나면(`"sequence":0,"sequence":5`) 구현은 **마지막 값(5)을 채택**하고 패킷을 정상 수용한다(`accepted=1`, `resultingSeq=5`).

**원인 분류: 스펙 모호성.** §11.1은 "추가 필드 금지"와 타입 엄격성을 규정하지만 **중복 키는 언급이 없다**. Newtonsoft의 last-wins가 JSON 관행상 합리적이고, 정상 송신기가 중복 키를 만들 수 없으므로(Python `dict` 직렬화) **3주차 실질 위험은 없다.** 다만 계약에 공백이 있으면 다른 파서(System.Text.Json은 기본 last-wins, 일부 구현은 예외)로 교체할 때 조용히 동작이 바뀐다.

**권고:** architect 판단 사항. "중복 최상위 키는 파서 기본 동작에 맡긴다(규범 아님)" 한 줄을 §11.1에 넣으면 닫힌다. `version` 증가 대상이 아니다(동작 변경 없음).

### D-3 (스펙 모호성, 경미) — `NaN` 베어 리터럴의 폐기 사유 귀속

`"p":[NaN,0.1,-0.2]`는 `discardedParse`가 아니라 `discardedRange`로 집계된다. Newtonsoft가 베어 `NaN`을 `JTokenType.Float`로 파싱해 통과시키고, 이어지는 범위 검사 `!(value >= -10f && value <= 10f)`가 NaN 비교 특성상 `false`를 내어 잡아낸다.

**원인 분류: 스펙 모호성(경미).** §11.6은 "`NaN`/`Infinity`는 JSON 규격상 존재할 수 없다 … 송신기가 이를 내보내면 파싱 실패가 된다"고 적어 `discardedParse`를 암시하지만, 카운터 귀속을 규범으로 못박지는 않았다. **폐기 자체는 확실히 일어나므로 안전성 문제는 없다** — 잘못된 좌표가 캐릭터에 적용될 경로는 없다. 카운터 이름만 다르다. §14.2 정본 예제도 동일하게 범위 검사에서 NaN을 거부하도록 주석(`// NaN도 거부`)을 달아 놓았으므로 **구현은 정본 예제 의도와 일치**한다. 3주차 조치 불필요.

## 5. 정본 예제와 구현의 구조적 차이 (결함 아님, 기록용)

§14.2 정본 예제는 `JsonConvert.DeserializeObject<Packet>`(POCO 역직렬화)를 쓰는데, 구현 `MotionReceiverCore.Parse`는 `JObject.Parse` + 수동 토큰 타입 검증을 쓴다.

**판정: 결함 아님. 오히려 스펙 준수도가 더 높다.** 이유: §11.1 타입 엄격성("`1.0`·`1e3`·`"1"`은 규격 위반")은 POCO 역직렬화로 **구현할 수 없다** — `JsonConvert`는 `"version":1.0`이나 `"version":"1"`을 `int`로 관용 변환해 통과시킨다. `JTokenType.Integer`를 직접 확인하는 현 구현만이 §11.1을 실제로 집행한다. 실측으로 확인했다: `version=1.0` → `parse=1`, `sequence=1e3` → `parse=1`, `capturedAtMs="..."` → `parse=1`.

즉 **정본 예제(§14.2)가 자기 스펙(§11.1)을 완전히 집행하지 못하는 예제**이고, 구현이 그 간극을 메웠다. UDP 19의 판정 문구가 "`JsonConvert.DeserializeObject<Packet>`가 `body` 8키를 `Dictionary`로 채운다"로 적혀 있어 **구현과 판정 기준이 형식상 어긋난다** — architect가 §15 UDP 19 문구를 "Newtonsoft로 `body` 8키가 `Dictionary`로 채워진다"로 완화하거나, §14.2 예제에 타입 엄격성 한계를 주석으로 남기는 것을 권고한다. **구현 재작업 대상이 아니다.**

## 6. 2주차 회귀 검증

| 주의점 | 결과 | 근거 |
|---|---|---|
| (a) `normalize_pose`에 올바른 W,H | **OK** | `pose_tracker.py:100` `height, width = frame.shape[:2]` → `:106` `normalize_pose(..., width, height)`. 순서 정상. 480×640 비정사각 프레임으로 **순서가 결과를 바꿈을 실증**: 정순 `head.Y=0.7031` vs 역순 `head.Y=1.2500` — 즉 이 순서는 load-bearing이고 현재 코드가 정순이다 |
| (b) 추론 입력 프레임 미러링 없음 | **OK** | `grep -n "cv2.flip" tracker/*.py` → **일치 0건**. `pose_tracker.py:98` 주석도 의도를 명시 |
| (c) stats print 폭주 안 함 | **OK** | `pose_tracker.py:41-54`가 `pose_normalizer._stats`를 1초 스로틀 버전으로 교체. 200회 연속 `normalize_pose` 호출 → stats 출력 **1줄**(200줄 아님) |
| 정규화 무회귀 | **OK** | `pytest tests/ -q` → **103 passed** (0.03s) |
| 송신기 자체 점검 | **OK** | `python tracker/network/udp_sender.py` exit 0 |
| 정규화기 자체 점검 | **OK** | `python tracker/pose_normalizer.py` 정상, degenerate 케이스에서 `normalize_fail=1` |

**§13 규칙 재확인:** `send(pose) → send(None) → send(pose)` 후 `_sequence=2`, `normalize_fail=1` — 실패 프레임이 번호를 소비하지 않는다. §11.4.2 랩어라운드: `_sequence`를 `MAX_SEQUENCE+1`로 강제 후 `packet()` → 새 `sessionId` 발급 + `sequence=0`.

## 7. claude-lead 실측값과의 교차 검증

lead가 제공한 실측표와 **불일치 0건**. 독립 재현 결과:

| 항목 | lead 실측 | 내 실측 | 일치 |
|---|---|---|---|
| 정상 5패킷 interop | `accepted=5 parse=0` | `accepted=5 parse=0` | 일치 |
| UDP 06 중복 | `accepted=1 dup=1` | `accepted=1 dup=1 oo=0` | 일치 |
| UDP 07 `0,1,3,2` | `accepted=3 oo=1 gaps=1` | `accepted=3 oo=1 gaps=1 dup=0` | 일치 |
| UDP 08 `0,1,5` | `accepted=3 gaps=3` | `accepted=3 gaps=3` | 일치 |
| UDP 09 재시작 | `accepted=102 resets=2` | `accepted=102 resets=2`, `sid=222/seq=0` 채택 | 일치 |
| UDP 10 낙오 세션 | `stale=1`, 세션 222 유지 | `stale=1`, `TakeLatest()=null`(슬롯 유지) | 일치 |
| UDP 11 `version=2` | `ver=1`, 슬롯 미갱신 | `ver=1 accepted=1`, v2 후 `TakeLatest()=null` | 일치 |
| UDP 12 파싱 4종 | `parse=4` | `parse=4` (4종 각각 +1 개별 확인) | 일치 |
| UDP 13 범위 | `range=2` | `range=2`, 추가로 경계 ±10.0/0.0/1.0 채택 확인 | 일치 |
| UDP 14 1300B | `over=1 parse=0` | `over=1 parse=0`, 추가로 1200=채택 / 1201=oversize | 일치 |
| UDP 15 / 16 | `seq=4` / `null` | `seq=4` / `null` | 일치 |
| UDP 17 | `1790000000123` 보존 | `1790000000123` 보존, `> int32` | 일치 |
| Newtonsoft 로드 실패 함정 | 정상 패킷이 `parse=5`로 오집계 | **재현 성공** — `accepted=0 parse=5` | 일치 |

**차이가 있는 값 1건(결함 아님):** 패킷 크기가 lead는 **480바이트**, 나는 **462바이트**다. 원인은 **픽스처 좌표 차이**(내 합성 랜드마크가 만든 좌표의 유효 소수 자리수가 더 적음)이며, 둘 다 스펙 §11.8 실측 범위 447~488바이트 안에 있다. 크기가 좌표값에 따라 변동하는 것은 스펙이 명시한 정상 동작이다. 불일치로 보고할 사안이 아니다.

**lead가 요청한 미수행 영역 3건 모두 수행:** UDP 04(와이어 텍스트 정규식 검증), `pose_tracker.py` 파이프라인 합성 랜드마크 구동(2주차 주의점 1·2 회귀), UDP 18/19/20 불가 사유 명시.

## 8. 범위 검토 (3주차 초과 기능 유입 여부)

| 확인 | 결과 |
|---|---|
| 4주차 리타게팅 / VRM | 없음. `grep -rn "Retarget\|VRM\|HumanoidRetargeter"` → 0건. **의도된 범위 제한, 결함 아님** |
| 6주차 필터 / 캘리브레이션 | `tracker/filters/` 디렉토리가 존재하나 **빈 디렉토리**(파일 0개). 자리표시자이며 코드 유입 아님. `grep -rn "one_euro\|OneEuro\|PoseFilter\|Calibrat"` → 0건 |
| 3주차 범위 초과 기능 | **없음.** 수신측은 §12 상태기계 + 카운터까지만, 송신측은 §11 직렬화 + 송신까지만 구현. `MotionReceiver.cs`에 `host` 필드가 `[SerializeField]`로 있으나 FR 10("포트 설정 저장")의 범위 내이며 바인드 주소 설정은 정당 |

`MotionReceiver.cs`의 `MonoBehaviour` 래퍼 / `MotionReceiverCore.cs`의 엔진 비의존 분리는 lead 지시에 따른 테스트 가능성 확보이며, 스펙 §14.2 단일 클래스 예제와의 구조 차이는 검증 편의를 위한 의도된 분리다(§5 참조).

## 9. 재현 절차 (명령어 그대로)

```bash
cd /Users/kidd.curious/IDE_MINE/v-motion-capture

# ---------- 환경 변수 ----------
U=/Applications/Unity/Hub/Editor/6000.3.4f1/Unity.app/Contents
MCS=$U/Resources/Scripting/MonoBleedingEdge/bin/mcs
MONO=$U/Resources/Scripting/MonoBleedingEdge/bin/mono
NS=$U/Resources/Scripting/NetStandard/ref/2.1.0/netstandard.dll
UE=$U/Resources/Scripting/Managed/UnityEngine/UnityEngine.CoreModule.dll
NJ=$U/PlaybackEngines/MacStandaloneSupport/Newtonsoft.Json.dll
CORE=unity/VirtualAvatar/Assets/Scripts/MotionReceiverCore.cs
WRAP=unity/VirtualAvatar/Assets/Scripts/MotionReceiver.cs

# ---------- 0. 컴파일 확인 (MonoBehaviour 포함 타입 체크) ----------
# -noconfig -nostdlib 필수: 없으면 CS0433 중복 타입이 쏟아져 진짜 오류가 묻힌다
"$MCS" -noconfig -nostdlib -target:library -out:/tmp/qa_full.dll \
  -r:"$NS" -r:"$UE" -r:"$NJ" "$CORE" "$WRAP"
# 기대: Compilation succeeded (경고 CS1701 1건만)

# ---------- 1. 2주차 회귀 ----------
.venv/bin/python -m pytest tests/ -q          # 기대: 103 passed
.venv/bin/python tracker/network/udp_sender.py; echo "exit=$?"   # 기대: exit=0
grep -n "cv2.flip" tracker/*.py || echo "no cv2.flip -> OK"
grep -n "normalize_pose(result" tracker/pose_tracker.py          # width, height 순서 확인

# ---------- 2. 실제 송신 바이트열 생성 ----------
# 웹캠 없이 types.SimpleNamespace 합성 랜드마크 33개 사용
#   -> 스크래치패드의 gen.py 가 pkts/p0.bin .. p4.bin 을 만든다
# 핵심: 소수 자리수는 와이어 텍스트에 정규식을 걸어 검증한다
#   bad = [m for m in re.findall(r'-?\d+\.\d+', txt) if len(m.split('.')[1]) > 3]
#   기대: len(bad) == 0, " " not in txt

# ---------- 3. UDP 01~17 하네스 (직접 주입) ----------
cp "$NJ" /tmp/                # ★필수: 없으면 정상 패킷이 전부 parse로 오집계된다 (D-1)
"$MCS" -noconfig -nostdlib -target:exe -out:/tmp/qa_harness.exe \
  -r:"$NS" -r:"$NJ" "$CORE" /tmp/qa_harness.cs
"$MONO" /tmp/qa_harness.exe <패킷디렉토리>
# 기대: ALL CHECKS PASSED (21개 체크)

# ---------- 4. D-1 함정 재현 (DLL 없는 디렉토리에서 실행) ----------
mkdir -p /tmp/qa_nodll && cp /tmp/qa_harness.exe /tmp/qa_nodll/
"$MONO" /tmp/qa_nodll/qa_harness.exe <패킷디렉토리> | head -3
# 기대: FAIL ... accepted=0 parse=5   <- 스펙 위반이 아니라 어셈블리 로드 실패

# ---------- 5. 실소켓 라이브 송수신 (Python -> C#) ----------
"$MONO" /tmp/qa_live.exe 19721 > /tmp/live_out.txt 2>&1 &
# READY 대기 후 30fps 60패킷 + send(None) 3회 삽입
.venv/bin/python <스크래치패드>/live_send.py 19721
cat /tmp/live_out.txt
# 기대: accepted=60, 전 폐기 카운터 0, gaps=0, latest seq=59 keys=8
#       송신측: sent=60 final_sequence=60 normalize_fail=3  (§13 번호 미소비)

# ---------- 6. 소켓 수명주기 (UDP 20 대리) ----------
"$MONO" /tmp/qa_sock.exe <패킷디렉토리>
# 기대: BIND_OK rcvbuf=1048576 / SOCKET_INTEROP accepted=5
#       SHUTDOWN joinedWithin200ms=True elapsedMs=22 / REBIND_OK

# ---------- 7. 경계값 프로브 ----------
"$MONO" /tmp/qa_edge.exe
# 기대: EDGE-A~O 전부 스펙 기대와 일치 (§2 표 참조)
```

**하네스 파일 위치:** `/tmp/qa_harness.cs`, `/tmp/qa_sock.cs`, `/tmp/qa_live.cs`, `/tmp/qa_edge.cs` 및 스크래치패드의 `gen.py`, `live_send.py`, `pipeline_test.py`. **저장소에 커밋하지 않았다**(지시대로). 재현이 필요하면 이 보고서 §9와 §1/§2의 기대값으로 재작성 가능하다.

**재현 환경:** macOS Darwin 25.6.0, Python 3.12.0 (`.venv`, cv2 4.11.0, mediapipe 0.10.21), Unity 6000.3.4f1 번들 Mono, Newtonsoft.Json 13.0.0.

## 10. 결론과 다음 조치

**3주차 완료 기준 판정: 충족.**

- "Unity에서 최신 프레임 수신" → UDP 01/02/15/16 PASS. 실제 송신 바이트열과 실소켓 경유 모두에서 `accepted` 증가, `TakeLatest()`가 최신 `sequence`만 반환하고 재호출 시 `null`.
- "패킷 유실·순서 확인" → UDP 05~10 PASS. 중복/역전/낙오세션이 **분리된 카운터**로 집계되고, 갭이 `sequenceGaps`로 관측되며, 재시작이 영구 정지 없이 회복된다.

**재작업 위임 불필요.** FAIL 0건, 구현 버그 0건.

**후속 조치 3건 (3주차 통과를 막지 않음):**

| # | 내용 | 대상 | 시점 |
|---|---|---|---|
| 1 | D-1 베어 `catch` 범위 좁히기(`JsonException`/`DecoderFallbackException`/`ArgumentException`) — 환경 오류가 `discardedParse`로 위장하는 것을 막는다 | lead → Codex(unity) | 4주차 착수 전 권장 |
| 2 | §15 UDP 19 판정 문구를 구현(`JObject.Parse` 수동 검증)과 정합하게 완화, 또는 §14.2 예제에 타입 엄격성 한계 주석 추가 (§5) | architect | 4주차 스펙 개정 시 |
| 3 | §11.1에 중복 최상위 키 처리 한 줄 추가 (D-2) | architect | 낮은 우선순위 |

**에디터 확보 후 재확인 필수 3건:** UDP 18(30분 연속), UDP 19(Unity 런타임 역직렬화), UDP 20(`MonoBehaviour` 생명주기 + 에디터 재생 반복 바인드).
