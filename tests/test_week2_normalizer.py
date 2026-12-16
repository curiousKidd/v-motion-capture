"""Week-2 acceptance: motion_protocol v0.3 section 8 invariants 1-8.

No camera, no mediapipe. Fixed SimpleNamespace landmark fixtures only.
Fixture conventions (v0.3 sections 2.1 / 8):
  - unmirrored frame: anatomical left (idx 11) sits at the LARGER image x
  - image y grows DOWNWARD, so "arm raised" means smaller y
  - mediapipe z is more negative when closer to the camera; protocol +Z is
    toward the camera, so the closer point has the LARGER protocol Z
Default frame is 1280x720 (aspect 0.5625) because the module's own __main__
check only ever used 1000x1000, leaving the aspect-correction path unverified.
"""

import json
import math
import pathlib
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
from tracker import pose_normalizer
from tracker.pose_normalizer import normalize_pose

W, H = 1280, 720
TOL = 1e-6
KEYS = {"head", "leftShoulder", "rightShoulder", "leftElbow", "rightElbow",
        "leftWrist", "rightWrist", "hipCenter"}


def lm(x, y, z=0.0, c=1.0):
    return SimpleNamespace(x=x, y=y, z=z, visibility=c, presence=c)


def frontal(overrides=None):
    """33 landmarks, frontal pose, arms down. x_11 > x_12 (unmirrored frame)."""
    pose = [lm(0.5, 0.5) for _ in range(33)]
    pose[0] = lm(0.50, 0.25, -0.20)          # nose
    pose[11] = lm(0.62, 0.40, -0.10)         # left shoulder (subject's left)
    pose[12] = lm(0.38, 0.40, -0.10)         # right shoulder
    pose[13] = lm(0.66, 0.55, -0.10)         # left elbow
    pose[14] = lm(0.34, 0.55, -0.10)         # right elbow
    pose[15] = lm(0.68, 0.70, -0.10)         # left wrist
    pose[16] = lm(0.32, 0.70, -0.10)         # right wrist
    pose[23] = lm(0.57, 0.85, 0.05)          # left hip
    pose[24] = lm(0.43, 0.85, 0.05)          # right hip
    for idx, landmark in (overrides or {}).items():
        pose[idx] = landmark
    return pose


def mirror_x(landmarks):
    """INV 6: replace x with 1-x, keep index labels / y / z / visibility."""
    return [lm(1.0 - p.x, p.y, p.z, p.visibility) for p in landmarks]


def X(pose, key):
    return pose[key]["p"][0]


def Y(pose, key):
    return pose[key]["p"][1]


def Z(pose, key):
    return pose[key]["p"][2]


def fail_delta(fn):
    """Return (result, normalize_fail increase). Module counter is global with
    no reset hook, so assert on the delta, never the absolute value."""
    before = pose_normalizer._normalize_fail
    result = fn()
    return result, pose_normalizer._normalize_fail - before


# --------------------------------------------------------------------------
# INV 1 - origin
# --------------------------------------------------------------------------

@pytest.mark.parametrize("size", [(1280, 720), (1920, 1080), (640, 480), (1000, 1000)])
def test_inv1_shoulder_midpoint_is_origin(size):
    pose = normalize_pose(frontal(), *size)
    assert abs((X(pose, "leftShoulder") + X(pose, "rightShoulder")) / 2) < TOL
    assert abs((Y(pose, "leftShoulder") + Y(pose, "rightShoulder")) / 2) < TOL


def test_inv1_holds_for_tilted_shoulders():
    pose = normalize_pose(frontal({11: lm(0.62, 0.34, -0.10),
                                     12: lm(0.38, 0.46, -0.10)}), W, H)
    assert abs((X(pose, "leftShoulder") + X(pose, "rightShoulder")) / 2) < TOL
    assert abs((Y(pose, "leftShoulder") + Y(pose, "rightShoulder")) / 2) < TOL


# --------------------------------------------------------------------------
# INV 2 - scale (shoulder width == 1.0 regardless of distance / resolution)
# --------------------------------------------------------------------------

