"""
Sticks Mock Test

  Blue hands -> computer's hands
  Yellow hands -> player's hands
  
  These hands show the game state, not what the player's fingers are doing. 
  Player will align their real hands with the yellow hands and display the
  same number of fingers (disregarding the thumb). The outline turns green when
  the player's hands match the game state.

  During the player's turn, they can choose to:

  Attack - Raise their hand up to the computer's hand and hold it there.
  Split - Press S, then select a split from the available options.
  Keys - N starts a new game, Q/Esc quits the game.
"""

import argparse
import math
import time
from collections import Counter, deque

import cv2
import numpy as np

from game import GameState
from ai import AI
from move import Move

W, H = 1280, 720
CX = W // 2
FONT = cv2.FONT_HERSHEY_DUPLEX
AA = cv2.LINE_AA

AI_POS = {0: (CX - 230, 190), 1: (CX + 230, 190)}    # computer hands (top)
MY_POS = {0: (CX - 230, 540), 1: (CX + 230, 540)}    # your hands (bottom)
NAMES = ("Left", "Right")

ZONE_R = 170        # how close your palm must get to a computer hand to attack
ATTACK_HOLD = 0.4   # seconds to hold it there
ALIGN_R = 120       # how close your palm must be to your on-screen hand
AI_DELAY = 1.3      # seconds before the computer moves

WHITE = (255, 255, 255)
GREEN = (90, 220, 110)
YELLOW = (0, 215, 255)
YELLOW_EDGE = (0, 140, 190)
BLUE = (230, 140, 40)
BLUE_EDGE = (140, 70, 10)


# ----------------------------------------------------------------------------
# hand tracking (camera -> two hands -> finger counts)
# ----------------------------------------------------------------------------

# (tip, pip, knuckle) landmark ids for index, middle, ring, pinky
FINGER_IDS = ((8, 6, 5), (12, 10, 9), (16, 14, 13), (20, 18, 17))


def finger_flags(lm):
    """Which of the four fingers (thumb ignored) are up."""
    wrist = lm[0]
    flags = []
    for tip, pip, mcp in FINGER_IDS:
        d_tip = math.dist(lm[tip], wrist)
        flags.append(d_tip > 1.35 * math.dist(lm[mcp], wrist) and d_tip > math.dist(lm[pip], wrist))
    return flags


class HandSlot:
    """One of your hands (slot 0 = left hand, slot 1 = right hand)."""

    def __init__(self, slot):
        self.slot = slot
        self.clear()

    def clear(self):
        self.visible = False
        self.lm = None
        self.palm = None
        self.count = 0
        self.ext = [False] * 4
        self.hist = deque(maxlen=7)
        self.last_seen = -1e9

    def update(self, lm, now):
        pts = [lm[i] for i in (0, 5, 9, 13, 17)]
        p = (sum(q[0] for q in pts) / 5, sum(q[1] for q in pts) / 5)
        if self.visible:
            p = (self.palm[0] + (p[0] - self.palm[0]) * 0.55, self.palm[1] + (p[1] - self.palm[1]) * 0.55)
        self.palm = p
        self.lm = lm
        self.ext = finger_flags(lm)
        self.hist.append(sum(self.ext))
        self.count = Counter(self.hist).most_common(1)[0][0]   # steady count, ignores 1-frame blips
        self.visible = True
        self.last_seen = now


def _palm_x(lm):
    return sum(lm[i][0] for i in (0, 5, 9, 13, 17)) / 5


def assign_slots(items):
    """items = [(landmarks, 'Left'/'Right')]. Image is mirrored, so MediaPipe's
    'Left' is your left hand, which is also on the left of the screen."""
    if len(items) == 1:
        lm, label = items[0]
        slot = 0 if label == "Left" else 1 if label == "Right" else (0 if _palm_x(lm) < W / 2 else 1)
        return {slot: lm}
    items = list(items[:2])
    if {it[1] for it in items} == {"Left", "Right"}:
        return {(0 if label == "Left" else 1): lm for lm, label in items}
    items.sort(key=lambda it: _palm_x(it[0]))
    return {0: items[0][0], 1: items[1][0]}


