from enum import IntEnum

class Piece(IntEnum):
    O = -1
    EMPTY = 0
    X = 1

class GameState:

    def __init__(self):

        self.board = [Piece.EMPTY]*9
        self.turn = Piece.X
        self.hash = 0

    def place(self, cell):
        """The side to move plays `cell`: updates board, hash and turn together."""
        p = self.turn
        self.board[cell] = p
        self.hash += (1 + (p == Piece.O)) * 3**cell   # the only place this formula lives
        self.turn = Piece(-p)

    def copy(self):
        """An independent copy (the board list is copied, not shared)."""
        new = GameState()
        new.board = self.board.copy()
        new.turn = self.turn
        new.hash = self.hash
        return new


class BoardEvaluation(IntEnum):
    
    WIN = 1
    DRAW = 0
    NON_TERMINAL = 2