def shoulder_width(pose):
    return math.hypot(X(pose, "leftShoulder") - X(pose, "rightShoulder"),
                      Y(pose, "leftShoulder") - Y(pose, "rightShoulder"))


@pytest.mark.parametrize("size", [(1280, 720), (1920, 1080), (640, 480), (1000, 1000)])
@pytest.mark.parametrize("half", [0.04, 0.12, 0.30])  # camera distance: far -> near
def test_inv2_shoulder_width_is_one(size, half):
    pose = normalize_pose(frontal({11: lm(0.5 + half, 0.40, -0.10),
                                     12: lm(0.5 - half, 0.40, -0.10)}), *size)
    assert abs(shoulder_width(pose) - 1.0) < TOL


def test_inv2_scale_invariant_across_distance_and_resolution():
    """Same body, different camera distance AND different resolution -> same 1.0."""
    near = normalize_pose(frontal({11: lm(0.80, 0.40, -0.30),
                                     12: lm(0.20, 0.40, -0.30)}), 1920, 1080)
    far = normalize_pose(frontal({11: lm(0.545, 0.40, -0.02),
                                    12: lm(0.455, 0.40, -0.02)}), 640, 480)
    assert abs(shoulder_width(near) - 1.0) < TOL
    assert abs(shoulder_width(far) - 1.0) < TOL


def test_inv2_aspect_correction_is_actually_applied():
    """Vertical distances must scale with H/W. A normalizer that ignores aspect
    ratio passes every square-frame test and fails this one."""
    vertical = frontal({11: lm(0.50, 0.30, -0.10), 12: lm(0.50, 0.50, -0.10)})
    # shoulders stacked vertically: raw dy=0.2, corrected dy = 0.2 * H/W
    square = normalize_pose(vertical, 1000, 1000)
    wide = normalize_pose(vertical, 1280, 720)
    assert abs(shoulder_width(square) - 1.0) < TOL
    assert abs(shoulder_width(wide) - 1.0) < TOL
    # a wrist at the same raw y offset lands at a different normalized Y,
    # because w = 0.2*a shrinks with a while the offset shrinks identically ->
    # ratio identical; so compare against the closed form instead.
    a = 720 / 1280
    w = 0.2 * a
    expected = -((0.70 * a) - ((0.30 + 0.50) / 2 * a)) / w
    assert abs(Y(wide, "leftWrist") - expected) < TOL


def test_inv2_matches_closed_form_formula():
    """Cross-check section 3.2 verbatim on a 16:9 frame."""
    pose_in = frontal()
    a = H / W
    sx = (pose_in[11].x + pose_in[12].x) / 2
    sy = (pose_in[11].y * a + pose_in[12].y * a) / 2
    w = math.hypot(pose_in[11].x - pose_in[12].x, (pose_in[11].y - pose_in[12].y) * a)
    out = normalize_pose(pose_in, W, H)
    for key, idx in [("head", 0), ("leftElbow", 13), ("rightWrist", 16)]:
        src = pose_in[idx]
        assert abs(X(out, key) - (-(src.x - sx) / w)) < TOL
        assert abs(Y(out, key) - (-(src.y * a - sy) / w)) < TOL
        assert abs(Z(out, key) - (-src.z / w)) < TOL


# --------------------------------------------------------------------------
# INV 3 - left/right sign (subject's own right is +X)
# --------------------------------------------------------------------------

@pytest.mark.parametrize("size", [(1280, 720), (1920, 1080), (1000, 1000)])
def test_inv3_subject_right_is_positive_x(size):
    pose = normalize_pose(frontal(), *size)
    assert X(pose, "rightShoulder") > 0 > X(pose, "leftShoulder")


def test_inv3_whole_right_chain_is_positive_x():
    pose = normalize_pose(frontal(), W, H)
    for key in ("rightShoulder", "rightElbow", "rightWrist"):
        assert X(pose, key) > 0, key
    for key in ("leftShoulder", "leftElbow", "leftWrist"):
        assert X(pose, key) < 0, key


