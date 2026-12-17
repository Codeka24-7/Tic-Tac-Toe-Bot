from ds import *
from board_logic import evaluate_board
from user_interaction import TicTacToeGUI
from search import Searcher

gui = TicTacToeGUI()
gs = GameState()

user_piece, start_moves = gui.ask_choice()

for cell in start_moves:     # replay a custom starting position (if any)
    gs.place(cell)

searcher = Searcher()

gui.draw_board(gs.board)

while True:

    mover = gs.turn          # X always moves first; gs.turn tracks whose move it is
    if mover == user_piece:
        cell = gui.get_user_move()
    else:
        cell = searcher.best_move(gs)

    gs.place(cell)

    # draw after EVERY move, so the window always matches gs.board
    gui.draw_board(gs.board)

    board_eval = evaluate_board(gs.board, cell)

    if board_eval != BoardEvaluation.NON_TERMINAL:
        gui.display_result(board_eval, mover)   # the mover just made the final move
        break
