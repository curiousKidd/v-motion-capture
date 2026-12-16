# motion_protocol — 좌표계 + UDP 패킷 명세

| 항목 | 값 |
|---|---|
| 문서 상태 | **v1.0** (3주차 확정 — 좌표계 §1~§9 + UDP 패킷 봉투 §10~§15) |
| 확정일 | 2026-09-17 |
| 근거 | 기획서 1.4절(동일 PC 로컬 통신), 5.1/5.3절(UDP·최신 프레임만 적용), 5.4절(좌표계), 6.1/6.2절(패킷 스키마·필수 규칙), 7.3절, 8.1절 3주차 완료 기준 "Unity에서 최신 프레임 수신 / 패킷 유실·순서 확인", 11.2절 검수 기준 "Python과 Unity 예제 일치" |
| 적용 대상 | `tracker/pose_normalizer.py` 출력, `tracker/network/udp_sender.py`, `unity/.../MotionReceiver.cs` |
| 소비자 | 3주차 송수신 파이프, 4주차 Unity 리타게터 |

**`version` 현재 값 = 1.** §1~§8(좌표계)은 v0.3에서 확정되어 이 개정에서 **변경되지 않았다**. v1.0은 §10~§15(UDP 봉투)를 신규 추가한 것이다.

이 문서가 정의하는 좌표계는 **8주 내내 고정**한다. 변경 시 `version` 증가와 두 구현(Python/Unity) 동시 반영 확인이 필수다(5.4절, 10장 "좌표계 불일치").

## 1. 손잡이 (handedness)

**왼손 좌표계(left-handed), Y-up으로 고정한다.**

선정 이유: 최종 소비자인 Unity가 왼손 Y-up이므로, 왼손계로 고정하면 4주차 Unity 수신기에서 축 부호 반전 코드가 아예 없어진다 — 부호 반전은 좌표계 불일치 버그의 가장 흔한 발생 지점이다.

**이 축 조합이 왼손계인 근거(검증 가능):** 오른손계 카메라 기준 `(ex=이미지 우측, ey=이미지 위, ez=카메라를 향하는 쪽)` 으로 2절 축을 표현하면 `X = −ex, Y = +ey, Z = +ez` 다. 오른손 외적은 `X × Y = −ez = −Z` 이므로, 이 조합에서 `Z`는 오른손 외적의 반대 방향 — 즉 **왼손계**다. 기저 행렬 `[X Y Z]` 의 행렬식은 `−1` 이다(실측 확인). 손잡이는 `X`와 `Z` 중 **정확히 한 축만** 반전시킨 결과이므로, 세 축 부호를 임의로 바꾸면 이 성질이 깨진다.

## 2. 축 방향

축은 **피험자(subject) 기준**이다. 카메라 기준이 아니다. 정면·준정면 전제(1.4절)에서 두 기준은 근사적으로 일치하지만, 몸통이 회전해도 축 정의가 흔들리지 않도록 기준을 피험자로 못박는다.

| 축 | 방향 | 단위 |
|---|---|---|
| +X | 피험자 본인의 **오른쪽**(right_shoulder가 있는 쪽) | shoulder-width unit |
| +Y | **위**(머리 방향) | shoulder-width unit |
| +Z | 피험자가 **바라보는 방향**(정면 전제에서는 카메라를 향하는 쪽) | shoulder-width unit (신뢰 낮음, 5절 참조) |

세 축은 이 순서로 왼손계를 이룬다(`X × Y = Z`, 왼손 규칙). 검증: 오른쪽·위·시선 방향 = 왼손 엄지/검지/중지.

Unity 매핑: 이 3축은 Unity 아바타 **로컬 공간**의 X/Y/Z와 그대로 일치한다(아바타 자신의 오른쪽 +X, 위 +Y, 아바타가 바라보는 정면 +Z). 부호 반전 없이 그대로 쓸 수 있다는 것이 1절 손잡이 선택의 이유다. 단 아바타를 화면에서 정면으로 보이게 배치하면 아바타의 로컬 +Z는 월드에서 카메라 쪽(−Z 등)을 향하므로, **월드 변환은 4주차 Unity 수신기가 아바타 루트 회전으로 처리한다** — 프로토콜은 로컬 좌표만 정의한다.

### 2.1 화면 좌표와의 매핑

MediaPipe NormalizedLandmark(미러링하지 않은 원본 프레임): `x` 0~1 이미지 좌측→우측 증가, `y` 0~1 이미지 **상단→하단** 증가, `z` 상대 깊이(이미지 폭과 같은 스케일, 카메라에 가까울수록 음수).

| 프로토콜 축 | 화면 좌표 원천 | 부호 | 이유 |
|---|---|---|---|
| X | 이미지 `x` | **반전(−)** | 미러링 없는 프레임에서 카메라를 마주 본 사용자의 **왼쪽(idx 11 left_shoulder)이 더 큰 이미지 x**에 나타난다. 따라서 이미지 x 증가 = 피험자 왼쪽 = **−X** |
| Y | 이미지 `y` | **반전(−)** | 이미지 y는 아래로 증가, 프로토콜 Y는 위가 + |
| Z | 랜드마크 `z` | **반전(−)** | X를 반전해 왼손계를 만들었으므로 손잡이 보존을 위해 Z도 반전한다. 결과적으로 프로토콜 +Z는 "MediaPipe z가 더 작은 쪽 = 카메라에 더 가까운 쪽"이 된다 — 즉 **이 좌표계에서 +Z는 카메라를 향하는 방향**이고, 정면을 보는 피험자의 시선 방향과 일치한다(2절 축 표와 동일) |

`pose_tracker.py`는 현재 `cv2.flip`을 호출하지 않는다(확인 완료). 프리뷰 표시용으로 좌우 반전을 넣더라도 **정규화 입력 프레임은 절대 미러링하지 않는다**. 미러링 여부가 바뀌면 X 부호 규칙 전체가 뒤집히므로, 프리뷰 반전과 랜드마크 입력 프레임을 분리해야 한다.

## 3. 원점, 스케일, 변환 수식

### 3.1 원점과 스케일

| 항목 | 정의 |
|---|---|
| 원점 | 어깨 중심 `S = (L11 + L12) / 2` (좌우 어깨 랜드마크의 중점) |
| 스케일 | 어깨 폭 `w = ‖(L11.x − L12.x, L11.y − L12.y)‖` — **이미지 평면 2D 거리만 사용**(z는 신뢰도가 낮아 스케일 기준에 넣지 않는다) |

이미지 `x`/`y`는 0~1 정규화값이지만 **종횡비가 반영되어 있지 않다**. 픽셀 등방성을 맞추기 위해 이미지 폭 `W`, 높이 `H`에 대해 정규화 전 `y` 를 `y · (H / W)` 로 보정한다(아래 수식의 `ŷ`).

### 3.2 변환 수식 (정본)

랜드마크 `i`의 MediaPipe 값 `(x_i, y_i, z_i)`, 프레임 크기 `W × H`, `a = H / W`:

```
ŷ_i = y_i · a
S   = ((x_11 + x_12)/2, (ŷ_11 + ŷ_12)/2)
w   = sqrt((x_11 − x_12)² + (ŷ_11 − ŷ_12)²)

X_i = −(x_i − S.x) / w
Y_i = −(ŷ_i − S.y) / w
Z_i = −z_i / w
```

- `X`,`Y` 는 원점 이동 후 스케일 나눗셈. `Z` 는 **원점 이동을 하지 않는다** — MediaPipe z는 이미 힙 중심 근처를 기준으로 하는 상대값이고 어깨 중심 기준 재원점화는 의미 있는 정확도를 주지 않는다. 스케일만 `w` 로 맞춘다(z 스케일이 이미지 폭 기준이므로 `w` 로 나누면 shoulder-width unit과 차원이 맞는다).
- 세 축 모두 부호가 `−` 로 동일하다. 이것은 손잡이의 근거가 **아니다**(부호 일관성만으로는 손잡이가 결정되지 않는다). 손잡이 근거는 1절에 있다. 다만 구현에서 한 축만 부호를 빠뜨리는 실수가 가장 흔하므로 세 축의 부호를 테스트로 고정한다(8절).

### 3.3 Degenerate case: 어깨 폭 ≈ 0

측면 자세, 검출 불량, 어깨 가림 시 `w → 0` 이면 나눗셈이 폭발한다.

| 조건 | 처리 |
|---|---|
| `w < 0.02` (정규화 이미지 폭의 2%) | 해당 프레임을 **정규화 실패로 판정**. 좌표를 내보내지 않고 `None`(또는 프레임 스킵)을 반환하고 실패 카운터를 증가시킨다 |
| `c(11) < 0.5` 또는 `c(12) < 0.5` | 위와 동일하게 정규화 실패 처리 (원점·스케일 자체를 신뢰할 수 없다) |
| 직전 유효 `w` 재사용 | **2주차에서는 하지 않는다.** 마지막 안정값 유지·감쇠 정책은 7.4절 소관이며 6주차 손실 처리에서 다룬다 |

정규화 실패는 예외가 아니라 정상 흐름이다. 프레임 통계에 `normalize_fail` 카운트로 남긴다(9.2절 추적 가용률의 기초).

## 4. 단위

**shoulder-width unit(어깨 폭 = 1.0) 단일 단위로 고정한다. 미터는 사용하지 않는다.**

- 근거: 단일 웹캠은 절대 스케일을 복원할 수 없다(10장 "단일 카메라 깊이 오차"). 미터를 표방하면 근거 없는 정확도를 주장하게 된다. 신체 비율 기반 단위는 체형·카메라 거리 차이를 자동 흡수해 5.4절의 리타게팅 오프셋 전략과도 맞는다.
- **혼용 금지(6.2절)**: 한 패킷 안에 미터와 정규화 단위를 섞지 않는다. 픽셀값·이미지 정규화값(0~1)도 프로토콜 밖으로 내보내지 않는다. 디버그 목적으로 원본 이미지 좌표가 필요하면 프로토콜 필드가 아닌 별도 로그로 남긴다.
- 대략적 감각: 어깨 폭 1.0 기준으로 위팔 길이 ≈ 0.8, 어깨→골반 중심 ≈ 1.3 수준. 절대 길이 검증에는 사용할 수 없는 참고값이다.