def test_inv3_holds_when_torso_shifted_off_center():
    """Origin is the shoulder centre, not the image centre."""
    pose = normalize_pose(frontal({11: lm(0.92, 0.40, -0.10),
                                     12: lm(0.68, 0.40, -0.10),
                                     15: lm(0.98, 0.70, -0.10),
                                     16: lm(0.62, 0.70, -0.10)}), W, H)
    assert X(pose, "rightShoulder") > 0 > X(pose, "leftShoulder")
    assert X(pose, "rightWrist") > 0 > X(pose, "leftWrist")


# --------------------------------------------------------------------------
# INV 4 - up/down sign (image y grows downward, protocol +Y is up)
# --------------------------------------------------------------------------

def test_inv4_raised_right_hand_is_positive_y():
    # raised = SMALLER image y than the shoulder
    pose = normalize_pose(frontal({14: lm(0.30, 0.42, -0.10),
                                     16: lm(0.28, 0.28, -0.10)}), W, H)
    assert Y(pose, "rightWrist") > 0
    assert Y(pose, "rightWrist") > Y(pose, "rightShoulder")


def test_inv4_lowered_right_hand_is_below_shoulder():
    pose = normalize_pose(frontal(), W, H)  # wrists at y=0.70, shoulders y=0.40
    assert Y(pose, "rightWrist") < Y(pose, "rightShoulder")
    assert Y(pose, "rightWrist") < 0


def test_inv4_head_above_hips():
    pose = normalize_pose(frontal(), W, H)
    assert Y(pose, "head") > 0 > Y(pose, "hipCenter")


@pytest.mark.parametrize("size", [(1280, 720), (1920, 1080), (640, 480), (1000, 1000)])
def test_inv4_sign_independent_of_aspect_ratio(size):
    pose = normalize_pose(frontal({16: lm(0.28, 0.20, -0.10)}), *size)
    assert Y(pose, "rightWrist") > 0
    assert Y(pose, "head") > 0
    assert Y(pose, "hipCenter") < 0


def test_inv4_both_arms_raised():
    pose = normalize_pose(frontal({15: lm(0.72, 0.22, -0.10),
                                     16: lm(0.28, 0.22, -0.10)}), W, H)
    assert Y(pose, "leftWrist") > 0 and Y(pose, "rightWrist") > 0
    assert Y(pose, "leftWrist") == pytest.approx(Y(pose, "rightWrist"), abs=TOL)


# --------------------------------------------------------------------------
# INV 5 - arms not swapped
# --------------------------------------------------------------------------

def test_inv5_right_arm_extended_sideways():
    # subject's right = smaller image x -> extend further toward x=0
    pose = normalize_pose(frontal({14: lm(0.22, 0.40, -0.10),
                                     16: lm(0.08, 0.40, -0.10)}), W, H)
    assert X(pose, "rightWrist") > X(pose, "rightShoulder")
    assert abs(X(pose, "rightWrist")) > abs(X(pose, "leftWrist"))


def test_inv5_left_arm_extended_sideways():
    pose = normalize_pose(frontal({13: lm(0.78, 0.40, -0.10),
                                     15: lm(0.92, 0.40, -0.10)}), W, H)
    assert X(pose, "leftWrist") < X(pose, "leftShoulder")
    assert abs(X(pose, "leftWrist")) > abs(X(pose, "rightWrist"))


def test_inv5_extended_arm_does_not_leak_into_opposite_key():
    """Only the right arm moves; the left keys must not change at all."""
    base = normalize_pose(frontal(), W, H)
    moved = normalize_pose(frontal({14: lm(0.22, 0.40, -0.10),
                                      16: lm(0.08, 0.40, -0.10)}), W, H)
    for key in ("leftShoulder", "leftElbow", "leftWrist"):
        assert moved[key]["p"] == pytest.approx(base[key]["p"], abs=TOL), key
    assert X(moved, "rightWrist") > X(base, "rightWrist")


