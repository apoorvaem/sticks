# The rules of Sticks.

import copy
import random

from move import Move

# Represents one game of Sticks. Each player has two hands, [left, right],
# and each hand holds 0 to 4 fingers. A hand with 0 fingers is out.
class GameState:

    # This method starts a new game: one finger on every hand, and a random player goes first.
    def __init__(self):
        self.player = [1, 1]
        self.ai = [1, 1]

        if random.randint(0, 1) == 0:
            self.turn = "player"
        else:
            self.turn = "ai"

        # The game is a draw after this many turns
        self.turn_count = 0
        self.max_turns = 100

    # This method gives a full copy of the game, so the AI can try moves on it.
    def copy(self):
        return copy.deepcopy(self)

    # This method works out what both players' hands would be after a move,
    # without changing the game. It gives None if the move isn't allowed.
    def get_resulting_state(self, move):
        # An attack adds the attacking hand's fingers to the target hand
        if move.move_type == "attack":
            if move.source not in (0, 1):
                return None

            if move.target not in (0, 1):
                return None

            if self.turn == "player":
                attacker = self.player
                target = self.ai
            else:
                attacker = self.ai
                target = self.player

            if attacker[move.source] == 0:
                return None

            if target[move.target] == 0:
                return None

            new_value = target[move.target] + attacker[move.source]

            # Five or more fingers knocks the hand out
            if new_value >= 5:
                new_value = 0

            if self.turn == "player":
                new_player = list(self.player)
                new_ai = list(self.ai)
                new_ai[move.target] = new_value
            else:
                new_player = list(self.player)
                new_ai = list(self.ai)
                new_player[move.target] = new_value

            return (
                tuple(new_player),
                tuple(new_ai)
            )

        # A split shares your fingers between your two hands in a new way
        if move.move_type == "split":
            if move.new_hands is None:
                return None

            left_num, right_num = move.new_hands

            if left_num < 0 or left_num > 4:
                return None

            if right_num < 0 or right_num > 4:
                return None

            if self.turn == "player":
                hands = self.player
            else:
                hands = self.ai

            if hands[0] + hands[1] != left_num + right_num:
                return None

            if hands == [left_num, right_num]:
                return None

            if self.turn == "player":
                new_player = [left_num, right_num]
                new_ai = list(self.ai)
            else:
                new_player = list(self.player)
                new_ai = [left_num, right_num]

            return (
                tuple(new_player),
                tuple(new_ai)
            )

        return None

    # This method lists every move the player whose turn it is can make.
    def get_legal_moves(self):
        moves = []

        if self.turn == "player":
            attacker = self.player
            target = self.ai
        else:
            attacker = self.ai
            target = self.player

        # Every attack from a hand that is in, onto a hand that is in
        for attack_hand in range(2):
            for target_hand in range(2):
                if attacker[attack_hand] == 0:
                    continue

                if target[target_hand] == 0:
                    continue

                moves.append(
                    Move(
                        "attack",
                        source=attack_hand,
                        target=target_hand
                    )
                )

        # Every split that keeps the same number of fingers and changes something
        total = attacker[0] + attacker[1]

        for left in range(5):
            right = total - left

            if right < 0 or right > 4:
                continue

            if [left, right] == attacker:
                continue

            moves.append(
                Move(
                    "split",
                    new_hands=(left, right)
                )
            )

        return moves

    # This method gives who has won ("player" or "ai"), or None if nobody has yet.
    def get_winner(self):
        if self.player == [0, 0]:
            return "ai"

        if self.ai == [0, 0]:
            return "player"

        return None

    # This method tells whether the game has run out of turns with no winner.
    def is_draw(self):
        return self.turn_count >= self.max_turns and self.get_winner() is None

    # This method hands the turn to the other player.
    def switch_turns(self):
        if self.turn == "player":
            self.turn = "ai"
        else:
            self.turn = "player"

    # This method makes an attack for the player whose turn it is.
    # It gives False if the attack isn't allowed.
    def attack_on_turn(self, attack_hand, target_hand):
        move = Move(
            "attack",
            source=attack_hand,
            target=target_hand
        )

        state = self.get_resulting_state(move)

        if state is None:
            return False

        if self.turn == "player":
            self.ai[target_hand] = state[1][target_hand]
        else:
            self.player[target_hand] = state[0][target_hand]

        self.turn_count += 1
        self.switch_turns()

        return True

    # This method makes a split for the player whose turn it is.
    # It gives False if the split isn't allowed.
    def split(self, left_num, right_num):
        move = Move(
            "split",
            new_hands=(left_num, right_num)
        )

        state = self.get_resulting_state(move)

        if state is None:
            return False

        if self.turn == "player":
            self.player = [left_num, right_num]
        else:
            self.ai = [left_num, right_num]

        self.turn_count += 1
        self.switch_turns()

        return True

    # This method makes any move, attack or split. It gives False if the move isn't allowed.
    def apply_move(self, move):
        if move.move_type == "attack":
            return self.attack_on_turn(
                move.source,
                move.target
            )

        if move.move_type == "split":
            return self.split(
                move.new_hands[0],
                move.new_hands[1]
            )

        return False