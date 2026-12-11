# A move in Sticks.

from dataclasses import dataclass

@dataclass(frozen=True)
# Represents a move. An attack uses source (your hand) and target (their hand),
# each 0 for left or 1 for right. A split uses new_hands, the new (left, right).
class Move:
    move_type: str
    source: int | None = None
    target: int | None = None
    new_hands: tuple[int, int] | None = None

    # This method writes the move out in a readable way, for printing.
    def __repr__(self):
        return (
            f"Move(move_type = '{self.move_type}', "
            f"source = {self.source}, "
            f"target = {self.target}, "
            f"new_hands = {self.new_hands})"
        )