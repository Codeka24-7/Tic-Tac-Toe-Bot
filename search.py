from ds import *
from typing import List
from board_logic import evaluate_board

class Searcher:

    def __init__(self):

        # for indexing of mem, i am treating the board to be a 9 digit number base 3.
                # empty : 0
                # X : 1 
                # O : 2
        self.mem = [None]*(3**9)
        
        # number of times move_generator has been entered
        self.nodes_searched = 0


    def move_generator(self,board:List[Piece],p:Piece,hash_curr:int):
        
        """
            Negamax with memo. Returns (best_pos, score) for the side `p` to move:
            +1 forced win, 0 draw, -1 forced loss. (None, None) if the board is full.
        """
    
        self.nodes_searched += 1
    
        if self.mem[hash_curr] is None:

            if Piece.EMPTY not in board: return None, None

            best_pos = None
            best_result = float("-inf")
        
            # Exploring all the possibilities
            for i in range(0,9):
                if board[i] != Piece.EMPTY : continue
    
                board_dup = board.copy()
                
                board_dup[i] = p
                hash_dup_board = hash_curr + (1 + (p == Piece.O)) * (3**i)

                curr_evaluation = evaluate_board(board_dup,i)
                leaf_evaluation = None
                if(curr_evaluation == Board_state.NON_TERMINAL):
                    b,leaf_evaluation = self.move_generator(board_dup,Piece(-p),hash_dup_board)
                    leaf_evaluation = -leaf_evaluation # opponent's score, flipped to my view.
                else:
                    leaf_evaluation = curr_evaluation

                if leaf_evaluation > best_result :
                    best_result = leaf_evaluation
                    best_pos = i
    
            self.mem[hash_curr] = best_pos, best_result
    
        return self.mem[hash_curr]

    def best_move(self, board:List[Piece], p:Piece, h:int):

        cell , _ = self.move_generator(board, p, h)
        return cell