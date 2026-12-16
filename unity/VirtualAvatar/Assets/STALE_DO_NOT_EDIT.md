# 이 디렉토리는 낡은 사본이다 — 편집하지 마라

**실제 Unity 프로젝트는 한 단계 아래다:**

```
unity/VirtualAvatar/VirtualAvatar/Assets/Scripts/
```

(`VirtualAvatar`가 두 번 중첩된 쪽이 진짜다.)

## 왜 남아 있나

3~4주차에는 Unity 프로젝트가 없어서 `.cs` 파일만 이 위치에 작성했다. 2026-10-19에
사용자가 Unity Hub로 실제 프로젝트를 만들면서 스크립트가 위 경로로 옮겨갔고,
이 디렉토리는 그때의 사본으로 남았다.

**Unity는 이 디렉토리를 컴파일하지 않는다** — `ProjectSettings/`도 `.meta` 파일도 없다.

## 왜 위험한가

`Scripts/HumanoidRetargeter.cs`는 **수정 전 버그가 있는 버전**이다:

| | 이 사본 (낡음) | 실제 프로젝트 (정상) |
|---|---|---|
| 수신기 필드 | `public MotionReceiverCore receiver;` — Inspector 노출 불가 | `[SerializeField] MotionReceiver receiver;` |
| 적용 지점 | `LateUpdate()` — 본 회전이 적용되지 않음 | `OnAnimatorIK(int layerIndex)` |

여기를 고치면 **Unity에 아무 반영도 되지 않는데 고쳤다고 착각하게 된다.**
(`MotionReceiverCore.cs` / `RetargeterCore.cs` / `MotionReceiver.cs` 3개는 양쪽이 바이트 동일하다.)

`Assets/VRM/`의 VRM 모델도 실제 프로젝트에 같은 파일이 있다.

## 처리

**이 디렉토리(`unity/VirtualAvatar/Assets/`)는 통째로 삭제해도 된다.** 고유한 내용은 없다.
lead가 사용자 파일을 임의로 지우지 않으려고 남겨뒀을 뿐이다.