## 5. Z 축 취급 (2주차 결정)

MediaPipe z는 단안 추정값으로 신뢰도가 낮다. 2주차에서는 **스케일만 맞춰 그대로 통과시키고, 신뢰 낮음을 문서와 로그에 명시한다.**

| 결정 | 내용 |
|---|---|
| 통과 여부 | 통과시킨다 (3.2 수식대로 `−z/w`) |
| 원점 이동 | 하지 않는다 (3.2 참조) |
| 검증 범위 | 2주차 좌우·축 방향 테스트는 **X, Y만 엄격히 검증**한다. Z는 부호 규칙(카메라에 가까울수록 +)만 확인하고 크기는 검증하지 않는다 |
| 하류 사용 제한 | 4주차 팔 리타게팅은 X/Y를 주 신호로 쓰고 Z는 보조 가중으로만 쓴다. 정확도 근거로 삼지 않는다 (10장 "2D와 상대 깊이 혼합") |

## 6. 관절 이름 ↔ BlazePose 인덱스 (2주차 상체 서브셋 확정)

키 이름은 6.1절 패킷 예시의 camelCase를 따른다. **이 키 이름이 3주차 JSON `body` 키가 되므로 여기서 확정한다.** BlazePose 인덱스 이름은 피험자 본인 기준(anatomical)이며, 프로토콜 키의 left/right도 동일하게 피험자 본인 기준이다(거울 기준이 아니다).

| 프로토콜 키 | BlazePose 인덱스 | 산출 방식 |
|---|---|---|
| `head` | 0 (nose) | 직접 변환 |
| `leftShoulder` | 11 | 직접 변환 |
| `rightShoulder` | 12 | 직접 변환 |
| `leftElbow` | 13 | 직접 변환 |
| `rightElbow` | 14 | 직접 변환 |
| `leftWrist` | 15 | 직접 변환 |
| `rightWrist` | 16 | 직접 변환 |
| `hipCenter` | 23, 24 중점 | `(L23 + L24)/2` 변환 후 |

FR 02 범위(머리, 어깨, 팔꿈치, 손목, 골반 중심)를 정확히 8개 키로 충족한다.

- `shoulderCenter`는 키로 내보내지 않는다 — 정의상 항상 원점 `(0,0,0)` 이라 중복이다.
- 귀(7,8)·눈(2,5)은 7.3절 Head 회전 계산 입력이지만 **5주차 머리 회전 범위**다. 2주차 서브셋에 넣지 않는다.
- 하체(25~32)는 MVP 제외(2.2절).

신뢰도를 동반한 출력 형태(6.1절 준수): `{"p": [X, Y, Z], "c": 0.0~1.0}`.

## 7. 신뢰도 필드 `c`

**`visibility` 를 신뢰도 `c` 로 사용한다. `presence` 는 사용하지 않는다.**

선정 이유: 7.4절 손실 처리의 실제 관심사는 "그 관절이 프레임 안에서 가려지지 않고 보이는가"이며 이는 `visibility` 의 정의다. `presence` 는 랜드마크 존재 여부에 가까워 가림 상황에서 높은 값을 유지할 수 있어 임계값 정책과 맞지 않는다.

- 범위 0.0~1.0 (6.2절). 모델이 범위를 벗어난 값을 주면 clamp한다.
- 합성 키 `hipCenter` 의 `c` 는 구성 랜드마크의 **최솟값** `min(c23, c24)`. 평균을 쓰면 한쪽이 완전히 가려져도 중간값이 나와 손실 판정을 피해간다.
- 7.4절 임계값(0.7 / 0.4)은 이 `c` 를 대상으로 한다.

## 8. 불변식 (좌우·축 방향 테스트가 검증할 assertion)

8.1절 2주차 완료 기준 "좌우와 축 방향 테스트 통과"의 판정 대상. QA는 아래 문장을 그대로 pytest로 옮긴다. `N(...)` 은 정규화 출력을 의미한다.

1. **원점 불변식** — 어떤 입력에서든 `leftShoulder.p` 와 `rightShoulder.p` 의 X, Y 중점은 `(0, 0)` 이다 (`abs((lS.X + rS.X)/2) < 1e-6`, Y도 동일).
2. **스케일 불변식** — 어깨 폭은 정확히 1.0이다: `abs(dist2d(leftShoulder, rightShoulder) − 1.0) < 1e-6`. 카메라 거리·해상도를 바꾼 두 입력에서 동일하게 성립한다.
3. **좌우 부호 불변식** — 피험자 본인의 오른쪽은 +X다: `rightShoulder.X > 0 > leftShoulder.X`. (미러링 없는 원본 프레임에서 `x_12 < x_11` 이므로 3.2 수식이 이 부호를 만든다.)
4. **상하 부호 불변식** — 사용자가 오른손을 어깨보다 위로 들면 `rightWrist.Y > 0` 이고 `rightWrist.Y > rightShoulder.Y` 다. 반대로 팔을 내리면 `rightWrist.Y < rightShoulder.Y` 다.
5. **좌우 팔 비혼동 불변식** — 사용자가 오른손만 옆으로 뻗으면 `rightWrist.X > rightShoulder.X` 이고 `abs(rightWrist.X) > abs(leftWrist.X)` 다. 즉 뻗은 팔이 반대쪽 키에 나타나지 않는다.
6. **X 미러 불변식 (랜드마크 배열 수준)** — 랜드마크 배열의 `x` 값만 `x → (1 − x)` 로 치환하고 **인덱스 라벨은 그대로 두고**(`y`, `z`, `c` 도 그대로) 정규화하면, 모든 키의 X는 부호가 정확히 반전되고 Y와 Z는 불변이다:
   ```
   M = mirror_x(landmarks)            # x_i := 1 − x_i, 라벨 불변
   N(M)[k].X == −N(landmarks)[k].X    # 모든 키 k, 허용오차 1e-6
   N(M)[k].Y ==  N(landmarks)[k].Y
   N(M)[k].Z ==  N(landmarks)[k].Z
   ```
   **이미지 프레임을 `cv2.flip` 해서 검출기를 다시 태우는 방식으로 이 테스트를 작성하지 말 것.** 실제 검출기는 뒤집힌 영상에서 해부학적 왼쪽을 다시 idx 11로 재배정하므로 기대값이 결정적이지 않다. 이 불변식은 **정규화 함수의 X 부호 처리**를 검증하는 것이며, 고정 랜드마크 픽스처에 대해서만 정의된다. (참고: 원점이 어깨 중심이므로 상수항이 상쇄되어 이 등식이 정확히 성립한다.)
7. **Z 부호 불변식** — 카메라에 더 가까운 지점의 Z가 더 크다. MediaPipe z가 더 음수(카메라에 가까움)인 랜드마크의 프로토콜 Z가 더 크다.
8. **Degenerate 불변식** — `w < 0.02` 인 입력에 대해 정규화는 예외를 던지지 않고 실패(`None`)를 반환하며 `normalize_fail` 카운터가 1 증가한다. `inf`/`nan` 이 출력에 나타나지 않는다.

1~6은 필수 통과. 7은 부호만 검증(크기 무관). 8은 예외 안전성 검증.

## 9. 후속 주차 자리표시자

- ~~UDP 패킷 봉투 및 JSON 스키마 정본~~ — **v1.0 §10~§15에서 확정 완료**
- 뼈 회전 매핑 표(7.3절 UpperArm/LowerArm/Spine/Head 입력 벡터 → 적용 방식)
  - **팔(UpperArm/LowerArm) — `protocol/retargeting.md` r1.0에서 확정 완료 (4주차).**
  - Spine/Chest, Head — **5주차에 확정 예정** (Head는 귀·눈·코 랜드마크가 필요해 `body` 8키 확장이 선행되며, 이는 §11.2 3번에 따라 `version` 증가 대상이다)
  - 5.4절 원칙("관절 위치를 뼈 위치에 직접 대입하지 않고 부모→자식 관절 벡터로 회전 계산")은 이미 확정 사항이며 이 문서의 좌표계를 전제로 한다
  - **리타게팅 규칙 개정은 이 문서의 `version`을 증가시키지 않는다** — 수신측 적용 정책이며 와이어에 실리는 바이트가 바뀌지 않기 때문이다(`retargeting.md` §0)
- 캘리브레이션 절차와 기준 자세 오프셋(7.1절) — **6주차에 확정 예정**
- 스무딩·손실 처리 파라미터(7.2/7.4절) — **6주차**. 프로토콜은 `c` 값만 전달하고 임계값 적용은 수신측 소관
- 손·얼굴 선택 필드(6.2절) — MVP 범위 외. 추가 시 `body`와 형제인 **신규 최상위 객체**로 넣으며, 기존 상체 수신기가 무시하면 되므로 `version` 증가 대상이 **아니다**(§11.2)

---

# UDP 패킷 명세 (3주차 확정)

## 10. 전송 계층

### 10.1 기본값

| 항목 | 값 | 근거 |
|---|---|---|
| 프로토콜 | UDP (단방향, 송신기→수신기) | 5.2/5.3절. 손실보다 최신성이 중요 |
| 주소 | `127.0.0.1` | 1.4절 "초기에는 동일 PC의 로컬 통신". 루프백이므로 NIC MTU·외부 노출 없음 |
| 포트 | **9720** | 아래 §10.2 |
| 인코딩 | **UTF-8**, BOM 없음 | 6.1절 JSON. 실제 페이로드는 전부 ASCII 부분집합이므로 UTF-8/ASCII 바이트열이 동일하다 |
| 프레이밍 | **1 프레임 = 1 데이터그램** | 길이 접두사·청킹 없음. UDP가 이미 메시지 경계를 보존한다 |
| 송신 주기 | 정규화 성공 프레임마다 1회 (30fps 목표 → 약 33.3ms) | 2.3절. 별도 페이싱·재전송 없음 |
| 핸드셰이크 | **없음** | 수신기는 연결 상태를 갖지 않는다. 송신기는 수신기 부재와 무관하게 송신한다(루프백 UDP는 수신 소켓이 없으면 ICMP port-unreachable을 유발할 수 있으나 송신측은 이를 무시한다) |

