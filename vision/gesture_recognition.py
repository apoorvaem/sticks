class GestureRecognizer:

    def __init__(self):
        self.stage = "select"
        self.selected_hand = None
        self.center_frames = 0
        self.target_frames = 0
        self.target = None
        self.last_action = None

    def reset(self):
        self.stage = "select"
        self.selected_hand = None
        self.center_frames = 0
        self.target_frames = 0
        self.target = None
        self.last_action = None

    def update(self, counts, positions, expected):

        left = counts["Left"]
        right = counts["Right"]

        if left is None or right is None:
            self.reset()
            return {
                "ready": False,
                "action": None,
                "message": "Show both hands."
            }

        if left != expected[0] or right != expected[1]:
            self.reset()
            return {
                "ready": False,
                "action": None,
                "message": "Match your finger counts first."
            }

        left_position = positions["Left"]
        right_position = positions["Right"]

        if left_position is None or right_position is None:
            return {
                "ready": False,
                "action": None,
                "message": "Show both hands."
            }

        if self.stage == "select":

            left_y = left_position[1]
            right_y = right_position[1]

            if abs(left_y - right_y) < 0.12:
                return {
                    "ready": False,
                    "action": None,
                    "message": "Raise one hand to select it."
                }

            self.selected_hand = (
                0 if left_y < right_y else 1
            )

            self.stage = "center"

            return {
                "ready": False,
                "action": None,
                "message": "Hand selected. Move it to the centre."
            }

        selected_side = (
            "Left" if self.selected_hand == 0 else "Right"
        )

        x, y = positions[selected_side]

        if self.stage == "center":

            if 0.35 <= x <= 0.65:
                self.center_frames += 1
            else:
                self.center_frames = 0

            if self.center_frames >= 6:
                self.stage = "target"

                return {
                    "ready": False,
                    "action": None,
                    "message": "Move left or right to choose a target."
                }

            return {
                "ready": False,
                "action": None,
                "message": "Move your selected hand to the centre."
            }

        if self.stage == "target":

            if x <= 0.25:
                target = 0
            elif x >= 0.75:
                target = 1
            else:
                self.target_frames = 0
                self.target = None

                return {
                    "ready": False,
                    "action": None,
                    "message": "Move toward the left or right edge."
                }

            if target == self.target:
                self.target_frames += 1
            else:
                self.target = target
                self.target_frames = 1

            if self.target_frames >= 15:

                action = {
                    "source": self.selected_hand,
                    "target": self.target
                }

                self.last_action = action
                self.reset()

                return {
                    "ready": True,
                    "action": action,
                    "message": "Attack!"
                }

            return {
                "ready": False,
                "action": None,
                "message": "Hold to confirm..."

            }

        return {
            "ready": False,
            "action": None,
            "message": "Ready."
        }

