# Sticks with the webcam, drawn on top of the camera picture.
# sticks_3d.py uses the hand tracking and the game from this file too.
#
#   Run:  python sticks_camera.py
#
# Blue hands are the computer's hands. Yellow hands are your hands.
# They show the game, not what your fingers are doing. Line your real hands up
# with the yellow hands and hold up the same number of fingers (the thumb
# doesn't count). The outline turns green when your hands match.
#
# On your turn you can:
#   Attack - move a hand up onto one of the computer's hands and hold it there.
#   Split  - press S, then the number of the split you want.
# N starts a new game, Q or Esc quits.

import argparse
import math
import time
from collections import Counter, deque

import cv2

from game import GameState
from ai import AI
from move import Move

# Size of the camera picture the game uses
W, H = 1280, 720
CX = W // 2
FONT = cv2.FONT_HERSHEY_DUPLEX
SMOOTH = cv2.LINE_AA

# Where the hands are drawn. Index 0 is the hand on the left of the screen.
AI_POS = {0: (CX - 230, 190), 1: (CX + 230, 190)}
MY_POS = {0: (CX - 230, 540), 1: (CX + 230, 540)}

ATTACK_RANGE = 170   # how close your palm has to get to a computer hand to attack it
ATTACK_HOLD = 0.4    # how many seconds to hold it there
ALIGN_RANGE = 120    # how close your palm has to be to your hand on screen
AI_DELAY = 1.3       # how many seconds before the computer moves
LOST_TIME = 0.35     # how long a hand can go unseen before it counts as gone

# Colours (blue, green, red)
WHITE = (255, 255, 255)
GREEN = (90, 220, 110)
GREY = (90, 90, 90)
LIGHT_GREEN = (200, 255, 200)
YELLOW = (0, 215, 255)
YELLOW_EDGE = (0, 140, 190)
BLUE = (230, 140, 40)
BLUE_EDGE = (140, 70, 10)

# The MediaPipe points for each finger (index, middle, ring, pinky):
# its tip, its middle joint and its knuckle. Point 0 is the wrist.
FINGER_POINTS = ((8, 6, 5), (12, 10, 9), (16, 14, 13), (20, 18, 17))
PALM_POINTS = (0, 5, 9, 13, 17)


# This method tells which of the four fingers are up (the thumb is ignored).
# A finger is up when its tip is well past its knuckle, away from the wrist.
def fingers_up(points):
    wrist = points[0]
    up = []
    for tip, joint, knuckle in FINGER_POINTS:
        tip_reach = math.dist(points[tip], wrist)
        up.append(tip_reach > 1.35 * math.dist(points[knuckle], wrist) and tip_reach > math.dist(points[joint], wrist))
    return up


# This method gives the middle of a palm.
def palm_middle(points):
    x = sum(points[i][0] for i in PALM_POINTS) / len(PALM_POINTS)
    y = sum(points[i][1] for i in PALM_POINTS) / len(PALM_POINTS)
    return x, y


# Represents one of your hands (slot 0 is your left hand, slot 1 your right).
class HandSlot:

    # This method starts with the hand not seen yet.
    def __init__(self, slot):
        self.slot = slot
        self.clear()

    # This method forgets the hand, for when it can't be seen.
    def clear(self):
        self.visible = False
        self.points = None
        self.palm = None
        self.count = 0
        self.up = [False] * 4
        self.recent_counts = deque(maxlen=7)
        self.last_seen = -1e9

    # This method takes the newest points for the hand from the camera.
    def update(self, points, now):
        palm = palm_middle(points)
        # Ease the palm toward where it is, so it doesn't jitter
        if self.visible:
            palm = (self.palm[0] + (palm[0] - self.palm[0]) * 0.55, self.palm[1] + (palm[1] - self.palm[1]) * 0.55)
        self.palm = palm
        self.points = points
        self.up = fingers_up(points)
        # Use the most common count from the last few frames, so one bad frame doesn't change it
        self.recent_counts.append(sum(self.up))
        self.count = Counter(self.recent_counts).most_common(1)[0][0]
        self.visible = True
        self.last_seen = now


