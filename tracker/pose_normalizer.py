"""Convert MediaPipe pose landmarks to the v0.3 motion-protocol coordinates."""

import math
import time
from types import SimpleNamespace


_started_at = time.perf_counter()
_frames = 0
_normalize_fail = 0


def _confidence(landmark):
    return max(0.0, min(1.0, float(landmark.visibility)))


def _stats():
    elapsed = max(time.perf_counter() - _started_at, 1e-9)
    print(f"frames={_frames} normalize_fail={_normalize_fail} avg_fps={_frames / elapsed:.1f}")


def normalize_pose(landmarks, width, height):
    """Return eight protocol joints for a 33-item MediaPipe landmark list, or None."""
    global _frames, _normalize_fail
    _frames += 1

    # ponytail: no filtering or cached scale; add week-6 loss handling if continuity is needed.
    try:
        # ponytail: reject vertical loss and axis inversion from invalid frame dimensions.
        if not (width > 0 and height > 0):
            raise ValueError("invalid frame dimensions")
        aspect = height / width
        left_shoulder, right_shoulder = landmarks[11], landmarks[12]
        left_c, right_c = _confidence(left_shoulder), _confidence(right_shoulder)
        sx = (left_shoulder.x + right_shoulder.x) / 2
        sy = (left_shoulder.y + right_shoulder.y) * aspect / 2
        shoulder_width = math.hypot(
            left_shoulder.x - right_shoulder.x,
            (left_shoulder.y - right_shoulder.y) * aspect,
        )
    except (AttributeError, IndexError, TypeError, ValueError, ZeroDivisionError):
        shoulder_width = 0.0
        left_c = right_c = 0.0

    if (not math.isfinite(shoulder_width) or shoulder_width < 0.02
            or left_c < 0.5 or right_c < 0.5):
        _normalize_fail += 1
        _stats()
        return None

    def joint(landmark, confidence):
        x = -(landmark.x - sx) / shoulder_width
        y = -(landmark.y * aspect - sy) / shoulder_width
        z = -landmark.z / shoulder_width
        if not all(map(math.isfinite, (x, y, z))):
            raise ValueError("non-finite normalized coordinate")
        return {"p": [x, y, z], "c": confidence}

    try:
        hip_left, hip_right = landmarks[23], landmarks[24]
        hip = SimpleNamespace(
            x=(hip_left.x + hip_right.x) / 2,
            y=(hip_left.y + hip_right.y) / 2,
            z=(hip_left.z + hip_right.z) / 2,
        )
        result = {
            "head": joint(landmarks[0], _confidence(landmarks[0])),
            "leftShoulder": joint(left_shoulder, left_c),
            "rightShoulder": joint(right_shoulder, right_c),
            "leftElbow": joint(landmarks[13], _confidence(landmarks[13])),
            "rightElbow": joint(landmarks[14], _confidence(landmarks[14])),
            "leftWrist": joint(landmarks[15], _confidence(landmarks[15])),
            "rightWrist": joint(landmarks[16], _confidence(landmarks[16])),
            "hipCenter": joint(hip, min(_confidence(hip_left), _confidence(hip_right))),
        }
    except (AttributeError, IndexError, TypeError, ValueError, ZeroDivisionError):
        _normalize_fail += 1
        _stats()
        return None

    _stats()
    return result


if __name__ == "__main__":
    fixture = [SimpleNamespace(x=0.5, y=0.5, z=0.0, visibility=1.0, presence=1.0)
               for _ in range(33)]
    fixture[11] = SimpleNamespace(x=0.65, y=0.40, z=-0.1, visibility=1.0, presence=1.0)
    fixture[12] = SimpleNamespace(x=0.35, y=0.40, z=-0.1, visibility=1.0, presence=1.0)
    pose = normalize_pose(fixture, 1000, 1000)
    left, right = pose["leftShoulder"]["p"], pose["rightShoulder"]["p"]
    assert abs((left[0] + right[0]) / 2) < 1e-6
    assert abs(math.hypot(left[0] - right[0], left[1] - right[1]) - 1.0) < 1e-6
    assert right[0] > 0 > left[0]

    fixture[12] = SimpleNamespace(x=0.64, y=0.40, z=-0.1, visibility=1.0, presence=1.0)
    assert normalize_pose(fixture, 1000, 1000) is None