def test_inv5_crossed_arms_keep_their_labels():
    """Right wrist reaches across to the subject's left side: the key must still
    be rightWrist, and its X must go negative rather than appear on the left."""
    pose = normalize_pose(frontal({14: lm(0.45, 0.50, -0.10),
                                     16: lm(0.72, 0.50, -0.10)}), W, H)
    assert X(pose, "rightWrist") < 0
    assert X(pose, "rightShoulder") > 0
    assert X(pose, "leftWrist") == pytest.approx(
        X(normalize_pose(frontal(), W, H), "leftWrist"), abs=TOL)


# --------------------------------------------------------------------------
# INV 6 - x-mirror invariant at landmark-array level
# --------------------------------------------------------------------------

@pytest.mark.parametrize("size", [(1280, 720), (1920, 1080), (640, 480), (1000, 1000)])
def test_inv6_mirror_flips_x_only(size):
    src = frontal({15: lm(0.74, 0.24, -0.33), 16: lm(0.30, 0.66, 0.12)})
    base = normalize_pose(src, *size)
    mirrored = normalize_pose(mirror_x(src), *size)
    assert set(mirrored) == set(base)
    for key in base:
        assert X(mirrored, key) == pytest.approx(-X(base, key), abs=TOL), key
        assert Y(mirrored, key) == pytest.approx(Y(base, key), abs=TOL), key
        assert Z(mirrored, key) == pytest.approx(Z(base, key), abs=TOL), key


def test_inv6_mirror_preserves_confidence():
    src = frontal({15: lm(0.68, 0.70, -0.10, 0.62), 16: lm(0.32, 0.70, -0.10, 0.91)})
    base = normalize_pose(src, W, H)
    mirrored = normalize_pose(mirror_x(src), W, H)
    for key in base:
        assert mirrored[key]["c"] == pytest.approx(base[key]["c"]), key


def test_inv6_mirror_is_an_involution():
    src = frontal()
    base = normalize_pose(src, W, H)
    twice = normalize_pose(mirror_x(mirror_x(src)), W, H)
    for key in base:
        assert twice[key]["p"] == pytest.approx(base[key]["p"], abs=TOL), key


def test_inv6_mirrored_right_shoulder_becomes_negative_x():
    """Sanity: the mirror really does swap sides numerically (labels unchanged)."""
    src = frontal()
    mirrored = normalize_pose(mirror_x(src), W, H)
    assert X(mirrored, "rightShoulder") < 0 < X(mirrored, "leftShoulder")


# --------------------------------------------------------------------------
# INV 7 - Z sign only (magnitude deliberately not checked, section 5)
# --------------------------------------------------------------------------

def test_inv7_closer_landmark_has_larger_protocol_z():
    # right wrist closer to camera (more negative mediapipe z) than left wrist
    pose = normalize_pose(frontal({15: lm(0.68, 0.70, +0.25),
                                     16: lm(0.32, 0.70, -0.25)}), W, H)
    assert Z(pose, "rightWrist") > Z(pose, "leftWrist")


def test_inv7_z_sign_monotonic_across_depth_sweep():
    zs = []
    for depth in (-0.4, -0.2, 0.0, 0.2, 0.4):
        pose = normalize_pose(frontal({16: lm(0.32, 0.70, depth)}), W, H)
        zs.append(Z(pose, "rightWrist"))
    assert zs == sorted(zs, reverse=True), zs  # closer (more negative) -> larger Z


def test_inv7_negative_mediapipe_z_gives_positive_protocol_z():
    pose = normalize_pose(frontal({0: lm(0.50, 0.25, -0.30)}), W, H)
    assert Z(pose, "head") > 0


@pytest.mark.parametrize("size", [(1280, 720), (1000, 1000)])
def test_inv7_z_has_no_origin_shift(size):
    """Section 3.2: Z is scale-only, never re-centred on the shoulders."""
    src = frontal()
    pose = normalize_pose(src, *size)
    a = size[1] / size[0]
    w = math.hypot(src[11].x - src[12].x, (src[11].y - src[12].y) * a)
    assert Z(pose, "head") == pytest.approx(-src[0].z / w, abs=TOL)
    # shoulders share z here, so a re-centred Z would be exactly 0
    assert abs(Z(pose, "leftShoulder")) > TOL


