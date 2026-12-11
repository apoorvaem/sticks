# Turns hand movements into attacks. Used by ui.py.

# Represents the attack gesture: raise one hand to pick it, move it to the middle,
# then move it to the left or right edge and hold it there to attack that hand.
class GestureRecognizer:

    # This method starts at the first step, picking a hand.
    def __init__(self):
        self.stage = "select"
        self.selected_hand = None
        self.center_frames = 0
        self.target_frames = 0
        self.target = None
        self.last_action = None

    # This method goes back to the first step.
    def reset(self):
        self.stage = "select"
        self.selected_hand = None
        self.center_frames = 0
        self.target_frames = 0
        self.target = None
        self.last_action = None

    # This method checks the hands for one frame and moves the gesture along.
    # It gives back whether an attack is ready, the attack, and a message for the screen.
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

        # Your fingers have to match your hands in the game first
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

        # Step 1: the higher hand is the one you pick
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

        # Step 2: move the picked hand to the middle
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

        # Step 3: move to the left or right edge, and hold it there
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

