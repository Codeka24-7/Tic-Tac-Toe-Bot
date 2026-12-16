from enum import IntEnum

class Piece(IntEnum):
    O = -1
    EMPTY = 0
    X = 1

class Player:

    def __init__(self, p):
        
        self.piece = p


class GameState:

    def __init__(self):

        self.board = [Piece.EMPTY]*9
        self.turn = Piece.X
        self.hash = 0

class Board_state(IntEnum):
    X_WIN = 1
    O_WIN = -1
    DRAW = 0
    NON_TERMINAL = 2