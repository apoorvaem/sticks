# Tests for the rules of Sticks (game.py) and the computer player (ai.py).
#
#   Run:  python -m unittest test_game.py

import random
import unittest

from game import GameState
from ai import AI
from move import Move


# This method makes a game with set hands, and whose turn it is.
def make_game(player, ai, turn="player"):
    game = GameState()
    game.player = list(player)
    game.ai = list(ai)
    game.turn = turn
    return game


# Represents the tests for starting a game.
class TestStart(unittest.TestCase):

    # This method checks every hand starts with one finger.
    def test_hands_start_at_one(self):
        game = GameState()
        self.assertEqual(game.player, [1, 1])
        self.assertEqual(game.ai, [1, 1])

    # This method checks either player can go first.
    def test_someone_goes_first(self):
        game = GameState()
        self.assertIn(game.turn, ("player", "ai"))

    # This method checks nobody has won at the start.
    def test_no_winner_at_start(self):
        game = GameState()
        self.assertIsNone(game.get_winner())
        self.assertFalse(game.is_draw())


# Represents the tests for attacks.
class TestAttack(unittest.TestCase):

    # This method checks an attack adds your fingers to their hand.
    def test_attack_adds_fingers(self):
        game = make_game([2, 1], [1, 1])
        self.assertTrue(game.apply_move(Move("attack", source=0, target=1)))
        self.assertEqual(game.ai, [1, 3])
        self.assertEqual(game.player, [2, 1])

    # This method checks five fingers knocks a hand out.
    def test_five_knocks_out(self):
        game = make_game([3, 1], [2, 1])
        game.apply_move(Move("attack", source=0, target=0))
        self.assertEqual(game.ai, [0, 1])

    # This method checks more than five fingers knocks a hand out too.
    def test_more_than_five_knocks_out(self):
        game = make_game([4, 1], [4, 1])
        game.apply_move(Move("attack", source=0, target=0))
        self.assertEqual(game.ai, [0, 1])

    # This method checks a hand that is out can't attack.
    def test_out_hand_cant_attack(self):
        game = make_game([0, 1], [1, 1])
        self.assertFalse(game.apply_move(Move("attack", source=0, target=0)))
        self.assertEqual(game.ai, [1, 1])

    # This method checks a hand that is out can't be attacked.
    def test_cant_attack_out_hand(self):
        game = make_game([1, 1], [0, 1])
        self.assertFalse(game.apply_move(Move("attack", source=0, target=0)))

    # This method checks the computer's attacks land on your hands.
    def test_computer_attacks_you(self):
        game = make_game([1, 1], [3, 1], turn="ai")
        game.apply_move(Move("attack", source=0, target=1))
        self.assertEqual(game.player, [1, 4])


# Represents the tests for splits.
class TestSplit(unittest.TestCase):

    # This method checks a split moves your fingers between your hands.
    def test_split_moves_fingers(self):
        game = make_game([3, 1], [1, 1])
        self.assertTrue(game.apply_move(Move("split", new_hands=(2, 2))))
        self.assertEqual(game.player, [2, 2])

    # This method checks a split has to keep the same number of fingers.
    def test_split_keeps_total(self):
        game = make_game([3, 1], [1, 1])
        self.assertFalse(game.apply_move(Move("split", new_hands=(3, 3))))
        self.assertEqual(game.player, [3, 1])

    # This method checks a split has to change something.
    def test_split_must_change(self):
        game = make_game([3, 1], [1, 1])
        self.assertFalse(game.apply_move(Move("split", new_hands=(3, 1))))

    # This method checks a split can bring a hand that is out back in.
    def test_split_brings_hand_back(self):
        game = make_game([0, 4], [1, 1])
        self.assertTrue(game.apply_move(Move("split", new_hands=(2, 2))))
        self.assertEqual(game.player, [2, 2])

    # This method checks no hand can hold five or more fingers after a split.
    def test_split_stays_under_five(self):
        game = make_game([4, 4], [1, 1])
        self.assertFalse(game.apply_move(Move("split", new_hands=(5, 3))))


# Represents the tests for the list of moves you can make.
class TestLegalMoves(unittest.TestCase):

    # This method checks the start of a game has four attacks and two splits.
    def test_moves_at_start(self):
        game = make_game([1, 1], [1, 1])
        moves = game.get_legal_moves()
        attacks = [move for move in moves if move.move_type == "attack"]
        splits = [move.new_hands for move in moves if move.move_type == "split"]
        self.assertEqual(len(attacks), 4)
        self.assertCountEqual(splits, [(0, 2), (2, 0)])

    # This method checks hands that are out are left out of the attacks.
    def test_no_attacks_with_out_hands(self):
        game = make_game([0, 2], [1, 0])
        attacks = [move for move in game.get_legal_moves() if move.move_type == "attack"]
        self.assertEqual(attacks, [Move("attack", source=1, target=0)])

    # This method checks every move in the list can really be made.
    def test_every_listed_move_works(self):
        for player in ([1, 1], [3, 1], [0, 4], [2, 2]):
            for move in make_game(player, [2, 3]).get_legal_moves():
                game = make_game(player, [2, 3])
                self.assertTrue(game.apply_move(move), move)


