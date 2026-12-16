from ds import *
from board_logic import play_move, evaluate_board
from user_interaction import *

gs = GameState()

user_piece = ask_choice()
bot_piece = Piece(-user_piece)

user = Player(user_piece)
bot = Player(bot_piece)

draw_board(gs.board)

# X always moves first
user_turn = (user_piece == Piece.X)

while True:

    if user_turn:
        user_move = get_user_move()
        gs.board[user_move] = user_piece
        gs.hash += (1+(user_piece == Piece.O))*(3**user_move)
    else:
        gs.hash = play_move(gs.board, bot_piece, gs.hash)

    # draw after EVERY move, so the window always matches gs.board
    draw_board(gs.board)

    board_eval = evaluate_board(gs.board)

    if board_eval != Board_state.NON_TERMINAL:
        display_result(board_eval)
        break

    user_turn = not user_turn
