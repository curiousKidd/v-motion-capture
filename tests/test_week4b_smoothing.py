"""Week-4B acceptance tests for timestamp-based protocol-pose smoothing."""

import math
import pathlib
import random
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
from tracker.filters.one_euro import KEYS, OneEuroFilter, PoseSmoother
from tracker.network.udp_sender import MotionSender


def pose(value=0.0):
    return {key: {"p": [value, 0.0, 0.0], "c": 0.75} for key in KEYS}


def variance(values):
    mean = sum(values) / len(values)
    return sum((value - mean) ** 2 for value in values) / len(values)


def test_a_stationary_jitter_variance_is_reduced():
    """Fixed-seed noise: post-warmup output variance is at most one fifth."""
    noise = random.Random(20261019)
    smoother = PoseSmoother()
    inputs = [noise.gauss(0.0, 0.03) for _ in range(240)]
    outputs = [smoother.filter(pose(value), index * 33)["head"]["p"][0]
               for index, value in enumerate(inputs)]
    input_variance = variance(inputs[30:])
    output_variance = variance(outputs[30:])
    assert output_variance / input_variance <= 0.20


def test_b_step_reaches_90_percent_within_10_frames():
    smoother = PoseSmoother()
    smoother.filter(pose(0.0), 0)
    values = [smoother.filter(pose(1.0), (index + 1) * 33)["leftWrist"]["p"][0]
              for index in range(10)]
    assert values[-1] >= 0.90


def test_c_beta_adapts_faster_than_fixed_lowpass():
    adaptive = OneEuroFilter(min_cutoff=0.8, beta=0.5, d_cutoff=1.0)
    fixed = OneEuroFilter(min_cutoff=0.8, beta=0.0, d_cutoff=1.0)
    adaptive.filter(0.0, 0)
    fixed.filter(0.0, 0)
    adaptive_value = [adaptive.filter(1.0, (index + 1) * 33) for index in range(5)][-1]
    fixed_value = [fixed.filter(1.0, (index + 1) * 33) for index in range(5)][-1]
    assert adaptive_value > fixed_value


def test_d_reactive_wrist_is_less_smoothed_for_same_noise():
    smoother = PoseSmoother()
    noise = random.Random(7)
    outputs = [smoother.filter(pose(noise.gauss(0.0, 0.03)), index * 33)
               for index in range(180)]
    wrist_variance = variance([frame["leftWrist"]["p"][0] for frame in outputs[30:]])
    shoulder_variance = variance([frame["leftShoulder"]["p"][0] for frame in outputs[30:]])
    assert wrist_variance > shoulder_variance


def test_e_loss_passes_through_and_reacquisition_resets_state():
    smoother = PoseSmoother()
    smoother.filter(pose(0.0), 0)
    smoother.filter(pose(0.0), 33)
    assert smoother.filter(None, 66) is None
    reacquired = smoother.filter(pose(10.0), 99)
    assert reacquired["head"]["p"][0] == pytest.approx(10.0)


def test_f_shape_is_preserved_and_udp_packet_accepts_result():
    output = PoseSmoother().filter(pose(1.23456), 1234)
    assert tuple(output) == KEYS
    assert all(set(joint) == {"p", "c"} and len(joint["p"]) == 3
               and math.isfinite(value) for joint in output.values()
               for value in joint["p"])
    sender = MotionSender()
    try:
        packet = sender.packet(output, 1234)
    finally:
        sender.close()
    assert tuple(packet["body"]) == KEYS