**수신 소켓 필수 설정:** `SO_RCVBUF ≥ 1 MiB`, 논블로킹 또는 전용 스레드. 기본 수신 버퍼(OS별 64~256KiB)는 481바이트 패킷 기준 수백 프레임을 담으므로 30fps에서 충분하지만, Unity 메인 스레드가 한 프레임 길게 멈추는 동안(에디터 컴파일 등) 버퍼가 차면 **OS가 가장 오래된 것이 아니라 새로 도착한 패킷을 버린다** — 즉 최신 프레임이 사라진다. 버퍼를 키우고 수신을 메인 스레드에서 분리하는 것이 §12 폐기 정책의 전제다(10장 "메인 스레드 부하").

### 10.2 포트 9720 선정 근거

- IANA 등록 서비스가 아니다 (`/etc/services`에 `9720/udp` 항목 없음 — 실측 확인). 인접 9700·9747·9750은 등록되어 있어 회피했다.
- **ephemeral(동적 할당) 범위 밖이다.** macOS는 49152–65535(`sysctl net.inet.ip.portrange.hifirst` 실측), Linux는 32768–60999를 임시 포트로 쓴다. 고정 수신 포트를 이 범위에 두면 다른 프로세스가 먼저 같은 포트를 임시 할당해 바인드가 산발적으로 실패한다 — 재현이 어려운 부류의 장애다. 9720은 두 범위 모두보다 낮다.
  - (이 때문에 39539·47801 같은 후보를 탈락시켰다. 둘 다 미등록이지만 Linux/macOS ephemeral 범위와 겹친다.)
- 1024 이상이므로 관리자 권한이 필요 없다.
- 설정 가능해야 한다(FR 10 "포트 설정 저장"). 9720은 **기본값**이며 하드코딩 상수가 아니다.

## 11. JSON 스키마 정본

### 11.1 최상위 필드

모든 필드는 **필수**다. 선택 필드는 없다. 필드 순서는 의미를 갖지 않으나, 송신기는 아래 순서로 직렬화한다(로그 diff 가독성 목적).

| 필드 | JSON 타입 | 범위 / 형식 | 필수 | 의미 |
|---|---|---|---|---|
| `version` | 정수 | 현재 `1`. 1 이상 | 필수 | 스키마 버전 (§11.2) |
| `sessionId` | 정수 | `1` ~ `4294967295` (uint32, **0 금지**) | 필수 | 송신 프로세스 1회 실행의 식별자 (§11.3) |
| `sequence` | 정수 | `0` ~ `2147483647` (int32 양수 범위) | 필수 | 세션 내 프레임 순번 (§11.4) |
| `capturedAtMs` | 정수 | Unix epoch 밀리초. 13자리 (현재 시점) | 필수 | 프레임 캡처 시각 (§11.5) |
| `body` | 객체 | 정확히 8키 (§11.6) | 필수 | 정규화 관절 좌표 |

**추가 필드 금지.** 송신기는 위 5개 외의 최상위 키를 내보내지 않는다. 수신기는 모르는 최상위 키를 **무시한다**(폐기하지 않는다) — 이것이 6.2절 "선택 필드는 별도 객체로 추가해 기존 상체 수신기와 호환" 규칙이 성립하는 근거다.

**타입 엄격성:** `version`/`sessionId`/`sequence`/`capturedAtMs`는 JSON 정수 리터럴이어야 한다. 소수점·지수 표기(`1.0`, `1e3`)·문자열(`"1"`)은 규격 위반이며 수신기는 파싱 실패로 처리한다(§12).

### 11.2 `version` 규칙

- **현재 값: `1`.** 송신기는 항상 리터럴 `1`을 쓴다.
- **증가 조건(6.2절 "호환되지 않는 필드 변경 시 증가"):** 아래 중 하나에 해당하면 `version`을 1 증가시킨다.
  1. 기존 필드의 삭제·이름 변경·타입 변경
  2. 기존 필드의 **의미** 변경 (예: 좌표계 축 방향·단위·원점 변경, `c`의 정의 변경, `sequence` 폭 변경)
  3. `body` 8키의 추가·삭제·이름 변경
  4. 새 **필수** 최상위 필드 추가
- **증가하지 않는 변경:** 새 **선택** 최상위 객체 추가(손·얼굴 등 6.2절), 값의 정밀도 향상(§11.7 소수 자리수는 상한이 아니라 고정값이므로 변경 시 2번에 해당 — 증가 대상), 송신 주기 변경, 포트 기본값 변경.
- **수신측이 모르는 `version`을 받았을 때:**

| 수신 `version` | 처리 |
|---|---|
| `== 1` (아는 값) | 정상 처리 |
| `!= 1` (모르는 값, 크든 작든) | **해당 패킷을 폐기**하고 `versionMismatch` 카운터 증가. 최신 프레임 버퍼를 갱신하지 않는다 |

전방 호환 추측(예: "2는 1의 상위집합일 것")을 **하지 않는다.** `version` 증가의 정의가 "호환되지 않는 변경"이므로, 모르는 버전을 부분 해석하면 정의상 잘못된 좌표를 캐릭터에 적용한다 — 조용한 좌표계 불일치(10장)보다 명시적 폐기가 낫다. 수신기는 이 상태를 **1초 이상 지속 시 UI에 경고로 표시한다**(FR 09 연결 상태). 전 패킷이 폐기되면 캐릭터가 멈추는데, 원인 표시가 없으면 "네트워크 문제"로 오진된다.

### 11.3 `sessionId` 규칙 — 송신기 재시작 구분

**문제:** 송신 프로세스를 재시작하면 `sequence`가 0으로 돌아간다. 수신기가 낡은 `lastSequence`(예: 5000)를 들고 있으면 재시작 후 패킷이 전부 "오래됨"으로 폐기되어 **수신기가 영구 정지**한다.

**결정: `sessionId`를 v1.0 스키마에 포함한다.** 3주차에 넣지 않으면 나중 추가가 `version` 증가 대상(§11.2 4번)이 되므로 지금 확정한다.

| 항목 | 규칙 |
|---|---|
| 생성 시점 | 송신 프로세스 **시작 시 1회**. 프로세스 수명 동안 불변 |
| 값 | `1` ~ `4294967295` 범위의 난수 (`random.SystemRandom().randrange(1, 2**32)`) |
| 0 금지 이유 | 수신기가 "아직 세션 없음"을 `0`으로 표현할 수 있게 예약한다 |
| 난수를 쓰는 이유 | PID는 재사용된다(재시작 시 같은 PID를 받을 수 있고, 그러면 재시작을 구분 못 한다). 타임스탬프 초는 1초 내 재시작에서 충돌한다. uint32 난수는 연속 재시작 충돌 확률이 2⁻³²다 |

**왜 이 방식이 "정상 패킷 순서 역전"과 구별 가능한가 (논증):**

순서 역전·중복은 **같은 세션 내**에서만 발생한다 — 하나의 송신 프로세스가 보낸 패킷들이 경로에서 재배열되는 현상이다. `sessionId`는 프로세스 수명 동안 상수이므로, 역전된 패킷도 `sessionId`가 현재 세션과 **같다**. 반대로 재시작 패킷은 `sessionId`가 **다르다**. 두 사건이 서로소인 조건으로 분리되므로 판정에 모호성이 없다.

"큰 역행 폭을 리셋 신호로 해석"하는 대안은 채택하지 않았다: 임계값(예: 1000 역행)이 필요하고, 그 임계값은 "긴 정지 후 재개"와 "재시작"을 구별하지 못하며, 임계값 미만 역행으로 재시작하면(재시작 직후 seq 0~999) 여전히 정지한다. 세션 식별은 임계값이 없다.

**역방향 함정 — 오래된 세션의 낙오 패킷:** 재시작 직후, 이전 세션이 보낸 패킷이 커널 버퍼에 남아 새 세션 패킷보다 늦게 읽힐 수 있다. `sessionId`가 다르다는 것만으로 세션을 교체하면 수신기가 **낡은 세션으로 되돌아가고** `lastSequence`가 역행한다(그 뒤 새 세션 패킷들이 "세션 교체"로 다시 받아들여져 두 세션이 번갈아 적용된다). 따라서 세션 교체에는 조건을 하나 더 둔다: **새 `sessionId`의 `capturedAtMs`가 지금까지 본 최대 `capturedAtMs`보다 작으면 그 패킷을 폐기한다**(`staleSession` 카운터). 같은 PC의 공유 wall clock이므로(§11.5) 이 비교가 유효하다. §12 의사코드에 반영되어 있다.

### 11.4 `sequence` 규칙

| 항목 | 값 |
|---|---|
| 시작값 | **0** (세션의 첫 송신 패킷) |
| 증가 단위 | **+1**, 송신하는 패킷마다. 정규화 실패로 송신하지 않은 프레임은 번호를 **소비하지 않는다**(§13) |
| 범위 / 비트 폭 | `0` ~ `2147483647` (**부호 있는 32비트 양수 범위, 2³¹−1**) |
| 랩어라운드 | **하지 않는다.** 최대값 도달 시 §11.4.2 참조 |

#### 11.4.1 폭 선정 근거 (수치)

30fps 연속 송신 기준 소진 시간:

