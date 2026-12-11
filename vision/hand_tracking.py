# Reads the webcam and counts the fingers on each hand. Used by ui.py.


import cv2
import mediapipe as mp

# Represents the webcam and the hand tracking.
# It counts the fingers up on each hand and finds where each hand is.
class HandTracker:

    # This method opens the camera and sets up MediaPipe to find up to two hands.
    def __init__(self, camera_index=1):
        self.camera = cv2.VideoCapture(camera_index)

        self.hands_module = mp.solutions.hands

        self.hands = self.hands_module.Hands(
            max_num_hands=2,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )

        self.draw = mp.solutions.drawing_utils

        # A count has to stay the same for a few frames before it is used
        self.previous_counts = {
            "Left": None,
            "Right": None
        }

        self.stable_counts = {
            "Left": 0,
            "Right": 0
        }

        self.current_counts = {
            "Left": None,
            "Right": None
        }

        self.positions = {
            "Left": None,
            "Right": None
        }

    # This method counts the fingers up on one hand, thumb included.
    def count_fingers(self, hand, side):
        points = hand.landmark
        count = 0

        if side == "Right":
            if points[4].x < points[3].x:
                count += 1
        else:
            if points[4].x > points[3].x:
                count += 1

        tips = [8, 12, 16, 20]
        joints = [6, 10, 14, 18]

        for tip, joint in zip(tips, joints):
            if points[tip].y < points[joint].y:
                count += 1

        return count

    # This method turns a finger count into a game value: five fingers means the hand is out.
    def game_value(self, count):
        if count == 5:
            return 0

        return count

    # This method gives the middle of a hand's palm, from 0 to 1 across and down the picture.
    def get_hand_position(self, hand):
        points = hand.landmark

        center_x = sum(points[i].x for i in [0, 5, 9, 13, 17]) / 5
        center_y = sum(points[i].y for i in [0, 5, 9, 13, 17]) / 5

        return center_x, center_y

    # This method reads one camera frame, finds the hands, counts their fingers,
    # and draws the tracking on the frame. It gives back the frame and the counts.
    def get_frame(self):
        success, frame = self.camera.read()

        if not success:
            return None, None

        frame = cv2.flip(frame, 1)

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = self.hands.process(rgb)

        detected = {
            "Left": False,
            "Right": False
        }

        self.positions = {
            "Left": None,
            "Right": None
        }

        if result.multi_hand_landmarks:

            for hand, side_info in zip(
                result.multi_hand_landmarks,
                result.multi_handedness
            ):

                side = side_info.classification[0].label

                count = self.count_fingers(hand, side)

                detected[side] = True
                self.positions[side] = self.get_hand_position(hand)

                if count == self.previous_counts[side]:
                    self.stable_counts[side] += 1
                else:
                    self.previous_counts[side] = count
                    self.stable_counts[side] = 1

                # Only use a count once it has held for five frames
                if self.stable_counts[side] >= 5:
                    self.current_counts[side] = self.game_value(count)

                self.draw.draw_landmarks(
                    frame,
                    hand,
                    self.hands_module.HAND_CONNECTIONS
                )

                cv2.putText(
                    frame,
                    f"{side}: {self.current_counts[side]}",
                    (20, 45 if side == "Left" else 85),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (255, 255, 255),
                    2
                )

        # Forget any hand that wasn't seen this frame
        for side in ("Left", "Right"):
            if not detected[side]:
                self.previous_counts[side] = None
                self.stable_counts[side] = 0
                self.current_counts[side] = None
                self.positions[side] = None

        counts = {
            "Left": self.current_counts["Left"],
            "Right": self.current_counts["Right"],
            "positions": self.positions.copy()
        }

        return frame, counts

    # This method closes the camera and the hand tracking.
    def close(self):
        self.camera.release()
        self.hands.close()
