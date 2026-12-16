"""Week 2 live check: confirm MediaPipe idx16 (anatomical right wrist) has smaller
image-x than idx15 (left wrist) on an unmirrored frame, and vice versa.

Run, then raise ONLY your right hand and press 'r'; raise ONLY your left hand and
press 'l'. Prints PASS/FAIL for each and exits after both are captured. 'q' to quit.
"""

import cv2
import mediapipe as mp

from camera import frames
from pose_tracker import ensure_model

from mediapipe.tasks.python import BaseOptions
from mediapipe.tasks.python.vision import PoseLandmarker, PoseLandmarkerOptions, RunningMode

LEFT_WRIST, RIGHT_WRIST = 15, 16


def check(landmarks, expect_right_raised):
    left_x, right_x = landmarks[LEFT_WRIST].x, landmarks[RIGHT_WRIST].x
    # protocol v0.3: anatomical right (idx16) has smaller image-x than left (idx15)
    # on an unmirrored frame, regardless of which hand is raised. This just confirms
    # MediaPipe's left/right labels match anatomy (not mirrored) on this camera setup.
    ok = right_x < left_x
    label = "RIGHT hand raised" if expect_right_raised else "LEFT hand raised"
    print(f"{label}: left_x={left_x:.3f} right_x={right_x:.3f} -> {'PASS' if ok else 'FAIL'}")


def main():
    options = PoseLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=ensure_model()),
        running_mode=RunningMode.VIDEO,
    )
    done = {"r": False, "l": False}
    with PoseLandmarker.create_from_options(options) as landmarker:
        for frame, ts_ms in frames(0):
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB,
                                 data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            result = landmarker.detect_for_video(mp_image, int(ts_ms))
            cv2.putText(frame, "Raise ONLY right hand, press 'r'. ONLY left, press 'l'. 'q' quits.",
                        (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            cv2.imshow("Handedness check (unmirrored)", frame)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            if key in (ord("r"), ord("l")) and result.pose_landmarks:
                which = "r" if key == ord("r") else "l"
                check(result.pose_landmarks[0], expect_right_raised=(which == "r"))
                done[which] = True
                if all(done.values()):
                    break
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