# Represents the tests for turns, winning and draws.
class TestTurnsAndWinning(unittest.TestCase):

    # This method checks the turn passes over after a move, and the turn count goes up.
    def test_turn_passes(self):
        game = make_game([1, 1], [1, 1])
        game.apply_move(Move("attack", source=0, target=0))
        self.assertEqual(game.turn, "ai")
        self.assertEqual(game.turn_count, 1)

    # This method checks a move that isn't allowed keeps the same turn.
    def test_bad_move_keeps_turn(self):
        game = make_game([0, 1], [1, 1])
        game.apply_move(Move("attack", source=0, target=0))
        self.assertEqual(game.turn, "player")
        self.assertEqual(game.turn_count, 0)

    # This method checks you win when both of the computer's hands are out.
    def test_player_wins(self):
        game = make_game([4, 1], [1, 0])
        game.apply_move(Move("attack", source=0, target=0))
        self.assertEqual(game.get_winner(), "player")

    # This method checks the computer wins when both of your hands are out.
    def test_ai_wins(self):
        game = make_game([0, 0], [1, 1])
        self.assertEqual(game.get_winner(), "ai")

    # This method checks the game is a draw once it runs out of turns.
    def test_draw(self):
        game = make_game([1, 1], [1, 1])
        game.turn_count = game.max_turns
        self.assertTrue(game.is_draw())

    # This method checks working out a move doesn't change the game.
    def test_resulting_state_changes_nothing(self):
        game = make_game([2, 1], [1, 1])
        result = game.get_resulting_state(Move("attack", source=0, target=0))
        self.assertEqual(result, ((2, 1), (3, 1)))
        self.assertEqual(game.ai, [1, 1])
        self.assertEqual(game.turn, "player")

    # This method checks a copy of the game is separate from the game.
    def test_copy_is_separate(self):
        game = make_game([1, 1], [1, 1])
        copy = game.copy()
        copy.apply_move(Move("attack", source=0, target=0))
        self.assertEqual(game.ai, [1, 1])
        self.assertEqual(game.turn, "player")


# Represents the tests for the computer player.
class TestAI(unittest.TestCase):

    # This method checks every level picks a move it is allowed to make.
    def test_every_level_picks_a_legal_move(self):
        for level in (1, 2, 3):
            game = make_game([2, 3], [1, 2], turn="ai")
            move = AI(side="ai", depth=level).choose_move(game)
            self.assertIn(move, game.get_legal_moves())

    # This method checks medium and hard take a move that wins straight away
    # (with medium's slip-ups turned off).
    def test_takes_the_winning_move(self):
        for level in (2, 3):
            ai = AI(side="ai", depth=level)
            ai.slip_chance = 0.0
            game = make_game([0, 1], [4, 1], turn="ai")
            self.assertEqual(ai.choose_move(game), Move("attack", source=0, target=1))

    # This method checks hard never slips up, and always takes a winning move.
    def test_hard_never_slips(self):
        ai = AI(side="ai", depth=3)
        for _ in range(100):
            game = make_game([0, 1], [4, 1], turn="ai")
            self.assertEqual(ai.choose_move(game), Move("attack", source=0, target=1))

    # This method checks medium slips up about a quarter of the time,
    # by missing a winning move.
    def test_medium_slips_sometimes(self):
        random.seed(1)
        ai = AI(side="ai", depth=2)
        winning = Move("attack", source=0, target=1)
        missed = 0
        for _ in range(400):
            game = make_game([0, 1], [4, 1], turn="ai")
            if ai.choose_move(game) != winning:
                missed += 1
        self.assertTrue(40 < missed < 160, missed)

    # This method checks hard doesn't leave a hand where you can knock it out next turn,
    # when it has a safe move instead.
    def test_hard_avoids_losing_a_hand(self):
        game = make_game([4, 0], [1, 1], turn="ai")
        move = AI(side="ai", depth=3).choose_move(game)
        game.apply_move(move)
        for reply in game.get_legal_moves():
            after = game.copy()
            after.apply_move(reply)
            self.assertNotEqual(after.ai, [0, 0])

    # This method checks the computer gives no move when it has none to make.
    def test_no_moves(self):
        game = make_game([1, 1], [0, 0], turn="ai")
        self.assertIsNone(AI(side="ai", depth=2).choose_move(game))

    # This method checks the AI only plays as "player" or "ai".
    def test_bad_side(self):
        with self.assertRaises(ValueError):
            AI(side="someone")

    # This method checks the AI scores a win and a loss the right way round.
    def test_scores_win_and_loss(self):
        ai = AI(side="ai", depth=2)
        self.assertEqual(ai.evaluate_state(make_game([0, 0], [1, 1])), 1000)
        self.assertEqual(ai.evaluate_state(make_game([1, 1], [0, 0])), -1000)


if __name__ == "__main__":
    unittest.main()
