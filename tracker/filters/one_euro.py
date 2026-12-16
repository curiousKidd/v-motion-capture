"""Timestamp-based One Euro smoothing for normalized motion-protocol poses."""

import math


KEYS = ("head", "leftShoulder", "rightShoulder", "leftElbow",
        "rightElbow", "leftWrist", "rightWrist", "hipCenter")
STABLE_KEYS = ("head", "leftShoulder", "rightShoulder", "hipCenter")
REACTIVE_KEYS = ("leftElbow", "rightElbow", "leftWrist", "rightWrist")

# Body anchors favor steadiness; arms favor responsiveness during intentional motion.
DEFAULT_STABLE_PARAMS = {"min_cutoff": 0.8, "beta": 0.08, "d_cutoff": 1.0}
DEFAULT_REACTIVE_PARAMS = {"min_cutoff": 1.8, "beta": 0.35, "d_cutoff": 1.0}


class OneEuroFilter:
    """One scalar One Euro Filter (Casiez et al., 2012)."""

    def __init__(self, min_cutoff=1.0, beta=0.0, d_cutoff=1.0):
        if min_cutoff <= 0 or d_cutoff <= 0 or beta < 0:
            raise ValueError("cutoffs must be positive and beta must be non-negative")
        self.min_cutoff = float(min_cutoff)
        self.beta = float(beta)
        self.d_cutoff = float(d_cutoff)
        self.reset()

    @staticmethod
    def _alpha(cutoff, dt):
        return 1.0 / (1.0 + (1.0 / (2.0 * math.pi * cutoff)) / dt)

    def reset(self):
        """Forget prior input; the next value passes through unchanged."""
        self._timestamp_ms = None
        self._x = None
        self._dx = 0.0

    def filter(self, value, timestamp_ms):
        """Filter ``value`` using millisecond capture timestamps, not frame rate."""
        value = float(value)
        if not math.isfinite(value):
            raise ValueError("One Euro Filter input must be finite")
        if self._timestamp_ms is None or timestamp_ms <= self._timestamp_ms:
            self._timestamp_ms = timestamp_ms
            self._x = value
            self._dx = 0.0
            return value

        dt = (timestamp_ms - self._timestamp_ms) / 1000.0
        derivative = (value - self._x) / dt
        derivative_alpha = self._alpha(self.d_cutoff, dt)
        self._dx += derivative_alpha * (derivative - self._dx)
        alpha = self._alpha(self.min_cutoff + self.beta * abs(self._dx), dt)
        self._x += alpha * (value - self._x)
        self._timestamp_ms = timestamp_ms
        return self._x


class PoseSmoother:
    """Apply independently configured One Euro filters to all eight pose joints."""

    def __init__(self, stable_params=None, reactive_params=None):
        stable = {**DEFAULT_STABLE_PARAMS, **(stable_params or {})}
        reactive = {**DEFAULT_REACTIVE_PARAMS, **(reactive_params or {})}
        self._filters = {
            key: tuple(OneEuroFilter(**(stable if key in STABLE_KEYS else reactive))
                       for _ in range(3))
            for key in KEYS
        }

    def reset(self):
        for axes in self._filters.values():
            for axis in axes:
                axis.reset()

    def filter(self, pose, captured_at_ms):
        """Return a smoothed pose, or pass through loss after resetting state.

        A tracking-loss frame resets every joint so reacquisition cannot blend
        a new subject/pose with stale samples; its first valid frame is raw.
        """
        if pose is None:
            self.reset()
            return None
        # ponytail: trust normalize_pose's established eight-joint input contract;
        # add schema validation here only if another pose producer is introduced.
        return {
            key: {"p": [axis.filter(value, captured_at_ms)
                        for axis, value in zip(self._filters[key], pose[key]["p"])],
                  "c": pose[key]["c"]}
            for key in KEYS
        }


if __name__ == "__main__":
    smoother = PoseSmoother()
    pose = {key: {"p": [0.0, 0.0, 0.0], "c": 1.0} for key in KEYS}
    assert smoother.filter(pose, 1000) == pose
    assert smoother.filter(None, 1033) is None
