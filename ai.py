# The computer player for Sticks.

import random

# Represents the computer player. Easy picks any move at random.
# Medium and hard look ahead a few moves with alpha-beta search and pick the best one.
# Medium also slips up now and then, so it can be beaten.
class AI:

    # This method sets which side the AI plays and how hard it is.
    # depth is the level: 1 easy, 2 medium, 3 hard.
    def __init__(self, side="ai", depth=1):
        if side not in ("player", "ai"):
            raise ValueError("side must be 'player' or 'ai'")

        self.side = side

        # How many moves ahead each level looks, and how often it plays a random move instead
        self.slip_chance = 0.0
        if depth == 1:
            self.difficulty = "easy"
            self.depth = 0
        elif depth == 2:
            self.difficulty = "medium"
            self.depth = 2
            self.slip_chance = 0.25
        else:
            self.difficulty = "hard"
            self.depth = 4

    # This method picks the AI's move. If a few moves score the same, it picks one of them at random.
    def choose_move(self, game):
        moves = game.get_legal_moves()

        if not moves:
            return None

        if self.difficulty == "easy":
            return random.choice(moves)

        if random.random() < self.slip_chance:
            return random.choice(moves)

        best_score = float("-inf")
        best_moves = []

        alpha = float("-inf")
        beta = float("inf")

        for move in moves:
            new_game = game.copy()

            if not new_game.apply_move(move):
                continue

            score = self.alpha_beta(
                new_game,
                self.depth - 1,
                alpha,
                beta
            )

            if score > best_score:
                best_score = score
                best_moves = [move]
            elif score == best_score:
                best_moves.append(move)

            # Skip moves that can't at least tie the best one. One below the best score,
            # so a move that only ties still gets its true score and can be picked too.
            alpha = max(alpha, best_score - 1)

        if not best_moves:
            return None

        return random.choice(best_moves)

    # This method scores a game by looking ahead depth moves, assuming both players play their best.
    # alpha and beta let it skip moves that can't change the answer.
    def alpha_beta(self, game, depth, alpha, beta):
        winner = game.get_winner()

        if winner is not None or depth == 0:
            return self.evaluate_state(game)

        moves = game.get_legal_moves()

        if not moves:
            return self.evaluate_state(game)

        if game.turn == self.side:
            best_score = float("-inf")

            for move in moves:
                new_game = game.copy()

                if not new_game.apply_move(move):
                    continue

                score = self.alpha_beta(
                    new_game,
                    depth - 1,
                    alpha,
                    beta
                )

                best_score = max(
                    best_score,
                    score
                )

                alpha = max(
                    alpha,
                    best_score
                )

                if beta <= alpha:
                    break

            return best_score

        best_score = float("inf")

        for move in moves:
            new_game = game.copy()

            if not new_game.apply_move(move):
                continue

            score = self.alpha_beta(
                new_game,
                depth - 1,
                alpha,
                beta
            )

            best_score = min(
                best_score,
                score
            )

            beta = min(
                beta,
                best_score
            )

            if beta <= alpha:
                break

        return best_score

    # This method scores a game from the AI's side. Higher is better for the AI.
    # It counts fingers, hands still in, hands it could knock out, and hands in danger.
    def evaluate_state(self, game):
        winner = game.get_winner()

        if winner == self.side:
            return 1000

        opponent = "player" if self.side == "ai" else "ai"

        if winner == opponent:
            return -1000

        if self.side == "ai":
            my_hands = game.ai
            other_hands = game.player
        else:
            my_hands = game.player
            other_hands = game.ai

        my_total = my_hands[0] + my_hands[1]
        other_total = other_hands[0] + other_hands[1]

        my_alive = sum(
            1 for hand in my_hands
            if hand > 0
        )

        other_alive = sum(
            1 for hand in other_hands
            if hand > 0
        )

        my_kills = self.count_kill_opportunities(
            my_hands,
            other_hands
        )

        other_kills = self.count_kill_opportunities(
            other_hands,
            my_hands
        )

        my_threats = self.count_threatened_hands(
            other_hands,
            my_hands
        )

        other_threats = self.count_threatened_hands(
            my_hands,
            other_hands
        )

        finger_score = my_total - other_total

        living_hand_score = my_alive - other_alive

        tactical_score = (
            my_kills - other_kills
        ) * 3

        defensive_score = (
            other_threats - my_threats
        ) * 4

        return (
            finger_score
            + living_hand_score
            + tactical_score
            + defensive_score
        )

    # This method counts the attacks that would knock out one of the target's hands.
    def count_kill_opportunities(self, attacker, target):
        count = 0

        for attack_hand in attacker:
            if attack_hand == 0:
                continue

            for target_hand in target:
                if target_hand == 0:
                    continue

                if attack_hand + target_hand >= 5:
                    count += 1

        return count

    # This method counts how many of the target's hands could be knocked out next move.
    def count_threatened_hands(self, attacker, target):
        count = 0

        for target_hand in target:
            if target_hand == 0:
                continue

            for attack_hand in attacker:
                if attack_hand == 0:
                    continue

                if attack_hand + target_hand >= 5:
                    count += 1
                    break

        return count