| 폭 | 최대값 | 30fps 소진 시간 |
|---|---|---|
| uint16 | 65,535 | **36분 24초** — 8.1절 8주차 "30분 연속 실행"에 걸린다. 탈락 |
| int32 (채택) | 2,147,483,647 | 71,582,788초 = **828.5일 ≈ 2.27년** |
| uint32 | 4,294,967,295 | 143,165,576초 = **1,657일 ≈ 4.54년** |
| 2⁵³ | 9,007,199,254,740,991 | 약 **951만 년** |
| int64 | 9,223,372,036,854,775,807 | 약 **97.4억 년** |

**int32 양수 범위를 택한 이유.** 두 가지를 동시에 만족하는 유일한 구간이다: (a) 도달이 현실적으로 무의미할 만큼 크다, (b) 모든 JSON 파서에서 정수로 정확히 보존된다.

- **"발생 불가"라고 쓰지 않는다.** 2.27년은 무한이 아니다. 이론상 도달 가능하며, 그래서 §11.4.2가 도달 시 동작을 **명시적으로 정의**한다. 근거는 "도달할 수 없다"가 아니라 "도달해도 정의된 동작이 있다"다.
  - 규모 감각: 세션은 프로세스 1회 실행이다(§11.3). MVP 최장 요구는 30분 연속(2.3절)이고 30분은 54,000번을 쓴다 — int32 범위의 **0.0025%**. 30fps에서 int32를 소진하려면 **828.5일(2.27년) 무중단 실행**이 필요하다.
  - (uint32도 마찬가지로 4.54년이며 이 역시 "불가능"이 아니다. 더 넓다는 것이 장점이 되지 못하는 이유는 아래 double 제약과 C# 타입 단순성이다.)
- **랩어라운드를 하지 않기로 정했으므로** 순환 비교(RFC 1982 류 부호 있는 순환 산술)가 필요 없다. 수신 판정이 `seq > lastSeq` 단순 비교로 끝나고, §12 의사코드가 QA가 그대로 옮길 수 있을 만큼 짧아진다. 이것이 이 선택의 실익이다.
  - 참고로 단순 비교를 **랩어라운드하는 폭과 함께** 쓰면 치명적이다: 최대값에서 0으로 돌아간 순간 이후 모든 패킷이 `seq < lastSeq`로 영구 폐기되어 수신기가 정지한다. 검증: `seq=0, lastSeq=2³²−1`에서 단순 비교는 거부, 순환 비교는 수용. 본 스펙은 랩어라운드를 제거해 이 분기 자체를 없앴다.

**더 넓은 폭(2⁵³·int64)을 택하지 않은 이유 — JSON 수 표현 한계 (C# 실측):**

- JSON 명세는 수의 정밀도를 규정하지 않는다. 다수 구현이 모든 수를 IEEE 754 double로 파싱하며, 이 경우 **2⁵³을 초과하는 정수는 손실된다.**
- **실측 (Unity 6 번들 Mono, `mcs`/`mono`로 실행):**

  | 입력 문자열 | `long.Parse` | double 경유 `(long)double.Parse` | 일치 |
  |---|---|---|---|
  | `9007199254740991` (2⁵³−1) | 9007199254740991 | 9007199254740991 | 일치 |
  | `9007199254740992` (2⁵³) | 9007199254740992 | 9007199254740992 | 일치 |
  | `9007199254740993` (2⁵³+1) | 9007199254740993 | **9007199254740992** | **불일치** |
  | `2147483647` (int32 max) | 2147483647 | 2147483647 | 일치 |

  또한 C#에서 `(double)9007199254740993L == (double)9007199254740992L` 이 **`true`** 다.
- **이 손상이 왜 치명적인가:** 서로 다른 두 시퀀스가 같은 double 값으로 **붕괴**한다. 그러면 연속한 두 프레임이 `seq == lastSeq`로 보여 정상 패킷이 `discardedDuplicate`로 폐기된다 — 조용히, 그리고 카운터는 "중복"이라고 잘못 보고한다. 순서 판정 전체가 무의미해진다.
- Python `json`은 임의 정밀도 `int`를 그대로 직렬화하므로, Python이 2⁵³ 초과 값을 보내면 이 손상은 **수신측에서** 발생한다. 송신측 로그만으로는 보이지 않는다.
- **채택한 int32 범위는 double이 정확히 표현하는 정수 구간(|n| ≤ 2⁵³) 안에 완전히 포함된다.** 2³¹−1 ≈ 2.1×10⁹ ≪ 9.0×10¹⁵ (약 400만 배 여유). 따라서 파서가 double을 쓰든 int64를 쓰든 값이 일치하며, **파싱 경로를 강제하는 문장이 스펙에 필요 없다.** int64를 골랐다면 "수신측은 반드시 정수 파싱 경로(`long.Parse`)를 쓸 것, double 경유 파서 금지"를 규범으로 넣고 QA가 그것까지 검증해야 했다 — 검증 부담을 폭 선택으로 제거한 것이다.
- C# `int`에 그대로 담기므로 역직렬화 타입 선택의 모호성도 없다(§14 대조 표).
- **`capturedAtMs`는 예외다:** 13자리(약 1.79×10¹²)로 **int32를 초과한다**(실측 확인: `1790000000123 > int.MaxValue` → `true`). 이 필드는 C#에서 반드시 `long`이어야 한다(§14.2). 단 2⁵³보다 여전히 훨씬 작으므로(약 5,000배 여유) double 경유로도 값이 보존된다 — 실행 시험 UDP 17에서 `1790000000123` 왕복 보존을 확인했다.

#### 11.4.2 최대값 도달 시

`sequence`가 `2147483647`에 도달하면 송신기는 **랩어라운드하지 않고 새 세션을 시작한다**: 새 `sessionId`를 생성하고 `sequence`를 0으로 리셋한다. 수신기 입장에서는 §11.3의 재시작과 동일한 사건이므로 **추가 처리 규칙이 필요 없다** — 이미 검증된 경로를 재사용한다. (2.27년 후의 일이라 실행되지 않을 코드지만, 정의를 비워 두면 오버플로가 미정의 동작이 된다. 한 줄로 정의된다.)

### 11.5 `capturedAtMs` 규칙

| 항목 | 결정 |
|---|---|
| 시계 | **wall clock** (`time.time()` 계열). Unix epoch 기준 UTC |
| 단위 | **밀리초 정수** (`int(time.time() * 1000)`). 소수점 없음 |
| 시점 | **프레임 캡처 시각** — 카메라에서 프레임을 획득한 직후, MediaPipe 추론 **이전**에 채취한다. 추론 완료 시각이 아니다 |
| monotonic을 쓰지 않는 이유 | 아래 |

**시점을 캡처 시각으로 정하는 근거:** 9.2절 "종단 지연 = Unity 적용 시각 − 카메라 캡처 시각"이 캡처 시각을 명시한다. 추론 완료 시각을 넣으면 추론 시간(단일 프레임에서 가장 큰 지연 성분)이 측정에서 빠져 지연이 실제보다 작게 보고된다.

구현 요구: `camera.py`가 프레임을 읽은 직후 타임스탬프를 채취해 파이프라인을 따라 **함께 전달**한다. 송신 직전에 `time.time()`을 호출하면 추론 시간이 누락되므로 금지한다.

**시계 기준 일치 여부 (허점 검토):**

- 전제는 동일 PC 로컬 통신(1.4절)이다. 같은 PC의 두 프로세스는 **같은 OS 시스템 시계를 공유**한다. Python `time.time()`과 .NET `DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()`는 둘 다 이 시계를 Unix epoch 기준으로 읽는다 — **동일 기준이므로 차이가 지연으로서 의미를 갖는다.**
- 반면 monotonic 시계(`time.perf_counter()`, Unity `Time.realtimeSinceStartup`)는 **기점이 프로세스/시스템 시작 시각으로 서로 다르다.** 두 프로세스의 monotonic 값을 빼면 임의의 상수 오프셋이 섞여 절대 지연이 나오지 않는다. 그래서 wall clock을 택했다.
- wall clock의 알려진 약점: NTP 보정·수동 시각 변경으로 **뒤로 점프**할 수 있다. 이 경우 `capturedAtMs`가 감소하고, 지연이 음수로 나오거나 §11.3의 세션 교체 조건이 오작동할 수 있다. 3주차 판정: **감수한다.** 30분 세션 중 NTP 조정은 보통 수 ms~수십 ms이고, 이를 방어하려면 두 프로세스 간 시계 동기 절차가 필요해 3주차 범위를 넘는다. 수신기는 지연 계산 결과가 음수이면 `0`으로 clamp하고 그 횟수를 `negativeLatency` 카운터에 남긴다(측정값을 조용히 왜곡하지 않기 위함).
- **교차 PC는 미지원.** 서로 다른 PC는 시계가 동기화되어 있지 않으므로 이 필드로 계산한 지연이 무의미하다. 1.4절 전제를 벗어나는 배치는 v1.0 범위 밖이다.

**3주차에 측정 가능/불가능 선언 (8.1절 3주차는 실측을 요구하지 않지만 의미를 확정한다):**

| 항목 | 3주차 상태 |
|---|---|
| 캡처→수신 구간 지연 | **측정 가능.** 수신기가 `DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() - capturedAtMs`로 계산. 동일 PC 공유 시계이므로 유효 |
| 종단 지연(9.2절 "Unity **적용** 시각") | **3주차에는 측정 불가.** 적용(리타게팅)이 4주차에 생긴다. 3주차는 수신 시각까지만 측정하며, 이를 종단 지연으로 보고하지 않는다 |
| 절대 정확도 | OS 타이머 해상도(약 1~16ms)와 NTP 드리프트가 하한이다. ms 단위 이하의 차이를 유의미하게 주장하지 않는다 |

### 11.6 `body` 객체

**§6에서 확정한 8키를 그대로 사용한다.** 키 이름·대소문자·개수 모두 변경 없다.

`head`, `leftShoulder`, `rightShoulder`, `leftElbow`, `rightElbow`, `leftWrist`, `rightWrist`, `hipCenter`

| 항목 | 규칙 |
|---|---|
| 키 개수 | **정확히 8개.** 8키 중 하나라도 없으면 패킷은 규격 위반이며 수신기는 파싱 실패로 처리한다(§12) |
| 값 형태 | `{"p": [X, Y, Z], "c": c}` — §6 마지막 줄과 동일 |
| `p` | 길이 **정확히 3**인 수 배열. 순서는 X, Y, Z (§2 축) |
| `p` 요소 타입 | JSON 수. 정수 리터럴 허용(`0`은 `0.0`과 동일한 값) |
| `p` 값 범위 | **shoulder-width unit** (§4). 유효 범위는 `-10.0 ~ 10.0`. 어깨 폭 1.0 기준으로 상체 관절이 10배 어깨 폭 밖에 나오는 것은 물리적으로 불가능하며 정규화 이상의 신호다. 범위를 벗어난 값이 하나라도 있으면 수신기는 **패킷을 폐기**하고 `outOfRange` 카운터 증가 |
| `p` 비유한값 | `NaN`/`Infinity`는 **JSON 규격상 존재할 수 없다**(리터럴 아님). 송신기가 이를 내보내면 파싱 실패가 되며, 애초에 §3.3/§8 INV 8이 비유한값을 차단한다. 송신기는 직렬화 전 유한성을 재확인한다 |
| `c` | JSON 수, **`0.0` ~ `1.0`**. §7 정의(`visibility`, clamp됨). 범위 밖이면 `outOfRange` 처리 |
| 부분 누락 | **허용하지 않는다.** 신뢰도가 낮은 관절도 키를 생략하지 않고 낮은 `c`와 함께 보낸다. 관절별 임계값 적용은 수신측 정책(7.4절, 6주차)이며 프로토콜은 값을 전달만 한다 |

`shoulderCenter`는 여전히 내보내지 않는다(§6 — 정의상 항상 원점).

### 11.7 수치 직렬화 — 소수 자리수 고정

**`p`의 세 성분과 `c`는 소수점 이하 3자리로 반올림해 직렬화한다** (`round(v, 3)`).

**근거 (수치):**

- §4의 대략적 감각에서 어깨 폭 1.0 ≈ 성인 약 40cm = 400mm.
- 3자리 → 양자화 간격 `0.001 unit = 0.400 mm`. 요구 분해능 1mm보다 세밀하다.
- 2자리 → `0.01 unit = 4.0 mm`. 1mm 요구에 미달. 탈락.
- 4자리 → `0.04 mm`. MediaPipe 단안 추정의 프레임간 지터(수 mm~수 cm 수준)보다 2~3 자릿수 작아 무의미한 정밀도다.
- 각도 영향: 위팔 길이 0.8 unit = 320mm에서 0.4mm 양자화의 최악 각도 오차는 `atan(0.4/320)` = **0.072°**. 4주차 뼈 회전에서 무시 가능하다(9.2절 각도 흔들림 관심 범위는 도 단위).

**전체 정밀도(`repr`)를 쓰지 않는 이유 — 실측 바이트 수:**

| 직렬화 | 1패킷 바이트 (compact, 구분자 공백 없음) |
|---|---|
| 전체 정밀도(`repr`, 최대 17자리) | **846~923 바이트** |
| 6자리 반올림 | 571 바이트 |
| 4자리 반올림 | 515~520 바이트 |
| **3자리 반올림 (채택)** | **447~488 바이트** (§14.1 송신기 실측 447) |
| 2자리 반올림 | 451 바이트 — 분해능 4mm로 탈락 |

3자리 고정으로 패킷이 전체 정밀도의 약 **절반**이 된다. 크기 자체는 어느 자리수든 단일 데이터그램에 들어가므로(§11.8) **크기가 3자리를 고른 이유는 아니다** — 자리수 결정의 근거는 위의 분해능 계산이고, 크기 감소는 부수 효과다. 이 절의 존재 이유는 **구현마다 자리수가 달라지는 것을 막는 것**이다: 자리수가 고정되지 않으면 QA가 패킷 크기와 값의 자리수를 테스트로 고정할 수 없고, 두 구현의 바이트열이 재현되지 않는다.

추가 요구: `json.dumps(..., separators=(',', ':'))`로 **불필요한 공백을 넣지 않는다.** 들여쓰기(`indent`)를 넣으면 안 된다.

### 11.8 패킷 크기

| 항목 | 값 | 근거 |
|---|---|---|
| 실측 전형값 | **447 바이트** | §14.1 송신기를 `normalize_pose` 실제 출력으로 실행해 루프백 송신·C# 수신까지 확인한 실측값(10패킷 전부 447) |
| 실측 범위 | **447~488 바이트** | 좌표 부호·자리수 조합에 따른 변동 폭 |
| 증명된 상한 | **549 바이트** | 모든 수치 필드를 최대 폭으로 채운 최악값(`version`·`sequence`=2147483647, `sessionId`=4294967295, `capturedAtMs` 13자리, 모든 `p`=`-99.999`, `c`=`-0.999`) 계산값. §11.6 범위 제한(`\|p\|≤10`) 하에서는 508 바이트 |
| **스펙 상한** | **1200 바이트** | 아래 |
| 수신 버퍼 크기 | **2048 바이트** | 상한의 여유 약 1.7배 — 잘림 없이 한 번에 읽는다 |

**단편화는 현재 구성에서 발생하지 않는다.** 실측 447바이트는 이더넷 MTU 1500은 물론 루프백 MTU(통상 16384)보다 훨씬 작고, 전체 정밀도로 보내도 846~923바이트로 여전히 1500 이하다. 즉 **자리수 선택이 단편화를 좌우하지는 않는다** — 이 점을 분명히 해 둔다(§11.7).

**그럼에도 1200 바이트를 상한으로 명시하는 이유:** 상한이 없으면 `body` 확장 시 어디서 멈춰야 하는지 판정 기준이 없고, 수신 버퍼 크기·`oversize` 폐기 규칙(§12)도 정의할 수 없다. 1200바이트는 이더넷 1500 MTU에서 IP/UDP 헤더와 터널링 오버헤드를 뺀 뒤에도 안전한, 널리 쓰이는 보수적 값이다. 1.4절이 "**초기에는** 동일 PC"라고 적어 실제 네트워크 확장을 암시하므로, 루프백 MTU가 아닌 이더넷 기준으로 상한을 잡는다.

실측 447바이트는 상한의 37%다. 8키가 24키(전신 확장)로 늘면 약 1.3KB로 상한을 넘으므로, **전신 확장 시 이 절을 재검토해야 한다**(12장 확장 A 선행 조건). 상한 초과 시 선택지는 데이터그램 분할이 아니라 자리수 축소 또는 키 분리 전송이다 — 분할은 UDP에서 프레임 원자성을 깨뜨린다(한 조각만 도착한 프레임은 적용할 수 없다).

수신기는 **1200바이트를 초과하는 데이터그램을 폐기**하고 `oversize` 카운터를 증가시킨다. 잘린 JSON을 파싱하려 시도하지 않는다.

## 12. 수신측 검증·폐기 정책 (5.3절)

5.3절 요구: "수신기는 오래된 시퀀스 패킷을 폐기하고 마지막 정상 프레임만 메인 스레드에 전달."

### 12.1 카운터

폐기 사유를 **구분해 기록한다.** 단일 `dropped` 카운터로 합치지 않는다 — 8.1절 3주차 완료 기준이 "패킷 유실·순서 확인"이고, 원인이 구분되지 않으면 순서 문제인지 파싱 문제인지 버전 문제인지 판정할 수 없다(QA가 테스트로 옮길 대상이기도 하다).

| 카운터 | 증가 조건 |
|---|---|
| `accepted` | 최신 프레임 버퍼를 갱신함 |
| `discardedDuplicate` | `sequence == lastSequence` (같은 세션) |
| `discardedOutOfOrder` | `sequence < lastSequence` (같은 세션) |
| `discardedStaleSession` | 다른 `sessionId`인데 `capturedAtMs < maxCapturedAtMs` (§11.3 낙오 패킷) |
| `discardedVersion` | `version != 1` |
| `discardedParse` | UTF-8 디코드 실패, JSON 문법 오류, 필수 필드 누락, 타입 불일치, `body` 키 개수 ≠ 8, `p` 길이 ≠ 3 |
| `discardedRange` | `p` 성분이 `[-10, 10]` 밖 또는 `c`가 `[0, 1]` 밖 |
| `discardedOversize` | 데이터그램 길이 > 1200 |
| `sessionResets` | `sessionId`를 새로 채택함 (첫 패킷 포함) |
| `sequenceGaps` | 채택 시 `sequence - lastSequence - 1`의 누적 합 (= 유실 추정 프레임 수) |

**중복 vs 역전은 카운터를 분리한다.** 폐기 동작은 동일하지만 원인이 다르다 — 중복은 송신기가 같은 번호를 두 번 보냈거나 경로 복제, 역전은 재배열이다. 루프백 UDP에서 둘 다 정상적으로는 0이어야 하므로, 어느 쪽이 0이 아닌지가 곧 진단 정보다.

`sequenceGaps`는 폐기가 아니라 **유실 관측**이다. 갭이 있어도 패킷은 채택한다(최신성이 우선, 5.3절).

### 12.2 판정 의사코드 (정본)

수신 스레드에서 실행한다. QA는 이 절차를 그대로 테스트로 옮긴다.

```
# 수신기 상태 (수신 스레드 소유)
currentSessionId = 0        # 0 = 아직 세션 없음 (§11.3에서 0을 예약한 이유)
lastSequence     = -1
maxCapturedAtMs  = -1
latestFrame      = null     # 메인 스레드가 읽는 단일 슬롯

on_datagram(bytes, length):

    # 1) 크기
    if length > 1200:
        discardedOversize += 1; return

    # 2) 파싱 + 구조 검증 (하나라도 실패하면 discardedParse)
    try:
        pkt = parse_json(utf8_decode(bytes[0:length]))
        require pkt.version      is integer
        require pkt.sessionId    is integer and 1 <= pkt.sessionId <= 4294967295
        require pkt.sequence     is integer and 0 <= pkt.sequence <= 2147483647
        require pkt.capturedAtMs is integer
        require pkt.body         is object and key_count(pkt.body) == 8
        for name in THE_EIGHT_KEYS:                 # 이름까지 정확히 일치
            j = pkt.body[name]; require j exists
            require j.p is array and length(j.p) == 3
            require j.c is number
    except:
        discardedParse += 1; return

    # 3) 버전 (구조가 유효해도 의미를 모르면 폐기)
    if pkt.version != 1:
        discardedVersion += 1; return

    # 4) 값 범위
    for name in THE_EIGHT_KEYS:
        j = pkt.body[name]
        for v in j.p:
            if not (-10.0 <= v <= 10.0): discardedRange += 1; return
        if not (0.0 <= j.c <= 1.0):      discardedRange += 1; return

    # 5) 세션 판정
    if pkt.sessionId != currentSessionId:
        # 새 세션 후보. 단, 이전 세션의 낙오 패킷이면 거부한다 (§11.3)
        if currentSessionId != 0 and pkt.capturedAtMs < maxCapturedAtMs:
            discardedStaleSession += 1; return
        currentSessionId = pkt.sessionId
        lastSequence     = pkt.sequence
        maxCapturedAtMs  = pkt.capturedAtMs
        sessionResets   += 1
        accepted        += 1
        latestFrame      = pkt          # 원자적 교체
        return

    # 6) 같은 세션 내 순서 판정 (랩어라운드 없음 → 단순 비교로 충분, §11.4.1)
    if pkt.sequence == lastSequence:
        discardedDuplicate  += 1; return
    if pkt.sequence <  lastSequence:
        discardedOutOfOrder += 1; return

    # 7) 채택
    sequenceGaps   += pkt.sequence - lastSequence - 1
    lastSequence    = pkt.sequence
    maxCapturedAtMs = max(maxCapturedAtMs, pkt.capturedAtMs)
    accepted       += 1
    latestFrame     = pkt               # 원자적 교체
```

**검사 순서가 규범이다.** 크기 → 구조 → 버전 → 범위 → 세션 → 순서. 순서를 바꾸면 카운터 귀속이 달라져 QA 기대값이 어긋난다. 특히 버전 검사는 구조 검사 **뒤**다(`version` 필드를 읽으려면 먼저 파싱되어야 한다), 그리고 세션·순서 검사 **앞**이다(모르는 버전의 `sequence`로 상태를 갱신하면 안 된다).

### 12.3 메인 스레드 전달

- `latestFrame`은 **크기 1의 슬롯**이다. 큐가 아니다. 새 패킷이 채택되면 아직 읽히지 않은 값을 **덮어쓴다** — 이것이 5.3절 "마지막 정상 프레임만 전달"이다.
- 메인 스레드는 Unity 생명주기 콜백에서 슬롯을 읽는다(**리타게터는 `OnAnimatorIK`** — `retargeting.md` §6.4가 정본. 수신·카운터 표시만 하는 소비자는 `Update`로 충분하다). 한 프레임에 여러 패킷이 도착했으면 **가장 최근 것만 적용**되고 나머지는 적용되지 않는다. 이는 유실이 아니라 의도된 동작이며 `accepted`에는 포함된다.
- 슬롯 교체와 읽기는 상호 배제되어야 한다(`lock` 또는 참조 원자 교체). 부분적으로 갱신된 프레임을 읽으면 관절 일부가 이전 프레임 값이 되어 자세가 찢어진다.
- 메인 스레드가 슬롯을 읽을 때 **직전 읽기와 같은 프레임인지**(새 패킷 없음) 구별할 수 있어야 한다. `sequence`와 `sessionId`를 함께 읽어 비교한다. 새 프레임이 없으면 적용을 건너뛴다(같은 값 재적용은 필터를 왜곡한다 — 6주차 관심사).

> **⚠️ 2026-10-19 미해결 — 6주차 스무딩 설계 전 결론 필요.** 위 "건너뛴다"는 **회전이 유지되는 `transform` 의미론을 전제**한다. 그런데 리타게터가 쓰는 `Animator.SetBoneLocalRotation`은 **매 IK 패스마다 다시 써야** 값이 유지되는 API다. 따라서 30fps 송신 × 60fps 렌더에서는 **약 절반의 프레임에 본 기록이 누락**된다(QA 실측: 6프레임 중 got=3/null=3). 현재 육안으로 보이지 않는 것은 누락이 1프레임이라 묻히기 때문이며, **송신·렌더 레이트 차가 벌어지면 떨림으로 드러난다.** 이는 4주차 후속에서 구현한 랜드마크 스무싱으로 해결되지 않는 **별개의 떨림 원인**이다. 해소 방향은 "마지막 적용 회전을 캐시해 새 프레임이 없어도 재적용"이며, 그 경우 위 괄호("같은 값 재적용은 필터를 왜곡")와 충돌하므로 **필터를 어디에 두느냐와 함께** 결정해야 한다. 상세는 `_workspace/04c_lead_summary.md` §6 N-3.

## 13. 정규화 실패 프레임 처리

`normalize_pose`는 실패 시 `None`을 반환한다(§3.3: 어깨 폭 `w < 0.02`, 어깨 신뢰도 `< 0.5`, 비유한값, 잘못된 프레임 크기).

**결정: 패킷을 아예 보내지 않는다.** `body`를 비우거나 부분 전송하지 않는다.

**근거:**

1. §11.6이 8키를 필수로 못박았다. `body`를 비워 보내면 그 패킷은 자기 스펙 위반이거나, 허용하려면 "8키 필수"를 "0키 또는 8키"로 완화해야 한다 — 그러면 수신기의 모든 소비 지점이 빈 `body` 분기를 갖게 된다.
2. 수신측 "최신 **정상** 프레임"의 정의가 흔들린다(5.3절). 빈 `body` 패킷이 채택되어 `latestFrame`을 덮으면, 유효한 직전 프레임이 좌표 없는 프레임으로 대체된다. 그러면 수신기는 "정상 프레임"을 다시 정의해야 하고, 유지·감쇠 정책(7.4절)이 3주차로 앞당겨 끌려온다 — 6주차 범위다.
3. 송신하지 않으면 수신기는 **패킷 미도착**으로 관측한다. 이는 이미 정의된 상태다(갭 또는 무수신). 새 상태를 만들지 않고 기존 경로를 재사용한다.

**결과적 규칙:**

- 실패 프레임은 `sequence`를 **소비하지 않는다**(§11.4). 따라서 `sequence` 갭은 "네트워크 유실"만을 뜻하고, "추적 실패"는 갭으로 나타나지 않는다. 두 원인이 섞이지 않는 것이 3주차 완료 기준 "패킷 유실 확인"의 전제다.
  - 대가: 추적 실패는 패킷 스트림만으로 관측되지 않는다. 송신측 `normalize_fail` 카운터(§3.3)가 그 정보를 갖는다. 추적 가용률(9.2절)은 **송신측 통계**로 계산하며, 프로토콜 필드로 전달하지 않는다. 수신측에 전달할 필요가 생기면 v2의 선택 객체로 추가한다(§11.2 — 선택 객체 추가는 version 증가 대상이 아니다).
- 장시간 무수신은 수신기가 **연결 상태로 표시**한다(FR 09): 마지막 채택 이후 **500ms**(30fps에서 약 15프레임) 경과 시 "추적 신호 없음"을 표시한다. 캐릭터 자세는 3주차에서 마지막 프레임을 그대로 유지한다(감쇠·중립 복귀는 7.4절, 6주차).

## 14. 참조 구현 예제 (11.2절 "Python과 Unity 예제 일치")

두 예제의 **필드명·대소문자·타입은 문자 단위로 일치한다.** 아래 표가 대조 정본이다.

| JSON 키 | Python 타입 | C# 타입 | 비고 |
|---|---|---|---|
| `version` | `int` | `int` | 리터럴 1 |
| `sessionId` | `int` | `uint` | uint32 전체 범위를 쓰므로 `int`로는 넘칠 수 있다 |
| `sequence` | `int` | `int` | int32 양수 범위 — `int`로 안전(§11.4.1) |
| `capturedAtMs` | `int` | **`long`** | 13자리로 int32 초과 — `int`면 오버플로한다 |
| `body` | `dict[str, dict]` | `Dictionary<string, Joint>` | |
| `body[k]["p"]` | `list[float]` (길이 3) | `float[]` (길이 3) | 순서 X, Y, Z |
| `body[k]["c"]` | `float` | `float` | |

### 14.1 Python 송신기 (정본 예제)

```python
import json, random, socket, time

HOST, PORT = "127.0.0.1", 9720
PROTOCOL_VERSION = 1
MAX_SEQUENCE = 2147483647
KEYS = ("head", "leftShoulder", "rightShoulder", "leftElbow",
        "rightElbow", "leftWrist", "rightWrist", "hipCenter")


class MotionSender:
    def __init__(self, host=HOST, port=PORT):
        self._addr = (host, port)
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._new_session()

    def _new_session(self):
        # uint32, 0 제외. PID는 재사용되므로 쓰지 않는다 (§11.3)
        self._session_id = random.SystemRandom().randrange(1, 2**32)
        self._sequence = 0

    def send(self, pose, captured_at_ms):
        """pose = normalize_pose() 반환값(8키). None이면 호출하지 않는다 (§13)."""
        if self._sequence > MAX_SEQUENCE:       # §11.4.2 — 랩어라운드 대신 새 세션
            self._new_session()

        packet = {
            "version": PROTOCOL_VERSION,
            "sessionId": self._session_id,
            "sequence": self._sequence,
            "capturedAtMs": captured_at_ms,     # 캡처 시각 (§11.5). 여기서 재채취 금지
            "body": {k: {"p": [round(v, 3) for v in pose[k]["p"]],
                         "c": round(pose[k]["c"], 3)} for k in KEYS},
        }
        # separators: 공백 없는 compact 직렬화 (§11.7)
        self._sock.sendto(json.dumps(packet, separators=(",", ":")).encode("utf-8"),
                          self._addr)
        self._sequence += 1
```

호출 측(파이프라인):

```python
captured_at_ms = int(time.time() * 1000)   # 프레임 획득 직후, 추론 전 (§11.5)
frame = camera.read()
pose = normalize_pose(landmarks_of(frame), width, height)
if pose is not None:                       # 실패 프레임은 송신하지 않는다 (§13)
    sender.send(pose, captured_at_ms)
```

### 14.2 Unity C# 수신기 (정본 예제)

**camelCase ↔ PascalCase 문제 — 결정: JSON 키와 C# 필드 이름을 동일하게 camelCase로 맞춘다.** 프로퍼티(PascalCase 관례)를 쓰지 않고 **public 필드에 camelCase 이름**을 붙인다.

근거: 속성 어노테이션(`[JsonProperty]`/`[JsonPropertyName]`)은 외부 패키지(Newtonsoft.Json / System.Text.Json) 의존을 요구한다. 이름을 맞추면 어노테이션도 이름 변환 정책도 필요 없고, 대조 표(§14 상단)와 코드가 문자 단위로 동일해 11.2절 "예제 일치" 검수가 눈으로 가능하다. C# 명명 관례를 어기는 대가는 DTO 한 클래스에 국한되며, 프로토콜 계약을 그대로 비추는 타입에서는 오히려 의도가 명확하다.

**`JsonUtility`를 쓸 수 없다.** Unity 내장 `JsonUtility`는 `Dictionary<,>`를 역직렬화하지 못하고, `body`는 8개 키를 가진 JSON **객체**(배열이 아니다)다. 또한 `JsonUtility`는 최상위가 객체여야 하고 `long`은 지원하지만 사전 미지원이 결정적이다. 따라서 **Newtonsoft.Json (`com.unity.nuget.newtonsoft-json`, Unity 6 패키지로 제공)** 을 쓴다.

> **검증 상태: 실행 검증 완료.** Unity 6 번들 Mono(`/Applications/Unity/Hub/Editor/6000.3.4f1/.../MonoBleedingEdge/bin/mcs`, `mono`)로 아래 §12.2 판정 로직을 컴파일·실행했고, §15 검사 중 UDP 06~17 (12건)이 통과했다. 추가로 **§14.1 Python 송신기를 그대로 실행해 루프백으로 C# 수신기에 10패킷을 보내는 실제 상호운용 시험**을 수행했다 — `accepted=10, parse=0, range=0`, `body` 8키 수신, 실측 패킷 **447 바이트**. 즉 두 예제의 필드명·타입 일치는 문서 대조가 아니라 **실행으로 확인**되었다.
>
> 단, 이 실행 검증은 판정 로직·와이어 포맷에 대한 것이다. 시험 하네스는 Newtonsoft 어셈블리 의존을 피하려 최소 JSON 리더를 썼으므로, **`JsonConvert` 사용과 `MonoBehaviour` 생명주기(`Start`/`OnDestroy`, 스레드 종료)는 QA가 실제 Unity 프로젝트에서 확인한다.** `JsonUtility` 배제 판단은 `body`가 JSON 객체(사전)라는 스키마 사실에 근거하며 런타임 검증을 요구하지 않는다.

> ⚠️ **이 예제의 알려진 한계 — 타입 엄격성 미집행 (3주차 QA 발견, 4주차 반영).**
> 아래 `JsonConvert.DeserializeObject<Packet>` 한 줄은 **§11.1이 요구하는 타입 엄격성을 집행하지 못한다.** Newtonsoft는 `"version": 1.0`, `1e3`, `"1"` 을 모두 관대하게 `int`로 변환하므로, 규격 위반 패킷이 `discardedParse` 없이 통과한다.
>
> **스펙(§11.1)이 정본이고 이 예제가 부족한 것이다.** 예제를 근거로 §11.1을 완화하지 않는다 — 완화하면 JSON 정수 리터럴과 실수·문자열 표기가 구별되지 않아, 송신기가 자리수 규칙(§11.7)을 어겨도 수신기가 조용히 받아들인다.
>
> **정합하는 구현:** `unity/VirtualAvatar/VirtualAvatar/Assets/Scripts/MotionReceiverCore.cs`의 `Parse()`가 `JObject.Parse` + `RequiredInteger()`(`JTokenType.Integer` 검사)로 **스펙대로 엄격하게** 집행한다. 이 예제가 아니라 **그 구현이 §11.1의 참조 구현**이다. 아래 예제는 필드명·타입 대조(§14 표)와 전체 흐름을 보이기 위한 축약형으로 읽어야 한다.

```csharp
using System;
using System.Collections.Generic;
using System.Net;
using System.Net.Sockets;
using System.Threading;
using Newtonsoft.Json;
using UnityEngine;

// JSON 키와 문자 단위로 일치하는 camelCase 필드 (§14.2)
[Serializable] public class Joint  { public float[] p; public float c; }
[Serializable] public class Packet {
    public int  version;
    public uint sessionId;
    public int  sequence;
    public long capturedAtMs;          // 13자리 — int면 오버플로 (§11.4.1)
    public Dictionary<string, Joint> body;
}

public class MotionReceiver : MonoBehaviour
{
    public int port = 9720;            // 기본값. 설정으로 덮어쓸 수 있다 (FR 10)
    const int ProtocolVersion = 1;
    const int MaxPacketBytes  = 1200;  // §11.8
    static readonly string[] Keys = {
        "head", "leftShoulder", "rightShoulder", "leftElbow",
        "rightElbow", "leftWrist", "rightWrist", "hipCenter" };

    UdpClient _udp;
    Thread _thread;
    volatile bool _running;

    // 수신 스레드 상태 (§12.2)
    uint _currentSessionId; long _lastSequence = -1; long _maxCapturedAtMs = -1;

    readonly object _slotLock = new object();
    Packet _latestFrame;               // 크기 1 슬롯 (§12.3)
    long _appliedSequence = -1; uint _appliedSessionId;

    public long Accepted, DiscardedDuplicate, DiscardedOutOfOrder,
                DiscardedStaleSession, DiscardedVersion, DiscardedParse,
                DiscardedRange, DiscardedOversize, SessionResets, SequenceGaps;

    void Start()
    {
        _udp = new UdpClient(new IPEndPoint(IPAddress.Loopback, port));
        _udp.Client.ReceiveBufferSize = 1 << 20;   // 1 MiB (§10.1)
        _running = true;
        _thread = new Thread(ReceiveLoop) { IsBackground = true };
        _thread.Start();
    }

    void ReceiveLoop()
    {
        var remote = new IPEndPoint(IPAddress.Any, 0);
        while (_running)
        {
            byte[] data;
            try { data = _udp.Receive(ref remote); }
            catch (SocketException) { continue; }
            catch (ObjectDisposedException) { return; }
            Handle(data);
        }
    }

    void Handle(byte[] data)
    {
        if (data.Length > MaxPacketBytes) { DiscardedOversize++; return; }   // 1

        Packet pkt;                                                          // 2
        try
        {
            pkt = JsonConvert.DeserializeObject<Packet>(
                System.Text.Encoding.UTF8.GetString(data));
            if (pkt?.body == null || pkt.body.Count != 8) { DiscardedParse++; return; }
            foreach (var name in Keys)
            {
                if (!pkt.body.TryGetValue(name, out var j) || j?.p == null || j.p.Length != 3)
                { DiscardedParse++; return; }
            }
            if (pkt.sessionId < 1) { DiscardedParse++; return; }
            if (pkt.sequence < 0 || pkt.sequence > 2147483647) { DiscardedParse++; return; }
        }
        catch (Exception) { DiscardedParse++; return; }

        if (pkt.version != ProtocolVersion) { DiscardedVersion++; return; }  // 3

        foreach (var name in Keys)                                           // 4
        {
            var j = pkt.body[name];
            foreach (var v in j.p)
                if (!(v >= -10f && v <= 10f)) { DiscardedRange++; return; }   // NaN도 거부
            if (!(j.c >= 0f && j.c <= 1f)) { DiscardedRange++; return; }
        }

        if (pkt.sessionId != _currentSessionId)                              // 5
        {
            if (_currentSessionId != 0 && pkt.capturedAtMs < _maxCapturedAtMs)
            { DiscardedStaleSession++; return; }
            _currentSessionId = pkt.sessionId;
            _lastSequence     = pkt.sequence;
            _maxCapturedAtMs  = pkt.capturedAtMs;
            SessionResets++; Accepted++; Publish(pkt);
            return;
        }

        if (pkt.sequence == _lastSequence) { DiscardedDuplicate++;  return; } // 6
        if (pkt.sequence <  _lastSequence) { DiscardedOutOfOrder++; return; }

        SequenceGaps    += pkt.sequence - _lastSequence - 1;                  // 7
        _lastSequence    = pkt.sequence;
        _maxCapturedAtMs = Math.Max(_maxCapturedAtMs, pkt.capturedAtMs);
        Accepted++; Publish(pkt);
    }

    void Publish(Packet pkt) { lock (_slotLock) { _latestFrame = pkt; } }

    /// 새 프레임이 있으면 반환. 없으면 null (§12.3 — 같은 프레임 재적용 금지)
    public Packet TakeLatest()
    {
        lock (_slotLock)
        {
            if (_latestFrame == null) return null;
            if (_latestFrame.sequence == _appliedSequence &&
                _latestFrame.sessionId == _appliedSessionId) return null;
            _appliedSequence  = _latestFrame.sequence;
            _appliedSessionId = _latestFrame.sessionId;
            return _latestFrame;
        }
    }

    void OnDestroy()
    {
        _running = false;
        _udp?.Close();            // Receive 블로킹 해제
        _thread?.Join(200);
    }
}
```

**적용 지점:** 4주차 리타게터는 `OnAnimatorIK(int layerIndex)`에서 `TakeLatest()`를 호출한다. 3주차에는 수신·카운터 표시까지만 한다.

> **2026-10-19 정정(r1.3).** 이 줄은 원래 `LateUpdate`를 지정했다(5.4절 "Animator 적용 이후 LateUpdate에서 최종 보정"). **`LateUpdate`에서는 `Animator.SetBoneLocalRotation`이 동작하지 않는다** — 경고만 나고 본 회전이 버려진다. 적용 지점의 정본은 `retargeting.md` §6.4이며, 상세 근거와 전제조건(Animator Controller·IK Pass 필수)은 그 문서에 있다. 적용 규칙은 수신측 정책이므로 이 정정은 패킷 `version`을 올리지 않는다(§0).

## 15. 3주차 검증 항목 (QA가 테스트로 옮길 대상)

8.1절 3주차 완료 기준 "Unity에서 최신 프레임 수신" + "패킷 유실·순서 확인"의 판정 대상.

**상태 열:** `검증됨` = 스펙 확정 시 architect가 Unity 번들 Mono로 §12.2 로직을 컴파일·실행해 이미 통과시킨 항목(기대값이 실측으로 고정되었다는 뜻). QA는 이를 Unity 프로젝트의 실제 구현에 대해 다시 수행한다 — 로직이 아니라 **구현**이 검증 대상이다.

| ID | 항목 | 판정 | 상태 |
|---|---|---|---|
| UDP 01 | 스키마 왕복 | Python이 만든 패킷을 §11.1 표의 타입·범위로 검증하면 전부 통과한다 | 검증됨 (interop) |
| UDP 02 | 필드명 일치 | 송신 JSON의 최상위 키 집합이 `{version, sessionId, sequence, capturedAtMs, body}`와 정확히 같고, `body` 키 집합이 §11.6 8키와 정확히 같다(대소문자 포함) | 검증됨 (interop) |
| UDP 03 | 패킷 크기 | 실측 패킷이 1200바이트 이하. 전형값 600바이트 이하 | 검증됨 (447B) |
| UDP 04 | 소수 자리수 | 직렬화된 모든 `p`·`c` 값의 소수부가 3자리 이하다 | 미검증 |
| UDP 05 | 시퀀스 단조 증가 | 연속 송신 N개의 `sequence`가 `0, 1, …, N−1`이다. 실패 프레임이 섞여도 번호가 비지 않는다(§13) | 검증됨 (10패킷) |
| UDP 06 | 중복 폐기 | 같은 패킷을 2회 보내면 `Accepted`가 1, `DiscardedDuplicate`가 1 증가한다 | 검증됨 |
| UDP 07 | 역전 폐기 | `seq 0,1,3,2` 순으로 보내면 `Accepted`=3, `DiscardedOutOfOrder`=1, `SequenceGaps`=1 | 검증됨 |
| UDP 08 | 유실 관측 | `seq 0,1,5`를 보내면 `Accepted`=3, `SequenceGaps`=3 | 검증됨 |
| UDP 09 | 재시작 회복 | `sessionId=A, seq 0..100` 뒤 `sessionId=B, seq 0`을 보내면 B의 패킷이 **채택**된다(`SessionResets`=2). 폐기되지 않는다 | 검증됨 (acc=102) |
| UDP 10 | 낙오 세션 거부 | 위 직후 `sessionId=A, seq 101`(단 `capturedAtMs`는 B보다 작게)을 보내면 `DiscardedStaleSession`=1이고 `_currentSessionId`는 B로 유지된다 | 검증됨 |
| UDP 11 | 버전 불일치 | `version=2`를 보내면 `DiscardedVersion`=1, 최신 프레임 슬롯이 갱신되지 않는다 | 검증됨 |
| UDP 12 | 파싱 실패 | 잘린 JSON, `body` 7키, `p` 길이 2, `capturedAtMs`를 문자열로 보낸 4가지가 각각 `DiscardedParse`를 증가시킨다 | 검증됨 (4/4) |
| UDP 13 | 범위 위탈 | `p`에 `11.0`, `c`에 `1.5`를 각각 보내면 `DiscardedRange`가 증가한다 | 검증됨 |
| UDP 14 | 과대 패킷 | 1300바이트 데이터그램은 `DiscardedOversize`=1이며 파싱을 시도하지 않는다 | 검증됨 |
| UDP 15 | 최신 프레임만 적용 | 한 메인 스레드 프레임 동안 5개 패킷이 도착하면 `TakeLatest()`는 마지막 `sequence`를 반환한다 | 검증됨 (seq=4) |
| UDP 16 | 재적용 방지 | 새 패킷 없이 `TakeLatest()`를 2회 호출하면 2번째는 `null`이다 | 검증됨 |
| UDP 17 | `capturedAtMs` 폭 | 값이 13자리이며 int32를 초과한다. C# `long`으로 받아 왕복 시 값이 보존된다 | 검증됨 |
| UDP 18 | 30분 연속 | 30분 송수신 중 `DiscardedParse`=0, `DiscardedOversize`=0, `DiscardedVersion`=0. `sequence`가 int32 범위를 넘지 않는다 | 미검증 (QA) |
| UDP 19 | Newtonsoft 역직렬화 | 실제 Unity 프로젝트에서 Newtonsoft가 `body` 8키를 `Dictionary<string, Joint>`로 채운다. **판정 대상은 `MotionReceiverCore.Parse()`(`JObject.Parse` + `RequiredInteger`)이지 §14.2 예제의 `JsonConvert.DeserializeObject<Packet>` 한 줄이 아니다** — 후자는 §11.1 타입 엄격성을 집행하지 못한다(§14.2 한계 주석). 따라서 `"version":1.0` / `1e3` / `"1"` 세 입력이 각각 `discardedParse`를 증가시키는지까지 확인한다 | 미검증 (QA) |
| UDP 20 | 스레드 종료 | `OnDestroy` 후 수신 스레드가 200ms 내 종료하고 포트가 해제된다(에디터 재생 반복 시 바인드 실패 없음) | 미검증 (QA) |

## 변경 이력

| 버전 | 날짜 | 변경 | 사유 |
|---|---|---|---|
| v0.2 | 2026-09-17 | 정규화 출력 좌표계 최초 확정 (왼손 Y-up, +X=피험자 오른쪽, shoulder-width unit, 어깨 중심 원점, visibility=c, 상체 8키) | 2주차 정규화 모듈 구현 착수 전 계약 확정. 기획서 5.4/6.2절 |
| **v1.0** | 2026-09-17 | **UDP 패킷 봉투 확정 (§10~§15 신규).** §1~§8 좌표계는 **변경 없음**. (1) JSON 스키마 정본: `version`/`sessionId`/`sequence`/`capturedAtMs`/`body` 5개 필수 필드, 타입·범위·인코딩(UTF-8 compact)·크기 상한 1200B. (2) `sequence`를 **int32 양수 범위, 랩어라운드 없음**으로 확정 — 2⁵³ 초과 정수가 double 파싱에서 붕괴하는 것을 C#으로 실측하고 그 구간을 회피. (3) **`sessionId` 신규 필드** — 송신기 재시작 시 `sequence` 리셋으로 수신기가 영구 정지하는 문제 해소. 나중 추가는 version 증가 대상이라 v1.0에 포함. (4) `capturedAtMs` = wall clock ms / **프레임 캡처 시각**(추론 전), 동일 PC 공유 시계 전제. (5) 수신 폐기 정책 의사코드 + 폐기 사유 10종 카운터 분리. (6) 포트 기본값 **9720** (미등록 + ephemeral 범위 밖). (7) 정규화 실패 프레임은 **송신하지 않음**, `sequence` 미소비. (8) Python/C# 예제를 실제 실행해 루프백 상호운용 확인 (447B, 8키 수신) | 3주차 "UDP 연동" 계약 확정. 기획서 5.1/5.3절, 6.1/6.2절, 8.1절 3주차, 11.2절 "Python과 Unity 예제 일치" |
| v1.0 (문서 개정) | 2026-09-22 | **`version` 증가 없음 — 와이어 계약 무변경.** (1) §9 자리표시자: 팔 뼈 회전 매핑이 `protocol/retargeting.md` r1.0으로 확정되었음을 반영하고, 리타게팅 개정은 `version` 증가 대상이 아님을 명시. (2) §14.2에 **정본 예제의 타입 엄격성 한계 주석 추가** — `JsonConvert.DeserializeObject<Packet>`는 §11.1의 `1.0`/`1e3`/`"1"` 거부를 집행하지 못하며, `MotionReceiverCore.Parse()`가 §11.1의 참조 구현임을 명시. (3) §15 UDP 19 판정 문구를 구현 기준으로 구체화(엄격성 3케이스 포함). **§11.1을 완화하지 않았다** — 스펙이 옳고 예제가 부족한 것이므로 예제 쪽에 한계를 적었다 | 3주차 QA 발견(lead summary 주의점 3번) 해소. 4주차 리타게팅 스펙 확정에 따른 상호 참조 |
| v0.3 | 2026-09-17 | (1) +Z 방향을 "카메라를 향하는 쪽 = 피험자 시선"으로 통일 — §2 축 표 괄호와 INV 7을 §3.2 수식에 맞춤. (2) §1에 왼손계 근거를 외적·행렬식으로 검증 가능하게 기술하고, §3.2의 잘못된 논증("부호 일관성이 왼손계 근거") 철회. (3) INV 6을 프레임 `cv2.flip` 재검출 방식에서 **랜드마크 배열 `x→1−x`, 라벨 불변** 방식으로 재작성 | claude-lead 스펙 검토에서 발견된 문서 내부 모순(수식 vs 산문 vs 불변식). 구현 버그가 아닌 스펙 모호성이므로 스펙 측에서 해소. 단위·원점·8키·visibility=c·degenerate 규칙은 변경 없음 |
