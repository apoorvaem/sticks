# Sticks in a window, with the webcam. This was the first webcam version:
# you can click the hands, or raise a hand, move it to the middle,
# then move it left or right to attack.
#
#   Run:  python ui.py

import tkinter as tk
from PIL import Image, ImageTk
import cv2

from game import GameState
from ai import AI
from vision.hand_tracking import HandTracker
from vision.gesture_recognition import GestureRecognizer

# Colours for the window and the hand buttons
BG = "#1f4d36"
LIVE_BG = "white"
LIVE_FG = "black"
SELECTED_BG = "#1f4d36"
SELECTED_FG = "white"
DEAD_BG = "#1f4d36"
DEAD_FG = "#5f9179"
DEAD_BORDER = "#5f9179"
LINK_FG = "#a9cbb9"
NAV_BG = "#123320"
NAV_BG_HOVER = "#1a4a2e"
NAV_FG = "white"

# The name shown for each difficulty level
DIFFICULTY_NAMES = {
    1: "Easy",
    2: "Medium",
    3: "Hard",
}


# Represents the game window: the hands as buttons, the split button, and the camera view.
class SticksGUI:

    # This method builds the window and starts the camera.
    # The AI moves first if it won the coin toss.
    def __init__(self, root, difficulty):
        self.root = root
        self.game = GameState()
        self.ai = AI(side="ai", depth=difficulty)
        self.difficulty = difficulty

        self.selected_hand = None
        self.ai_thinking = False
        self.camera_active = False
        self.tracker = None
        self.photo = None

        self.recognizer = GestureRecognizer()

        self.root.title("Sticks")
        self.root.geometry("1000x850")
        self.root.configure(bg=BG)
        self.root.resizable(False, False)

        # Menu and Quit buttons in the top right
        self.top_bar = tk.Frame(root, bg=BG)
        self.top_bar.pack(fill="x", padx=20, pady=(16, 0))

        self.quit_button = tk.Button(
            self.top_bar,
            text="Quit",
            font=("Times New Roman", 14),
            fg=NAV_FG,
            bg=NAV_BG,
            activeforeground=NAV_FG,
            activebackground=NAV_BG_HOVER,
            relief="flat",
            bd=0,
            command=self.quit_game
        )
        self.quit_button.pack(side="right")

        self.menu_button = tk.Button(
            self.top_bar,
            text="Menu",
            font=("Times New Roman", 14),
            fg=NAV_FG,
            bg=NAV_BG,
            activeforeground=NAV_FG,
            activebackground=NAV_BG_HOVER,
            relief="flat",
            bd=0,
            command=self.go_to_menu
        )
        self.menu_button.pack(side="right", padx=(0, 14))

        # The title, difficulty, moves left and whose turn it is
        self.title_label = tk.Label(
            root,
            text="Sticks",
            font=("Times New Roman", 30, "bold"),
            fg="white",
            bg=BG
        )
        self.title_label.pack(pady=(10, 2))

        self.difficulty_label = tk.Label(
            root,
            text=f"Difficulty: {DIFFICULTY_NAMES.get(difficulty, '')}",
            font=("Times New Roman", 15, "bold"),
            fg=LINK_FG,
            bg=BG
        )
        self.difficulty_label.pack(pady=(0, 5))

        self.moves_label = tk.Label(
            root,
            text="Moves remaining: 100",
            font=("Times New Roman", 14, "bold"),
            fg=LINK_FG,
            bg=BG
        )
        self.moves_label.pack(pady=(0, 8))

        self.turn_label = tk.Label(
            root,
            text="",
            font=("Times New Roman", 17, "bold"),
            fg="white",
            bg=BG
        )
        self.turn_label.pack(pady=(0, 15))

        self.content_frame = tk.Frame(root, bg=BG)
        self.content_frame.pack(fill="both", expand=True, padx=20)

        # The board on the left: the AI's hands, your hands and the split button
        self.board_frame = tk.Frame(
            self.content_frame,
            bg=BG
        )
        self.board_frame.pack(side="left", padx=(0, 15))

        self.ai_label = tk.Label(
            self.board_frame,
            text="AI",
            font=("Times New Roman", 17, "bold"),
            fg="white",
            bg=BG
        )
        self.ai_label.pack(pady=(0, 12))

        self.ai_hands_frame = tk.Frame(
            self.board_frame,
            bg=BG
        )
        self.ai_hands_frame.pack()

        self.ai_left_button = self.create_hand_button(
            self.ai_hands_frame,
            lambda: self.attack_selected_hand(0)
        )
        self.ai_left_button.grid(row=0, column=0, padx=8)

        self.ai_right_button = self.create_hand_button(
            self.ai_hands_frame,
            lambda: self.attack_selected_hand(1)
        )
        self.ai_right_button.grid(row=0, column=1, padx=8)

        self.player_label = tk.Label(
            self.board_frame,
            text="Player",
            font=("Times New Roman", 17, "bold"),
            fg="white",
            bg=BG
        )
        self.player_label.pack(pady=(35, 12))

        self.player_hands_frame = tk.Frame(
            self.board_frame,
            bg=BG
        )
        self.player_hands_frame.pack()

        self.player_left_button = self.create_hand_button(
            self.player_hands_frame,
            lambda: self.select_player_hand(0)
        )
        self.player_left_button.grid(row=0, column=0, padx=8)

        self.player_right_button = self.create_hand_button(
            self.player_hands_frame,
            lambda: self.select_player_hand(1)
        )
        self.player_right_button.grid(row=0, column=1, padx=8)

        self.split_button = tk.Button(
            self.board_frame,
            text="Split",
            font=("Times New Roman", 13),
            width=16,
            height=2,
            fg="black",
            bg="white",
            activebackground="white",
            relief="flat",
            bd=0,
            command=self.show_split_options
        )
        self.split_button.pack(pady=(30, 10))

        self.message_label = tk.Label(
            self.board_frame,
            text="",
            font=("Times New Roman", 11),
            fg="white",
            bg=BG,
            wraplength=400
        )
        self.message_label.pack(pady=5)

        # The camera view on the right, with what the hand tracking sees
        self.camera_frame = tk.Frame(
            self.content_frame,
            bg=BG
        )
        self.camera_frame.pack(side="right", padx=10)

        self.camera_title = tk.Label(
            self.camera_frame,
            text="HAND TRACKING",
            font=("Times New Roman", 16, "bold"),
            fg="white",
            bg=BG
        )
        self.camera_title.pack(pady=(0, 10))

        self.camera_label = tk.Label(
            self.camera_frame,
            text="Starting camera...",
            font=("Times New Roman", 13),
            fg=LINK_FG,
            bg="#123320",
            width=40,
            height=15
        )
        self.camera_label.pack()

        self.hand_status_label = tk.Label(
            self.camera_frame,
            text="Waiting for hands...",
            font=("Times New Roman", 12, "bold"),
            fg=LINK_FG,
            bg=BG
        )
        self.hand_status_label.pack(pady=12)

        self.expected_label = tk.Label(
            self.camera_frame,
            text="Expected: Left [1] | Right [1]",
            font=("Times New Roman", 11),
            fg="white",
            bg=BG
        )
        self.expected_label.pack(pady=5)

        self.update_display()
        self.start_camera()

        if self.game.turn == "ai":
            self.root.after(700, self.ai_turn)

    # This method makes one hand button.
    def create_hand_button(self, parent, command):
        return tk.Button(
            parent,
            text="",
            font=("Times New Roman", 15),
            width=12,
            height=4,
            fg="black",
            bg="white",
            activebackground="white",
            relief="flat",
            bd=0,
            command=command
        )

    # This method opens the camera and starts reading it.
    def start_camera(self):
        try:
            self.tracker = HandTracker(camera_index=1)

            if not self.tracker.camera.isOpened():
                self.camera_label.config(
                    text="Camera unavailable"
                )
                self.tracker.close()
                self.tracker = None
                return

            self.camera_active = True
            self.update_camera()

        except Exception as error:
            self.camera_label.config(
                text=f"Camera error:\n{error}"
            )

    # This method reads one camera frame, checks your hand gestures, and shows the frame.
    # It runs again every 30 milliseconds.
    def update_camera(self):
        if not self.camera_active or self.tracker is None:
            return

        try:
            frame, counts = self.tracker.get_frame()

            if frame is None or counts is None:
                self.camera_label.config(
                    text="Unable to read camera."
                )
                self.root.after(100, self.update_camera)
                return

            expected = self.game.player

            # On your turn, your gestures can make an attack
            if self.game.turn == "player" and not self.ai_thinking:

                recognition = self.recognizer.update(
                    counts,
                    counts["positions"],
                    expected
                )

                self.hand_status_label.config(
                    text=recognition["message"],
                    fg="#8ee6a7" if recognition["ready"] else LINK_FG
                )

                if recognition["ready"] and recognition["action"]:
                    action = recognition["action"]

                    self.selected_hand = action["source"]

                    self.message_label.config(
                        text="Attack selected by hand gesture!"
                    )

                    self.attack_selected_hand(action["target"])

            else:
                self.recognizer.reset()

                if self.ai_thinking:
                    status = "AI is thinking..."
                elif self.game.get_winner() is not None or self.game.is_draw():
                    status = "Game over."
                else:
                    status = "Waiting for your turn."

                self.hand_status_label.config(
                    text=status,
                    fg=LINK_FG
                )

            expected = self.game.player

            self.expected_label.config(
                text=(
                    f"Expected: Left [{expected[0]}] | "
                    f"Right [{expected[1]}]"
                )
            )

            # Show the camera frame in the window
            frame = cv2.cvtColor(
                frame,
                cv2.COLOR_BGR2RGB
            )

            image = Image.fromarray(frame)
            image = image.resize((380, 285))

            self.photo = ImageTk.PhotoImage(image)

            self.camera_label.config(
                image=self.photo,
                text=""
            )

            self.root.after(30, self.update_camera)

        except Exception as error:
            self.camera_label.config(
                text=f"Camera error:\n{error}"
            )
            self.hand_status_label.config(
                text="Camera tracking stopped.",
                fg="#f2c078"
            )
            self.camera_active = False

    # This method stops reading the camera and closes it.
    def stop_camera(self):
        self.camera_active = False

        if self.tracker is not None:
            self.tracker.close()
            self.tracker = None

    # This method sets how a hand button looks: out, selected, or normal.
    def style_hand_button(self, button, value, selected=False):
        label = "Left" if button in (
            self.ai_left_button,
            self.player_left_button
        ) else "Right"

        if value == 0:
            button.config(
                text=f"{label}\n[out]",
                fg=DEAD_FG,
                bg=DEAD_BG,
                activebackground=DEAD_BG,
                disabledforeground=DEAD_FG,
                highlightbackground=DEAD_BORDER,
                highlightthickness=1,
                state="disabled"
            )
        elif selected:
            button.config(
                text=f"{label}\n[{value}]",
                fg=SELECTED_FG,
                bg=SELECTED_BG,
                activebackground=SELECTED_BG,
                highlightthickness=0
            )
        else:
            button.config(
                text=f"{label}\n[{value}]",
                fg=LIVE_FG,
                bg=LIVE_BG,
                activebackground=LIVE_BG,
                highlightthickness=0
            )

    # This method updates the hands, the moves left, and which buttons can be pressed.
    def update_display(self):
        self.moves_label.config(
            text=f"Moves remaining: {self.game.max_turns - self.game.turn_count}"
        )

        self.style_hand_button(self.ai_left_button, self.game.ai[0])
        self.style_hand_button(self.ai_right_button, self.game.ai[1])

        self.style_hand_button(
            self.player_left_button,
            self.game.player[0],
            self.selected_hand == 0
        )

        self.style_hand_button(
            self.player_right_button,
            self.game.player[1],
            self.selected_hand == 1
        )

        if self.game.turn == "player":
            self.turn_label.config(text="Your turn")

            if self.ai_thinking:
                self.disable_all_buttons()
                return

            self.split_button.config(state="normal")

            for button, value in (
                (self.player_left_button, self.game.player[0]),
                (self.player_right_button, self.game.player[1]),
                (self.ai_left_button, self.game.ai[0]),
                (self.ai_right_button, self.game.ai[1])
            ):
                button.config(
                    state="normal" if value != 0 else "disabled"
                )

            if self.selected_hand is not None:
                self.message_label.config(
                    text="Choose an opponent hand."
                )
            elif not self.message_label.cget("text"):
                self.message_label.config(
                    text="Select a hand."
                )

        else:
            self.turn_label.config(text="AI turn")
            self.disable_all_buttons()

    # This method stops every button from being pressed.
    def disable_all_buttons(self):
        for button in (
            self.player_left_button,
            self.player_right_button,
            self.ai_left_button,
            self.ai_right_button,
            self.split_button
        ):
            button.config(state="disabled")

    # This method picks one of your hands to attack with. Clicking it again unpicks it.
    def select_player_hand(self, hand):
        if self.game.turn != "player" or self.ai_thinking:
            return

        if self.game.player[hand] == 0:
            return

        self.recognizer.reset()

        if self.selected_hand == hand:
            self.selected_hand = None
        else:
            self.selected_hand = hand

        self.update_display()

    # This method attacks one of the AI's hands with the hand you picked.
    def attack_selected_hand(self, target):
        if self.selected_hand is None:
            self.message_label.config(
                text="Select one of your hands first."
            )
            return

        if self.game.turn != "player" or self.ai_thinking:
            return

        move = None

        for legal_move in self.game.get_legal_moves():
            if (
                legal_move.move_type == "attack"
                and legal_move.source == self.selected_hand
                and legal_move.target == target
            ):
                move = legal_move
                break

        if move is None or not self.game.apply_move(move):
            self.message_label.config(
                text="That move is not available."
            )
            return

        self.recognizer.reset()
        self.selected_hand = None
        self.message_label.config(text="")

        self.after_player_move()

    # This method checks for the end of the game after your move, or lets the AI go next.
    def after_player_move(self):
        self.update_display()

        if self.game.get_winner() is not None:
            self.finish_game()
        elif self.game.is_draw():
            self.finish_draw()
        else:
            self.root.after(700, self.ai_turn)

    # This method opens a small window with every split you can make.
    def show_split_options(self):
        if self.game.turn != "player" or self.ai_thinking:
            return

        window = tk.Toplevel(self.root)
        window.title("Split")
        window.geometry("340x380")
        window.configure(bg=BG)
        window.resizable(False, False)

        tk.Label(
            window,
            text="Choose your new hands",
            font=("Times New Roman", 16, "bold"),
            fg="white",
            bg=BG
        ).pack(pady=22)

        for move in self.game.get_legal_moves():
            if move.move_type != "split":
                continue

            left, right = move.new_hands

            tk.Button(
                window,
                text=f"Left [{left}]   Right [{right}]",
                font=("Times New Roman", 13),
                width=24,
                height=2,
                command=lambda move=move: self.make_split(move, window)
            ).pack(pady=6)

    # This method makes the split you picked.
    def make_split(self, move, window):
        if not self.game.apply_move(move):
            return

        window.destroy()
        self.recognizer.reset()
        self.selected_hand = None
        self.message_label.config(text="")
        self.after_player_move()

    # This method makes the AI's move and says what it did.
    def ai_turn(self):
        if self.game.turn != "ai":
            return

        self.recognizer.reset()
        self.ai_thinking = True
        self.update_display()

        move = self.ai.choose_move(self.game)

        if move is None:
            self.ai_thinking = False
            return

        if self.game.apply_move(move):
            if move.move_type == "attack":
                source = "Left" if move.source == 0 else "Right"
                target = "Left" if move.target == 0 else "Right"

                self.message_label.config(
                    text=f"AI attacked your {target} hand with its {source} hand."
                )

            else:
                left, right = move.new_hands

                self.message_label.config(
                    text=f"AI split its hands: Left [{left}], Right [{right}]."
                )

        self.update_display()

        if self.game.get_winner() is not None:
            self.finish_game()
        elif self.game.is_draw():
            self.finish_draw()
        else:
            self.root.after(1200, self.enable_player_turn)

    # This method gives the turn back to you.
    def enable_player_turn(self):
        self.ai_thinking = False
        self.recognizer.reset()
        self.update_display()

    # This method shows who won.
    def finish_game(self):
        winner = self.game.get_winner()

        self.turn_label.config(
            text="You win!" if winner == "player" else "AI wins!"
        )

        self.disable_all_buttons()

    # This method shows that the game ended in a draw.
    def finish_draw(self):
        self.turn_label.config(text="Draw!")
        self.message_label.config(
            text="The 100-turn limit was reached."
        )
        self.disable_all_buttons()

    # This method goes back to the start screen.
    def go_to_menu(self):
        self.stop_camera()

        for widget in self.root.winfo_children():
            widget.destroy()

        build_start_screen(self.root)

    # This method closes the game.
    def quit_game(self):
        self.stop_camera()
        self.root.destroy()