# --------------------------------------------------------------------------
# INV 8 - degenerate cases: no exception, None, counter +1, no inf/nan
# --------------------------------------------------------------------------

def assert_clean_fail(landmarks, width=W, height=H):
    result, delta = fail_delta(lambda: normalize_pose(landmarks, width, height))
    assert result is None
    assert delta == 1
    return result


def test_inv8_shoulders_overlapping_exactly():
    assert_clean_fail(frontal({11: lm(0.50, 0.40, -0.10), 12: lm(0.50, 0.40, -0.10)}))


def test_inv8_shoulder_width_just_below_threshold():
    # raw dx = 0.019 < 0.02
    assert_clean_fail(frontal({11: lm(0.5095, 0.40, -0.10),
                                 12: lm(0.4905, 0.40, -0.10)}))


def test_inv8_shoulder_width_just_above_threshold_succeeds():
    pose, delta = fail_delta(lambda: normalize_pose(
        frontal({11: lm(0.5105, 0.40, -0.10), 12: lm(0.4895, 0.40, -0.10)}), W, H))
    assert pose is not None
    assert delta == 0
    assert abs(shoulder_width(pose) - 1.0) < TOL


def test_inv8_aspect_ratio_can_push_width_below_threshold():
    """Vertically-separated shoulders: dy=0.03 raw, but 0.03*0.5625=0.0169 < 0.02
    after aspect correction. Only a normalizer that applies `a` fails this."""
    vertical = frontal({11: lm(0.50, 0.385, -0.10), 12: lm(0.50, 0.415, -0.10)})
    assert normalize_pose(vertical, 1000, 1000) is not None   # a=1.0 -> 0.030
    assert_clean_fail(vertical, 1280, 720)                    # a=0.5625 -> 0.0169


@pytest.mark.parametrize("c_left,c_right", [(0.49, 1.0), (1.0, 0.49), (0.0, 0.0)])
def test_inv8_low_shoulder_confidence_fails(c_left, c_right):
    assert_clean_fail(frontal({11: lm(0.62, 0.40, -0.10, c_left),
                                 12: lm(0.38, 0.40, -0.10, c_right)}))


@pytest.mark.parametrize("c", [0.5, 0.51])
def test_inv8_confidence_at_or_above_threshold_succeeds(c):
    pose, delta = fail_delta(lambda: normalize_pose(
        frontal({11: lm(0.62, 0.40, -0.10, c), 12: lm(0.38, 0.40, -0.10, c)}), W, H))
    assert pose is not None and delta == 0


@pytest.mark.parametrize("bad", [
    pytest.param(frontal({11: lm(float("nan"), 0.40, -0.10)}), id="nan-shoulder-x"),
    pytest.param(frontal({12: lm(float("inf"), 0.40, -0.10)}), id="inf-shoulder-x"),
    pytest.param(frontal({11: lm(0.62, float("nan"), -0.10)}), id="nan-shoulder-y"),
])
def test_inv8_nonfinite_shoulders_fail_cleanly(bad):
    assert_clean_fail(bad)


@pytest.mark.parametrize("bad", [
    pytest.param(frontal({0: lm(float("nan"), 0.25, -0.20)}), id="nan-head"),
    pytest.param(frontal({16: lm(0.32, 0.70, float("inf"))}), id="inf-wrist-z"),
    pytest.param(frontal({23: lm(0.57, 0.85, float("nan"))}), id="nan-hip-z"),
    pytest.param(frontal({13: lm(float("-inf"), 0.55, -0.10)}), id="neginf-elbow"),
])
def test_inv8_nonfinite_non_shoulder_landmark_fails_cleanly(bad):
    """joint() raises ValueError internally; the outer except must convert it to
    a counted None, not let it escape."""
    assert_clean_fail(bad)


@pytest.mark.parametrize("width,height", [(0, 720), (1280, 0), (-1280, 720),
                                          (1280, -720)])
