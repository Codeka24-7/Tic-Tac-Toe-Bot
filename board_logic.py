from typing import List
from ds import *

LINES = ((0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6))
LINES_THROUGH = [[ln for ln in LINES if c in ln] for c in range(9)]

def evaluate_board(board:List[Piece],curr_move:int|None = None):
    """Status of the board right after a move: WIN, DRAW or NON_TERMINAL.

    WIN means the player who just moved completed a line, so only call
    this immediately after a move."""

    if curr_move is None:

        for idx1 , idx2, idx3 in LINES:
            p = board[idx1]
            if p != Piece.EMPTY and board[idx1] == board[idx2] and board[idx2] == board[idx3]: 
                return Board_state.WIN

    else:
        
        p = board[curr_move] # the piece just placed
        if any(board[a] == board[b] == board[c] == p
                for a, b, c in LINES_THROUGH[curr_move]):
            return Board_state.WIN


    for p in board:
        if p == Piece.EMPTY:
            return Board_state.NON_TERMINAL

    return Board_state.DRAW