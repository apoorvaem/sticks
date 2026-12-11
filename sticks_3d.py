# Sticks Café, the 3D version of Sticks.
#
# This file runs the camera, the hand tracking and the game (from sticks_camera.py)
# and sends the game to the Godot window, which draws the cafe and the 3D hands.
#
#   1. Run this file:  python sticks_3d.py
#   2. Open the godot folder in Godot and press Play (F5).
#
# The game waits until you pick a seat in Godot. Milo plays level 1,
# Hazel level 2 and Kona level 3.
# The small camera window shows what the hand tracking sees.
# Keys work in either window: S split, 1-4 pick a split, N new game, Q quit.

import argparse
import json
import socket
import time

import cv2

from sticks_camera import AI_POS, ATTACK_HOLD, H, MY_POS, W, App, open_input

GODOT_ADDRESS = ("127.0.0.1", 4242)
KEYS_PORT = 4243
PREVIEW_SIZE = (480, 270)


# Represents the same game as sticks_camera.py, but it also remembers the last move
# so Godot can animate it, and it waits while you're in the menus.
class Game3D(App):

    # This method starts paused, until you sit down at a table.
    def __init__(self, inp, level=2):
        self.move_number = 0
        self.last_move = None
        self.paused = True
        super().__init__(inp, level)

    # This method starts a new game at a level, when you sit down at a table.
    def sit_down(self, level):
        self.level = level
        self.new_game()
        self.paused = False

    # This method starts a new game and forgets the last move.
    def new_game(self):
        super().new_game()
        self.last_move = None

    # This method makes a move and remembers it.
    def do_move(self, move, who):
        super().do_move(move, who)
        self.move_number += 1
        self.last_move = {
            "who": who,
            "type": move.move_type,
            "source": move.source,
            "target": move.target,
        }


# This method packs up everything Godot needs to draw one frame.
def game_message(app, inp):
    game = app.game

    hands = []
    for slot in inp.slots:
        hand = {"seen": slot.visible, "match": app.matched(slot.slot)}
        if slot.visible:
            hand["x"] = slot.palm[0] / W
            hand["y"] = slot.palm[1] / H
        hands.append(hand)

    held = [0.0, 0.0]
    for (_, target), seconds in app.hold.items():
        held[target] = max(held[target], min(1.0, seconds / ATTACK_HOLD))

    winner = game.get_winner()
    if winner is None and game.is_draw():
        winner = "draw"

    return {
        "you": list(game.player),
        "computer": list(game.ai),
        "turn": game.turn,
        "over": winner,
        "hands": hands,
        "held": held,
        "armed": app.armed,
        "split_mode": app.split_mode,
        "split_options": [list(move.new_hands) for move in app.split_options()],
        "your_spots": [[MY_POS[i][0] / W, MY_POS[i][1] / H] for i in (0, 1)],
        "computer_spots": [[AI_POS[i][0] / W, AI_POS[i][1] / H] for i in (0, 1)],
        "last_move": app.last_move,
        "move_number": app.move_number,
        "camera_blocked": inp.dark,
        "paused": app.paused,
    }


# This method reads any keys and menu choices sent from the Godot window.
def keys_from_godot(keys):
    pressed = []
    while True:
        try:
            data, _ = keys.recvfrom(16)
        except BlockingIOError:
            return pressed
        pressed.append(data.decode(errors="ignore").strip().lower())


# This method opens the camera, then keeps running the game and sending it to Godot
# until you quit.
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--camera", type=int, default=1, help="camera number")
    parser.add_argument("--no-preview", action="store_true", help="hide the small camera window")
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

    # One connection sends the game to Godot, the other listens for its keys
    to_godot = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    keys = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    keys.bind(("127.0.0.1", KEYS_PORT))
    keys.setblocking(False)

    app = Game3D(inp)
    print("Game is running. Now press Play in Godot and pick a seat.")

    window = "Sticks camera"
    if not args.no_preview:
        cv2.namedWindow(window, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(window, *PREVIEW_SIZE)

    last = time.perf_counter()
    running = True

    while running:
        now = time.perf_counter()
        dt, last = min(0.05, now - last), now

        frame = inp.read()
        if frame is None:
            print("Lost the camera feed.")
            break

        if not app.paused:
            app.update(dt)
        to_godot.sendto(json.dumps(game_message(app, inp)).encode(), GODOT_ADDRESS)

        # Keys and menu choices from Godot
        for key in keys_from_godot(keys):
            if key == "q":
                running = False
            elif key.startswith("seat"):
                app.sit_down(int(key.split()[1]))
            elif key == "pause":
                app.paused = True
            elif key == "resume":
                app.paused = False
            elif key and not app.paused:
                app.on_key(ord(key[0]))

        # Keys from the camera window
        if not args.no_preview:
            cv2.imshow(window, cv2.resize(app.render(frame), PREVIEW_SIZE))
            key = cv2.waitKey(1) & 0xFF
            if key in (27, ord("q"), ord("Q")):
                running = False
            elif key != 255 and not app.paused:
                app.on_key(key)

    inp.close()
    to_godot.close()
    keys.close()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