def test_inv8_degenerate_frame_size_does_not_raise(width, height):
    """Exception safety only: no frame size may make normalize_pose raise, and
    nothing non-finite may reach the output. Correctness of these sizes is
    asserted separately below."""
    result, delta = fail_delta(lambda: normalize_pose(frontal(), width, height))
    if result is None:
        assert delta == 1
    else:
        assert_finite(result)


def test_width_zero_is_rejected():
    """W=0 -> ZeroDivisionError on H/W, caught and counted. Correct."""
    assert_clean_fail(frontal(), 0, 720)


def test_height_zero_should_be_rejected():
    raised = frontal({16: lm(0.32, 0.20, -0.10)})  # right hand clearly raised
    pose = normalize_pose(raised, 1280, 0)
    assert pose is None or Y(pose, "rightWrist") > 0


@pytest.mark.parametrize("width,height", [(-1280, 720), (1280, -720)])
def test_negative_frame_size_should_not_invert_y(width, height):
    raised = frontal({16: lm(0.32, 0.20, -0.10)})
    pose = normalize_pose(raised, width, height)
    assert pose is None or Y(pose, "rightWrist") > 0


@pytest.mark.parametrize("count", [0, 11, 12, 13, 17, 23, 24])
def test_inv8_short_landmark_list_fails_cleanly(count):
    """Any list missing an index the normalizer reads (max = 24) must fail
    cleanly, not raise IndexError."""
    assert_clean_fail(frontal()[:count])


@pytest.mark.parametrize("count", [25, 32, 33])
def test_inv8_list_with_all_read_indices_succeeds(count):
    """Documented boundary: 25 items is enough because the highest index read
    is 24. A shorter-than-33 list is not rejected -- normalize_pose does not
    validate list length, it only needs indices 0/11-16/23/24."""
    pose, delta = fail_delta(lambda: normalize_pose(frontal()[:count], W, H))
    assert pose is not None and delta == 0
    assert_finite(pose)


def test_inv8_missing_attribute_fails_cleanly():
    broken = frontal()
    broken[15] = SimpleNamespace(x=0.68, y=0.70, visibility=1.0)  # no .z
    assert_clean_fail(broken)


def test_inv8_none_landmarks_fails_cleanly():
    assert_clean_fail(None)


def test_inv8_huge_z_stays_finite_or_fails_cleanly():
    pose, delta = fail_delta(lambda: normalize_pose(
        frontal({16: lm(0.32, 0.70, 1e300)}), W, H))
    if pose is None:
        assert delta == 1
    else:
        assert_finite(pose)


@pytest.mark.parametrize("y", [0.0, 1.0])
def test_inv8_y_at_image_boundary(y):
    pose = normalize_pose(frontal({16: lm(0.32, y, -0.10)}), W, H)
    assert pose is not None
    assert_finite(pose)


def test_inv8_landmarks_far_outside_frame_stay_finite():
    """Off-screen exit (9.1 'screen exit'): mediapipe may emit x/y outside 0..1."""
    pose = normalize_pose(frontal({15: lm(1.8, -0.9, -0.10),
                                     16: lm(-1.4, 2.2, -0.10)}), W, H)
    assert pose is not None
    assert_finite(pose)


def assert_finite(pose):
    for key, joint in pose.items():
        for axis, value in zip("XYZ", joint["p"]):
            assert math.isfinite(value), f"{key}.{axis} = {value}"
        assert math.isfinite(joint["c"]), key


def test_inv8_counter_delta_is_exactly_one_per_failure():
    """Repeated failures increment by exactly 1 each, and successes by 0."""
    bad = frontal({11: lm(0.50, 0.40, -0.10), 12: lm(0.50, 0.40, -0.10)})
    before = pose_normalizer._normalize_fail
    for _ in range(3):
        assert normalize_pose(bad, W, H) is None
    assert pose_normalizer._normalize_fail - before == 3
    normalize_pose(frontal(), W, H)
    assert pose_normalizer._normalize_fail - before == 3


