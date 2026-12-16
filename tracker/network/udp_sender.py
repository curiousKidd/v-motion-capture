"""UDP serialization and sending for motion protocol v1."""

import json
import math
import random
import socket


HOST = "127.0.0.1"
PORT = 9720
MAX_SEQUENCE = 2147483647
KEYS = ("head", "leftShoulder", "rightShoulder", "leftElbow",
        "rightElbow", "leftWrist", "rightWrist", "hipCenter")


class MotionSender:
    def __init__(self, host=HOST, port=PORT):
        self._addr = (host, port)
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.normalize_fail = 0
        self._new_session()

    def _new_session(self):
        self._session_id = random.SystemRandom().randrange(1, 2**32)
        self._sequence = 0

    def packet(self, pose, captured_at_ms):
        """Build one protocol packet without consuming a sequence number."""
        if set(pose) != set(KEYS):
            raise ValueError("pose must contain exactly the eight protocol joints")
        if type(captured_at_ms) is not int:
            raise ValueError("captured_at_ms must be an integer")
        if self._sequence > MAX_SEQUENCE:
            self._new_session()

        body = {}
        for key in KEYS:
            joint = pose[key]
            values = joint["p"]
            if len(values) != 3:
                raise ValueError("joint position must have three components")
            values = [float(value) for value in values]
            confidence = float(joint["c"])
            if not all(math.isfinite(value) for value in (*values, confidence)):
                raise ValueError("pose contains a non-finite value")
            body[key] = {"p": [round(value, 3) for value in values],
                         "c": round(confidence, 3)}
        return {
            "version": 1,
            "sessionId": self._session_id,
            "sequence": self._sequence,
            "capturedAtMs": captured_at_ms,
            "body": body,
        }

    def send(self, pose, captured_at_ms):
        """Send a normalized pose; None is a normal tracking-loss frame."""
        if pose is None:
            self.normalize_fail += 1
            return False
        packet = self.packet(pose, captured_at_ms)
        self._sock.sendto(
            json.dumps(packet, separators=(",", ":")).encode("utf-8"), self._addr)
        self._sequence += 1
        return True

    def close(self):
        self._sock.close()


if __name__ == "__main__":
    pose = {key: {"p": [1.23456, -0.0, 0.5], "c": 0.98765} for key in KEYS}
    sender = MotionSender()
    packet = sender.packet(pose, 1790000000123)
    assert list(packet) == ["version", "sessionId", "sequence", "capturedAtMs", "body"]
    assert packet["version"] == 1 and 1 <= packet["sessionId"] < 2**32
    assert packet["sequence"] == 0 and type(packet["capturedAtMs"]) is int
    assert set(packet["body"]) == set(KEYS)
    assert packet["body"]["head"] == {"p": [1.235, -0.0, 0.5], "c": 0.988}
    assert all(-10 <= value <= 10 for joint in packet["body"].values()
               for value in joint["p"]) and all(0 <= joint["c"] <= 1
                                                    for joint in packet["body"].values())
    assert b" " not in json.dumps(packet, separators=(",", ":")).encode("utf-8")
    assert not sender.send(None, 1790000000123) and sender._sequence == 0
    sender.close()
