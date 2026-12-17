from ds import *
from board_logic import evaluate_board
from user_interaction import *
from search import Searcher

gs = GameState()

user_piece = ask_choice()
bot_piece = Piece(-user_piece)

searcher = Searcher()

draw_board(gs.board)

# X always moves first
user_turn = (user_piece == Piece.X)

while True:

    cell = None
    if user_turn:
        cell = user_move = get_user_move()
        gs.board[user_move] = user_piece
        gs.hash += (1+(user_piece == Piece.O))*(3**user_move)
    else:
        cell = bot_move = searcher.best_move(gs.board, bot_piece, gs.hash)
        gs.board[bot_move] = bot_piece
        gs.hash += (1 + (bot_piece == Piece.O)) * 3**bot_move

    # draw after EVERY move, so the window always matches gs.board
    draw_board(gs.board)

    board_eval = evaluate_board(gs.board,cell)

    if board_eval != Board_state.NON_TERMINAL:
        display_result(board_eval, user_piece if user_turn else bot_piece)   # the mover just made the final move
        break

    user_turn = not user_turn