def test_counters_have_no_reset_hook():
    """QA-W2-03 (spec gap, not a bug): section 3.3 requires only that
    normalize_fail increments, so the module-global counters with no reset are
    contract-compliant. Recorded here because it forces every counter
    assertion in this file to use deltas, and week 7's stats UI / 9.2's
    availability ratio will need a per-session reset."""
    assert not hasattr(pose_normalizer, "reset_stats")
    assert isinstance(pose_normalizer._normalize_fail, int)
    assert isinstance(pose_normalizer._frames, int)


def test_frame_counter_increments_on_success_and_failure():
    """Section 3.3 / 9.2: normalize_fail / frames is the availability ratio, so
    the frame counter must count failed frames too."""
    before = pose_normalizer._frames
    normalize_pose(frontal(), W, H)
    normalize_pose(frontal({11: lm(0.50, 0.40), 12: lm(0.50, 0.40)}), W, H)
    assert pose_normalizer._frames - before == 2


# --------------------------------------------------------------------------
# Section 6 / 7 - output contract (week-3 JSON body compatibility)
# --------------------------------------------------------------------------

def test_section6_exactly_eight_keys_and_no_shoulder_center():
    pose = normalize_pose(frontal(), W, H)
    assert set(pose) == KEYS
    assert len(pose) == 8
    assert "shoulderCenter" not in pose


def test_section6_output_shape_is_p_list_and_c_float():
    pose = normalize_pose(frontal(), W, H)
    for key, joint in pose.items():
        assert set(joint) == {"p", "c"}, key
        assert isinstance(joint["p"], list) and len(joint["p"]) == 3, key
        assert all(isinstance(v, float) for v in joint["p"]), key
        assert isinstance(joint["c"], float), key


def test_section6_output_is_json_serializable():
    pose = normalize_pose(frontal(), W, H)
    body = json.loads(json.dumps(pose))
    assert set(body) == KEYS
    assert body["rightShoulder"]["p"][0] > 0


def test_section6_hip_center_is_midpoint_of_23_24():
    src = frontal()
    pose = normalize_pose(src, W, H)
    a = H / W
    sx = (src[11].x + src[12].x) / 2
    sy = (src[11].y + src[12].y) * a / 2
    w = math.hypot(src[11].x - src[12].x, (src[11].y - src[12].y) * a)
    mx = (src[23].x + src[24].x) / 2
    my = (src[23].y + src[24].y) / 2
    assert X(pose, "hipCenter") == pytest.approx(-(mx - sx) / w, abs=TOL)
    assert Y(pose, "hipCenter") == pytest.approx(-(my * a - sy) / w, abs=TOL)


def test_section7_confidence_comes_from_visibility_not_presence():
    src = frontal()
    src[0] = SimpleNamespace(x=0.50, y=0.25, z=-0.20, visibility=0.33, presence=0.99)
    pose = normalize_pose(src, W, H)
    assert pose["head"]["c"] == pytest.approx(0.33)


def test_section7_confidence_is_clamped_to_0_1():
    src = frontal({13: lm(0.66, 0.55, -0.10, 1.7), 14: lm(0.34, 0.55, -0.10, -0.4)})
    pose = normalize_pose(src, W, H)
    assert pose["leftElbow"]["c"] == 1.0
    assert pose["rightElbow"]["c"] == 0.0


@pytest.mark.parametrize("c23,c24", [(0.9, 0.2), (0.2, 0.9), (0.5, 0.5)])
def test_section7_hip_center_confidence_is_min(c23, c24):
    src = frontal({23: lm(0.57, 0.85, 0.05, c23), 24: lm(0.43, 0.85, 0.05, c24)})
    pose = normalize_pose(src, W, H)
    assert pose["hipCenter"]["c"] == pytest.approx(min(c23, c24))


def test_section4_no_pixel_or_image_normalized_values_leak():
    """Section 4: only shoulder-width units leave the module. A 1.0-wide shoulder
    span means no raw 0..1 image coordinate can survive unscaled."""
    pose = normalize_pose(frontal(), W, H)
    assert abs(shoulder_width(pose) - 1.0) < TOL
    for key, joint in pose.items():
        for value in joint["p"]:
            assert abs(value) < 50.0, f"{key} implausible for shoulder-width unit"