# This method opens a window with the rules.
def show_game_rules(root):
    window = tk.Toplevel(root)
    window.title("Game Rules")
    window.geometry("460x600")
    window.configure(bg=BG)
    window.resizable(False, False)

    tk.Label(
        window,
        text="Game Rules",
        font=("Times New Roman", 20, "bold"),
        fg="white",
        bg=BG
    ).pack(pady=(26, 16))

    rules = [
        "Each player starts with 1 finger up on each hand.",
        "On your turn, choose one of your hands and tap an opponent's hand.",
        "The opponent's hand gains the number of fingers on your attacking hand.",
        "A hand with 5 or more fingers goes out and becomes 0.",
        "Instead of attacking, you can split your fingers between your two hands.",
        "Splits can be even or uneven, but the total number of fingers must stay the same.",
        "A hand that is out can come back through a split.",
        "You lose when both of your hands are out.",
        "The AI follows the same rules.",
        "The game ends in a draw after 100 total turns."
    ]

    for i, rule in enumerate(rules, start=1):
        tk.Label(
            window,
            text=f"{i}. {rule}",
            font=("Times New Roman", 13),
            fg="white",
            bg=BG,
            justify="left",
            wraplength=380
        ).pack(anchor="w", padx=32, pady=5)

    tk.Button(
        window,
        text="Close",
        font=("Times New Roman", 13),
        width=14,
        height=2,
        command=window.destroy
    ).pack(pady=20)


