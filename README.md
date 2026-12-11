# Sticks

Sticks (also called Chopsticks) is a hand game for two players. Each player starts with one finger up on each hand. On your turn you tap one of the other player's hands with one of yours, and their hand gets your fingers added to it. A hand with five or more fingers is out. You win when both of their hands are out.

I made a version you play with your real hands in front of a webcam. The main version is **Sticks Café**: you sit down at an outdoor cafe table across from someone, and the loser pays for the food.

![Opening screen](images/opening.jpg)

## How it works

- **Python** (`sticks_3d.py`) reads the webcam and uses MediaPipe to track both of your hands and count your fingers. It also runs the game and the computer player.
- It sends the game to **Godot** many times a second over a local connection. Godot draws the cafe, the four hands and the menus.
- Godot sends key presses and menu choices back to Python.

![Playing at Hazel's table](images/playing.jpg)

## Who you can play

| Seat | Level | On the table |
|---|---|---|
| Milo | Beginner | Hot chocolate and cookies |
| Hazel | Intermediate | Banana toast and avocado toast |
| Kona | Expert | Two coffees |

- Milo picks any move at random.
- Hazel looks ahead with alpha-beta search, but about a quarter of the time she makes a random move instead.
- Kona looks four moves ahead and always picks the best move.

When you beat someone, their seat gets a green tint and a check mark.

![Picking a seat](images/seats.jpg)

## How to play

1. Hold both hands up to the camera. Your hands on the table show how many fingers each of your hands has. Hold up the same number (the thumb doesn't count).
2. On your turn, move one hand forward into one of the circles and hold it there to attack that hand.
3. Press **S** to split instead, then press the number of the split you want. A split shares your fingers between your hands in a new way.
4. The game is a draw after 100 turns.

Keys: **S** split, **1-4** pick a split, **N** new game, **Esc** pause.

## Running it

You need Python 3.12, [Godot 4.7](https://godotengine.org) and a webcam.

```
cd sticks
python3 -m venv .venv
source .venv/bin/activate
pip install opencv-python mediapipe numpy
python sticks_3d.py
```

Wait until it says "Game is running", then open the `godot` folder in Godot and press **F5**.

If it uses the wrong camera, try `python sticks_3d.py --camera 0`.

## Other versions

These are the earlier versions I made before the 3D one. They all use the same game rules and computer player.

- `main.py`: Sticks in the Terminal. You type the number of the move you want.
- `ui.py`: the first webcam version, in a window. You raise a hand to pick it, then move it to attack.
- `sticks_camera.py`: the game drawn on top of the camera picture. The 3D version uses its hand tracking.

## Tests

```
python -m unittest test_game.py
```

The tests check the rules (attacks, splits, knockouts, turns, winning and draws) and the computer player (legal moves, taking a winning move, and how often Hazel slips up).

## Files

| File | What it does |
|---|---|
| `game.py` | The rules of Sticks |
| `move.py` | One move: an attack or a split |
| `ai.py` | The computer player |
| `sticks_camera.py` | Hand tracking with the webcam, and the 2D camera version |
| `sticks_3d.py` | Runs the camera and the game, and talks to Godot |
| `godot/cafe.gd` | The cafe scene: the table, the food, the hands and the camera, and going between the menus and the game |
| `godot/arms.gd` | Poses the arms and bends the fingers to show a number |
| `godot/accessories.gd` | Fits Hazel's ring and Kona's watch to their hands |
| `godot/screens.gd` | The menus: opening, How to play, Pick a seat and Pause |
| `godot/hud.gd` | The text while you play: whose turn it is, the score and the hand tracking bar |
| `test_game.py` | Tests for the rules and the computer player |

## Credits

The 3D models are from Sketchfab under CC BY 4.0. They're listed with their authors in `godot/cafe/credits.txt` and `godot/props/credits.txt`. The fonts are Lora and Source Sans 3, under the SIL Open Font License (`godot/fonts`).
