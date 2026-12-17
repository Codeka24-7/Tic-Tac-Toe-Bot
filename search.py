from ds import *
from board_logic import evaluate_board

class Searcher:

    def __init__(self):

        # mem is indexed by GameState.hash: the board read as a 9 digit base 3 number
        # (cell i has weight 3**i; empty = 0, X = 1, O = 2)
        self.mem = [None]*(3**9)
        
        # number of times move_generator has been entered
        self.nodes_searched = 0


    def move_generator(self,state:GameState):
        
        """
            Negamax with memo. Returns (best_pos, score) for the side to move (state.turn):
            +1 forced win, 0 draw, -1 forced loss. (None, None) if the board is full.
        """
    
        self.nodes_searched += 1

        if self.mem[state.hash] is None:

            if Piece.EMPTY not in state.board: return None, None

            best_pos = None
            best_result = float("-inf")
        
            # Exploring all the possibilities
            for i in range(0,9):
                if state.board[i] != Piece.EMPTY : continue
    
                child = state.copy()
                
                child.place(i)

                curr_evaluation = evaluate_board(child.board, i)
                leaf_evaluation = None
                
                if(curr_evaluation == BoardEvaluation.NON_TERMINAL):
                    _, leaf_evaluation = self.move_generator(child)
                    leaf_evaluation = -leaf_evaluation # opponent's score, flipped to my view.
                else:
                    leaf_evaluation = curr_evaluation

                if leaf_evaluation > best_result :
                    best_result = leaf_evaluation
                    best_pos = i
    
            self.mem[state.hash] = best_pos, best_result
    
        return self.mem[state.hash]

    def best_move(self, state:GameState):
        """Best cell for the side to move, or None if the board is full. Does not change `state`."""

        cell, _ = self.move_generator(state)
        return cell