# This method makes the start screen: the title, the difficulty buttons and the rules button.
def build_start_screen(root):
    root.title("Sticks")
    root.geometry("500x500")
    root.configure(bg=BG)
    root.resizable(False, False)

    tk.Label(
        root,
        text="Sticks",
        font=("Times New Roman", 32, "bold"),
        fg="white",
        bg=BG
    ).pack(pady=(80, 20))

    tk.Label(
        root,
        text="Choose difficulty",
        font=("Times New Roman", 15, "bold"),
        fg="white",
        bg=BG
    ).pack(pady=(0, 30))

    # This method clears the start screen and starts a game at a difficulty.
    def start_selected_game(difficulty):
        for widget in root.winfo_children():
            widget.destroy()

        SticksGUI(root, difficulty)

    for difficulty, name in DIFFICULTY_NAMES.items():
        tk.Button(
            root,
            text=name,
            font=("Times New Roman", 13),
            width=16,
            height=2,
            command=lambda d=difficulty: start_selected_game(d)
        ).pack(pady=7)

    tk.Button(
        root,
        text="Game Rules",
        font=("Times New Roman", 13),
        width=16,
        height=2,
        fg=NAV_FG,
        bg=NAV_BG,
        command=lambda: show_game_rules(root)
    ).pack(pady=(28, 0))


# This method opens the window and shows the start screen.
def start_game():
    root = tk.Tk()
    build_start_screen(root)
    root.mainloop()


if __name__ == "__main__":
    start_game()