# This method decides which hand is which. hands is a list of (points, "Left" or "Right").
# The picture is mirrored, so MediaPipe's "Left" is your left hand, on the left of the screen.
def sort_hands(hands):
    if len(hands) == 1:
        points, label = hands[0]
        if label == "Left":
            return {0: points}
        if label == "Right":
            return {1: points}
        return {0 if palm_middle(points)[0] < W / 2 else 1: points}

    hands = list(hands[:2])
    if {label for _, label in hands} == {"Left", "Right"}:
        return {(0 if label == "Left" else 1): points for points, label in hands}

    # Both hands got the same label, so go by which is further left
    hands.sort(key=lambda hand: palm_middle(hand[0])[0])
    return {0: hands[0][0], 1: hands[1][0]}


# This method cuts the camera picture to the game's shape and size.
def fit_picture(frame):
    height, width = frame.shape[:2]
    if width / height > W / H:
        new_width = int(height * W / H)
        left = (width - new_width) // 2
        frame = frame[:, left:left + new_width]
    else:
        new_height = int(width * H / W)
        top = (height - new_height) // 2
        frame = frame[top:top + new_height]
    return cv2.resize(frame, (W, H))


# Represents the webcam and the hand tracking.
class HandInput:

    # This method opens a camera and sets up MediaPipe to find up to two hands.
    def __init__(self, camera_index=0):
        import mediapipe as mp

        self.mp_hands = mp.solutions.hands
        self.camera = cv2.VideoCapture(camera_index)
        if not self.camera.isOpened():
            self.camera.release()
            raise RuntimeError(f"Could not open camera {camera_index}")
        self.hands = self.mp_hands.Hands(
            max_num_hands=2,
            model_complexity=1,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        self.connections = list(self.mp_hands.HAND_CONNECTIONS)
        self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        self.slots = [HandSlot(0), HandSlot(1)]
        self.dark = False

    # This method reads one camera frame and updates both hands.
    # It gives back the frame, or None if the camera stopped.
    def read(self):
        ok, frame = self.camera.read()
        if not ok:
            return None
        frame = fit_picture(cv2.flip(frame, 1))

        # A black picture means something is covering the camera
        self.dark = float(frame[::40, ::40].mean()) < 8

        result = self.hands.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        now = time.perf_counter()
        found = {}
        if result.multi_hand_landmarks:
            hands = []
            for i, hand in enumerate(result.multi_hand_landmarks):
                points = [(point.x * W, point.y * H) for point in hand.landmark]
                label = result.multi_handedness[i].classification[0].label if result.multi_handedness else None
                hands.append((points, label))
            found = sort_hands(hands)

        for slot in self.slots:
            if slot.slot in found:
                slot.update(found[slot.slot], now)
            elif slot.visible and now - slot.last_seen > LOST_TIME:
                slot.clear()
        return frame

    # This method closes the camera and the hand tracking.
    def close(self):
        self.camera.release()
        self.hands.close()


# This method writes text centred on a spot, white with a black outline.
def write(picture, words, x, y):
    (width, height), _ = cv2.getTextSize(words, FONT, 1.2, 3)
    corner = (int(x - width / 2), int(y + height / 2))
    cv2.putText(picture, words, corner, FONT, 1.2, (0, 0, 0), 7, SMOOTH)
    cv2.putText(picture, words, corner, FONT, 1.2, WHITE, 3, SMOOTH)


# This method draws a hand: a palm with a number of fingers up.
# up is True for fingers pointing up the screen, False for pointing down.
def draw_hand(picture, x, y, value, up, fill, edge):
    direction = -1 if up else 1
    fingers = []
    for k in range(4):
        finger_x = x - 51 + k * 34
        length = 95 if k < value else 20
        fingers.append(((finger_x, y + direction * 50), (finger_x, y + direction * (58 + length))))

    # The outline first, then the fill on top
    for start, end in fingers:
        cv2.line(picture, start, end, edge, 32, SMOOTH)
        cv2.circle(picture, end, 16, edge, -1, SMOOTH)
    cv2.rectangle(picture, (x - 72, y - 58), (x + 72, y + 58), edge, -1)
    for start, end in fingers:
        cv2.line(picture, start, end, fill, 26, SMOOTH)
        cv2.circle(picture, end, 13, fill, -1, SMOOTH)
    cv2.rectangle(picture, (x - 67, y - 53), (x + 67, y + 53), fill, -1)


# Represents the game played with your hands: it watches your hands for attacks,
# takes split keys, lets the computer move, and draws everything.
class App:

    # This method starts a game. inp is the camera input and level is 1, 2 or 3.
    def __init__(self, inp, level=2):
        self.inp = inp
        self.level = level
        self.new_game()

    # This method starts a new game.
    def new_game(self):
        self.game = GameState()
        self.ai = AI(side="ai", depth=self.level)
        self.armed = False
        self.hold = {}
        self.split_mode = False
        self.wait = AI_DELAY
        self.arrow = None

    # This method tells whether the game is over.
    def over(self):
        return self.game.get_winner() is not None or self.game.is_draw()

    # This method lists the splits you can make right now.
    def split_options(self):
        return [move for move in self.game.get_legal_moves() if move.move_type == "split"]

    # This method tells whether your real hand is on your hand on screen,
    # holding up the same number of fingers.
    def matched(self, slot):
        hand = self.inp.slots[slot]
        value = self.game.player[slot]
        if not hand.visible:
            return value == 0
        x, y = MY_POS[slot]
        return math.hypot(hand.palm[0] - x, hand.palm[1] - y) <= ALIGN_RANGE and hand.count == value

    # This method makes a move for you or the computer.
    def do_move(self, move, who):
        # An arrow shows what was just hit
        if move.move_type == "attack":
            if who == "player":
                start, end = MY_POS[move.source], AI_POS[move.target]
            else:
                start, end = AI_POS[move.source], MY_POS[move.target]
            self.arrow = {"start": start, "end": end, "time": 0.0}
        self.game.apply_move(move)
        self.hold.clear()
        self.armed = False
        self.wait = AI_DELAY

    # This method checks whether you are attacking: one of your hands held
    # on one of the computer's hands for long enough.
    def update_attack(self, dt):
        inside = {}
        for slot in (0, 1):
            hand = self.inp.slots[slot]
            if hand.visible:
                for target in (0, 1):
                    if math.hypot(hand.palm[0] - AI_POS[target][0], hand.palm[1] - AI_POS[target][1]) < ATTACK_RANGE:
                        inside[slot] = target

        # Your hands have to be clear of the computer's hands before a new attack can start
        if not inside:
            self.armed = True
        if not self.armed:
            self.hold.clear()
            return

        for key in list(self.hold):
            if inside.get(key[0]) != key[1]:
                del self.hold[key]
        for slot, target in inside.items():
            # A hand that is out can't attack or be attacked
            if self.game.player[slot] == 0 or self.game.ai[target] == 0:
                continue
            self.hold[(slot, target)] = self.hold.get((slot, target), 0.0) + dt
            if self.hold[(slot, target)] >= ATTACK_HOLD:
                self.do_move(Move("attack", source=slot, target=target), "player")
                return

    # This method moves the game along by dt seconds.
    def update(self, dt):
        if self.arrow:
            self.arrow["time"] += dt
            if self.arrow["time"] > 1.0:
                self.arrow = None
        if self.over():
            return
        if self.game.turn == "player":
            if not self.split_mode:
                self.update_attack(dt)
        else:
            self.wait -= dt
            if self.wait <= 0:
                move = self.ai.choose_move(self.game)
                if move is not None:
                    self.do_move(move, "ai")

    # This method handles a key: N new game, S split, and a number to pick a split.
    def on_key(self, key):
        letter = chr(key).lower() if 0 <= key < 256 else ""
        my_turn = self.game.turn == "player" and not self.over()
        if letter == "n":
            self.new_game()
        elif letter == "s" and my_turn:
            self.split_mode = not self.split_mode
        elif letter.isdigit() and self.split_mode and my_turn:
            options = self.split_options()
            if 1 <= int(letter) <= len(options):
                self.split_mode = False
                self.do_move(options[int(letter) - 1], "player")

    # This method draws the game on top of the camera picture.
    def render(self, frame):
        picture = frame.copy()
        game = self.game

        # Your hands, see-through so you can line your real hands up with them
        overlay = picture.copy()
        for slot in (0, 1):
            edge = GREEN if self.matched(slot) else YELLOW_EDGE
            draw_hand(overlay, *MY_POS[slot], game.player[slot], True, YELLOW, edge)
        picture = cv2.addWeighted(overlay, 0.55, picture, 0.45, 0)

        # Your real hands as the camera sees them. A big dot is a finger that counts as up.
        for hand in self.inp.slots:
            if not hand.visible:
                continue
            for a, b in self.inp.connections:
                start = (int(hand.points[a][0]), int(hand.points[a][1]))
                end = (int(hand.points[b][0]), int(hand.points[b][1]))
                cv2.line(picture, start, end, LIGHT_GREEN, 2, SMOOTH)
            for (tip, _, _), up in zip(FINGER_POINTS, hand.up):
                tip_spot = (int(hand.points[tip][0]), int(hand.points[tip][1]))
                cv2.circle(picture, tip_spot, 9 if up else 4, GREEN, -1, SMOOTH)

        # The computer's hands, and the numbers on every hand
        for target in (0, 1):
            draw_hand(picture, *AI_POS[target], game.ai[target], False, BLUE, BLUE_EDGE)
            write(picture, str(game.ai[target]), *AI_POS[target])
        for slot in (0, 1):
            write(picture, str(game.player[slot]), *MY_POS[slot])

        # The attack circles, which fill up as you hold your hand there
        if game.turn == "player" and not self.over() and not self.split_mode:
            for target in (0, 1):
                if game.ai[target] == 0:
                    continue
                cv2.circle(picture, AI_POS[target], ATTACK_RANGE, WHITE if self.armed else GREY, 2, SMOOTH)
                held = max([seconds for (_, hit), seconds in self.hold.items() if hit == target] or [0.0])
                if held > 0:
                    fill = int(360 * min(1.0, held / ATTACK_HOLD))
                    cv2.ellipse(picture, AI_POS[target], (ATTACK_RANGE + 8, ATTACK_RANGE + 8), -90, 0, fill, WHITE, 6, SMOOTH)

        # The arrow showing what was just hit
        if self.arrow:
            start = (int(self.arrow["start"][0]), int(self.arrow["start"][1]))
            end = (int(self.arrow["end"][0]), int(self.arrow["end"][1]))
            cv2.arrowedLine(picture, start, end, WHITE, 8, SMOOTH, tipLength=0.12)

        # The words
        if self.over():
            winner = game.get_winner()
            if winner == "player":
                write(picture, "YOU WIN", CX, 330)
            elif winner == "ai":
                write(picture, "COMPUTER WINS", CX, 330)
            else:
                write(picture, "DRAW", CX, 330)
            write(picture, "Press N to play again", CX, 390)
        elif self.split_mode:
            write(picture, "SPLIT: press a number", CX, 45)
            write(picture, "left + right", CX, 250)
            for i, move in enumerate(self.split_options()[:4]):
                write(picture, f"{i + 1}:  {move.new_hands[0]} + {move.new_hands[1]}", CX, 305 + i * 50)
        else:
            write(picture, "YOUR TURN" if game.turn == "player" else "COMPUTER'S TURN", CX, 45)
        if self.inp.dark:
            write(picture, "Camera is blocked", CX, 360)
        return picture


# This method tries the camera you asked for first, then the others, until one opens.
def open_input(first):
    for index in dict.fromkeys((first, 1, 0, 2)):
        try:
            inp = HandInput(index)
            print(f"Using camera {index}")
            return inp
        except (ImportError, AttributeError):
            raise
        except Exception:
            continue
    return None


# This method opens the camera and runs the game until you quit.
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--camera", type=int, default=1, help="camera number")
    parser.add_argument("--level", type=int, default=2, choices=(1, 2, 3), help="1 easy, 2 medium, 3 hard")
    args = parser.parse_args()

    try:
        inp = open_input(args.camera)
    except ImportError:
        print("Run: pip install opencv-python mediapipe numpy")
        return
    except AttributeError:
        print("This mediapipe has no mp.solutions. Try: pip install mediapipe==0.10.14")
        return
    if inp is None:
        print("No camera found. Close other apps that use the camera and try again.")
        return

    window = "Sticks"
    cv2.namedWindow(window, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(window, W, H)
    app = App(inp, args.level)
    last = time.perf_counter()

    while True:
        now = time.perf_counter()
        dt, last = min(0.05, now - last), now
        frame = inp.read()
        if frame is None:
            print("Lost the camera feed.")
            break
        app.update(dt)
        cv2.imshow(window, app.render(frame))
        key = cv2.waitKey(1) & 0xFF
        if key in (27, ord("q"), ord("Q")):
            break
        if key != 255:
            app.on_key(key)

    inp.close()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