def center_crop_resize(frame):
    h, w = frame.shape[:2]
    if w / h > W / H:
        nw = int(h * W / H)
        frame = frame[:, (w - nw) // 2:(w - nw) // 2 + nw]
    else:
        nh = int(w * H / W)
        frame = frame[(h - nh) // 2:(h - nh) // 2 + nh]
    return cv2.resize(frame, (W, H))


class HandInput:
    LOST_GRACE = 0.35

    def __init__(self, camera_index=0):
        import mediapipe as mp

        self.mp_hands = mp.solutions.hands
        self.cap = cv2.VideoCapture(camera_index)
        if not self.cap.isOpened():
            self.cap.release()
            raise RuntimeError(f"Could not open camera {camera_index}")
        self.hands = self.mp_hands.Hands(max_num_hands=2, model_complexity=1,
                                         min_detection_confidence=0.5, min_tracking_confidence=0.5)
        self.connections = list(self.mp_hands.HAND_CONNECTIONS)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        self.slots = [HandSlot(0), HandSlot(1)]
        self.dark = False

    def read(self):
        ok, frame = self.cap.read()
        if not ok:
            return None
        frame = center_crop_resize(cv2.flip(frame, 1))
        self.dark = float(frame[::40, ::40].mean()) < 8     # black picture = camera blocked
        res = self.hands.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        now = time.perf_counter()
        found = {}
        if res.multi_hand_landmarks:
            items = []
            for i, hl in enumerate(res.multi_hand_landmarks):
                lm = [(p.x * W, p.y * H) for p in hl.landmark]
                label = res.multi_handedness[i].classification[0].label if res.multi_handedness else None
                items.append((lm, label))
            found = assign_slots(items)
        for s in self.slots:
            if s.slot in found:
                s.update(found[s.slot], now)
            elif s.visible and now - s.last_seen > self.LOST_GRACE:
                s.clear()
        return frame

    def close(self):
        self.cap.release()
        self.hands.close()


# ----------------------------------------------------------------------------
# drawing (plain shapes)
# ----------------------------------------------------------------------------

def text(img, s, x, y):
    """All text in the game looks like this."""
    (tw, th), _ = cv2.getTextSize(s, FONT, 1.2, 3)
    org = (int(x - tw / 2), int(y + th / 2))
    cv2.putText(img, s, org, FONT, 1.2, (0, 0, 0), 7, AA)
    cv2.putText(img, s, org, FONT, 1.2, WHITE, 3, AA)


def draw_hand(img, x, y, value, up, fill, edge):
    """A palm box with `value` fingers up. up=True: fingers point up."""
    d = -1 if up else 1
    fingers = []
    for k in range(4):
        fx = x - 51 + k * 34
        length = 95 if k < value else 20
        fingers.append(((fx, y + d * 50), (fx, y + d * (58 + length))))
    for a, b in fingers:
        cv2.line(img, a, b, edge, 32, AA)
        cv2.circle(img, b, 16, edge, -1, AA)
    cv2.rectangle(img, (x - 72, y - 58), (x + 72, y + 58), edge, -1)
    for a, b in fingers:
        cv2.line(img, a, b, fill, 26, AA)
        cv2.circle(img, b, 13, fill, -1, AA)
    cv2.rectangle(img, (x - 67, y - 53), (x + 67, y + 53), fill, -1)


# ----------------------------------------------------------------------------
# the game
# ----------------------------------------------------------------------------

class App:
    def __init__(self, inp, level=2):
        self.inp = inp
        self.level = level
        self.new_game()

    def new_game(self):
        self.game = GameState()
        self.ai = AI(side="ai", depth=self.level)
        self.armed = False
        self.hold = {}
        self.split_mode = False
        self.wait = AI_DELAY
        self.fx = None

    def over(self):
        return self.game.get_winner() is not None or self.game.is_draw()

    def split_options(self):
        return [m for m in self.game.get_legal_moves() if m.move_type == "split"]

    def matched(self, s):
        """True when your real hand is on your on-screen hand showing the same number."""
        sl, v = self.inp.slots[s], self.game.player[s]
        if not sl.visible:
            return v == 0
        x, y = MY_POS[s]
        return math.hypot(sl.palm[0] - x, sl.palm[1] - y) <= ALIGN_R and sl.count == v

    def do_move(self, move, who):
        if move.move_type == "attack":
            if who == "player":
                a, b = MY_POS[move.source], AI_POS[move.target]
            else:
                a, b = AI_POS[move.source], MY_POS[move.target]
            self.fx = {"a": a, "b": b, "t": 0.0}      # arrow showing what was hit
        self.game.apply_move(move)
        self.hold.clear()
        self.armed = False
        self.wait = AI_DELAY

    def update_attack(self, dt):
        inside = {}
        for s in (0, 1):
            sl = self.inp.slots[s]
            if sl.visible:
                for j in (0, 1):
                    if math.hypot(sl.palm[0] - AI_POS[j][0], sl.palm[1] - AI_POS[j][1]) < ZONE_R:
                        inside[s] = j
        if not inside:
            self.armed = True            # hands are clear, so a new attack can start
        if not self.armed:
            self.hold.clear()
            return
        for key in list(self.hold):
            if inside.get(key[0]) != key[1]:
                del self.hold[key]
        for s, j in inside.items():
            if self.game.player[s] == 0 or self.game.ai[j] == 0:
                continue                 # an OUT hand can't attack or be attacked
            self.hold[(s, j)] = self.hold.get((s, j), 0.0) + dt
            if self.hold[(s, j)] >= ATTACK_HOLD:
                self.do_move(Move("attack", source=s, target=j), "player")
                return

    def update(self, dt):
        if self.fx:
            self.fx["t"] += dt
            if self.fx["t"] > 1.0:
                self.fx = None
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

    def on_key(self, key):
        k = chr(key).lower() if 0 <= key < 256 else ""
        mine = self.game.turn == "player" and not self.over()
        if k == "n":
            self.new_game()
        elif k == "s" and mine:
            self.split_mode = not self.split_mode
        elif k.isdigit() and self.split_mode and mine:
            options = self.split_options()
            if 1 <= int(k) <= len(options):
                self.split_mode = False
                self.do_move(options[int(k) - 1], "player")

    def render(self, frame):
        img = frame.copy()
        g = self.game

        # your hands (yellow, see-through so you can line your real hands up)
        ov = img.copy()
        for s in (0, 1):
            draw_hand(ov, *MY_POS[s], g.player[s], True, YELLOW, GREEN if self.matched(s) else YELLOW_EDGE)
        img = cv2.addWeighted(ov, 0.55, img, 0.45, 0)

        # your real hands as tracked (big dot = finger being counted)
        for sl in self.inp.slots:
            if not sl.visible:
                continue
            for a, b in self.inp.connections:
                cv2.line(img, (int(sl.lm[a][0]), int(sl.lm[a][1])), (int(sl.lm[b][0]), int(sl.lm[b][1])),
                         (200, 255, 200), 2, AA)
            for (tip, _, _), up in zip(FINGER_IDS, sl.ext):
                cv2.circle(img, (int(sl.lm[tip][0]), int(sl.lm[tip][1])), 9 if up else 4, GREEN, -1, AA)

        # computer hands (blue)
        for j in (0, 1):
            draw_hand(img, *AI_POS[j], g.ai[j], False, BLUE, BLUE_EDGE)
            text(img, str(g.ai[j]), *AI_POS[j])
        for s in (0, 1):
            text(img, str(g.player[s]), *MY_POS[s])

        # attack circles
        if g.turn == "player" and not self.over() and not self.split_mode:
            for j in (0, 1):
                if g.ai[j] == 0:
                    continue
                cv2.circle(img, AI_POS[j], ZONE_R, WHITE if self.armed else (90, 90, 90), 2, AA)
                held = max([t for (s, jj), t in self.hold.items() if jj == j] or [0.0])
                if held > 0:
                    cv2.ellipse(img, AI_POS[j], (ZONE_R + 8, ZONE_R + 8), -90, 0,
                                int(360 * min(1.0, held / ATTACK_HOLD)), WHITE, 6, AA)

        # arrow showing what was just hit
        if self.fx:
            a = (int(self.fx["a"][0]), int(self.fx["a"][1]))
            b = (int(self.fx["b"][0]), int(self.fx["b"][1]))
            cv2.arrowedLine(img, a, b, WHITE, 8, AA, tipLength=0.12)

        # text
        if self.over():
            w = g.get_winner()
            text(img, "YOU WIN" if w == "player" else "COMPUTER WINS" if w == "ai" else "DRAW", CX, 330)
            text(img, "Press N to play again", CX, 390)
        elif self.split_mode:
            text(img, "SPLIT: press a number", CX, 45)
            text(img, "left + right", CX, 250)
            for i, m in enumerate(self.split_options()[:4]):
                text(img, f"{i + 1}:  {m.new_hands[0]} + {m.new_hands[1]}", CX, 305 + i * 50)
        else:
            text(img, "YOUR TURN" if g.turn == "player" else "COMPUTER'S TURN", CX, 45)
        if self.inp.dark:
            text(img, "Camera is blocked", CX, 360)
        return img


def open_input(first):
    """Try the wanted camera first, then the others, until one opens."""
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--camera", type=int, default=1, help="camera number")
    ap.add_argument("--level", type=int, default=2, choices=(1, 2, 3), help="1 easy, 2 medium, 3 hard")
    args = ap.parse_args()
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

    win = "Sticks mock"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(win, W, H)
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
        cv2.imshow(win, app.render(frame))
        key = cv2.waitKey(1) & 0xFF
        if key in (27, ord("q"), ord("Q")):
            break
        if key != 255:
            app.on_key(key)
    inp.close()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
