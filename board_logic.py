from typing import List
from ds import *

# number of times move_generator has been entered (reset it to 0 before a measurement)
nodes_searched = 0

mem = [None]*(3**9)
# for indexing i am treating the board to be a 9 digit number base 3.
# empty : 0
# X : 1 
# O : 2

# First let me check for wins. 
# Else i will generate a move 
    #  if no moves available then this is a draw position
    #  if moves available, then the evaluation of future position bubbles up

"""
    returns the current Board_state
"""
def evaluate_board(board:List[Piece]):

    def eq3(idx1,idx2,idx3):
        return board[idx1] == board[idx2] and board[idx2] == board[idx3]


    """
    0 1 2
    3 4 5
    6 7 8 

    0 3 6
    1 4 7
    2 5 8

    0 4 8
    2 4 6

    """
    winning_pos = ((0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6))

    for idx1 , idx2, idx3 in winning_pos:
        p = board[idx1]
        if p != Piece.EMPTY and eq3(idx1,idx2,idx3): 
            return Board_state.X_WIN if p == Piece.X else Board_state.O_WIN

    for p in board:
        if p == Piece.EMPTY:
            return Board_state.NON_TERMINAL

    return Board_state.DRAW
    

"""
    plays a move 
    returns the board evaluation after this move
"""
def play_move(board:List[Piece],p:Piece,hash_curr:int):
    best_pos,le = move_generator(board,p,hash_curr)
    
    if best_pos is not None: 
        board[best_pos] = p
        return hash_curr + (1 + (p == Piece.O))*(3**best_pos)
    
    return None

"""
    generates all possible moves from the current position 
    returns the best_result move along with the evaluation of that move
"""
def move_generator(board:List[Piece],p:Piece,hash_curr:int):

    global nodes_searched
    nodes_searched += 1

    if mem[hash_curr] is None:

        best_pos = None
        visited = 0

        # also marking the cells which are not empty
        for i in range(0,9):
            if board[i] != Piece.EMPTY:
                visited |= 1 << i

        if visited == 0x000001FF :
            return None,None


        if(p == Piece.X):

            best_result = float("-inf")

            # Exploring all the possibilities
            for i in range(0,9):
                if not ((visited >> i) & 1) :

                    board_dup = board.copy()
                    
                    board_dup[i] = p
                    visited |= 1 << i
                    hash_dup_board = hash_curr + (3**i)

                    curr_evaluation = evaluate_board(board_dup)
                    leaf_evaluation = None
                    if(curr_evaluation == Board_state.NON_TERMINAL):
                        b,leaf_evaluation = move_generator(board_dup,Piece(-p),hash_dup_board)
                    else:
                        leaf_evaluation = curr_evaluation

                    # Win for X is +1 , so i am taking max of all possibilities
                    if leaf_evaluation > best_result :
                        best_result = leaf_evaluation
                        best_pos = i

            mem[hash_curr] = best_pos, best_result

        else:

            best_result = float("inf")

            # Exploring all the possibilities

            for i in range(0,9):
                if not ((visited >> i) & 1) :

                    board_dup = board.copy()

                    board_dup[i] = p
                    visited |= 1 << i
                    hash_dup_board = hash_curr + 2*(3**i)

                    curr_evaluation = evaluate_board(board_dup)
                    if(curr_evaluation == Board_state.NON_TERMINAL):
                        b,leaf_evaluation = move_generator(board_dup,Piece(-p),hash_dup_board)
                    else:
                        leaf_evaluation = curr_evaluation
                    
                    # Win for O is -1 , so i am taking min of all possibilities
                    if leaf_evaluation < best_result :
                        best_result = leaf_evaluation
                        best_pos = i

            mem[hash_curr] = best_pos, best_result

    return mem[hash_curr]