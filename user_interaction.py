import tkinter as tk
from ds import *

# The GUI is event-driven, but main.py is a simple top-to-bottom loop.
# To keep main.py simple, each function below BLOCKS until the user has
# done what it asks for (picked a piece, clicked a square, closed the window).

CELL = 110          # size of one square in pixels
PAD = 22            # gap between a square's edge and the X / O drawn in it

_root = None
_canvas = None
_status = None
_choice_frame = None
_choice_var = None      # holds "X" or "O" once the user picks
_move_var = None        # holds the clicked cell index (0-8)
_board = [Piece.EMPTY] * 9
_waiting_for_move = False
_closed = False


def _on_close():
    global _closed
    _closed = True
    # wake up anything that is blocked waiting, then close the window
    _choice_var.set("")
    _move_var.set(-1)
    _root.destroy()


def _wait(var):
    """Block until `var` is written to. Exit the program if the window was closed."""
    try:
        _root.wait_variable(var)
    except tk.TclError:
        raise SystemExit
    if _closed:
        raise SystemExit


def _on_click(event):
    if not _waiting_for_move:
        return
    col, row = event.x // CELL, event.y // CELL
    if not (0 <= col < 3 and 0 <= row < 3):
        return
    idx = row * 3 + col
    if _board[idx] == Piece.EMPTY:      # ignore clicks on occupied squares
        _move_var.set(idx)


def _init():
    """Create the window the first time any function below is called."""
    global _root, _canvas, _status, _choice_frame, _choice_var, _move_var
    if _closed:
        raise SystemExit
    if _root is not None:
        return

    _root = tk.Tk()
    _root.title("Tic Tac Toe")
    _root.resizable(False, False)
    _root.protocol("WM_DELETE_WINDOW", _on_close)

    _choice_var = tk.StringVar(master=_root)
    _move_var = tk.IntVar(master=_root, value=-1)

    _status = tk.Label(_root, text="", font=("Arial", 14), pady=8)
    _status.pack()

    _canvas = tk.Canvas(_root, width=3 * CELL, height=3 * CELL,
                        bg="white", highlightthickness=0)
    _canvas.bind("<Button-1>", _on_click)

    # "Choose X or O" screen, shown in the same space as the board
    _choice_frame = tk.Frame(_root, width=3 * CELL, height=3 * CELL)
    _choice_frame.pack_propagate(False)
    tk.Label(_choice_frame, text="Play as:", font=("Arial", 16)).pack(pady=(70, 10))
    buttons = tk.Frame(_choice_frame)
    buttons.pack()
    for piece in ("X", "O"):
        tk.Button(buttons, text=piece, width=5, font=("Arial", 18, "bold"),
                  command=lambda p=piece: _choice_var.set(p)).pack(side="left", padx=10)


# Ask X or O
def ask_choice():
    _init()
    _status.config(text="Choose your piece")
    _choice_frame.pack()
    _wait(_choice_var)
    _choice_frame.pack_forget()
    _canvas.pack()
    return Piece.X if _choice_var.get() == "X" else Piece.O


def draw_board(board):
    global _board
    _init()
    _board = list(board)
    _canvas.delete("all")

    for k in (1, 2):
        _canvas.create_line(k * CELL, 0, k * CELL, 3 * CELL, width=3)
        _canvas.create_line(0, k * CELL, 3 * CELL, k * CELL, width=3)

    for i, p in enumerate(_board):
        x0 = (i % 3) * CELL + PAD
        y0 = (i // 3) * CELL + PAD
        x1 = x0 + CELL - 2 * PAD
        y1 = y0 + CELL - 2 * PAD
        if p == Piece.X:
            _canvas.create_line(x0, y0, x1, y1, width=6, fill="royal blue", capstyle="round")
            _canvas.create_line(x0, y1, x1, y0, width=6, fill="royal blue", capstyle="round")
        elif p == Piece.O:
            _canvas.create_oval(x0, y0, x1, y1, width=6, outline="firebrick")

    _root.update()      # repaint now, even if the bot is about to spend time thinking


def get_user_move():
    """Wait for the user to click an empty square. Returns its index (0-8)."""
    global _waiting_for_move
    _init()
    _status.config(text="Your move")
    _waiting_for_move = True
    _wait(_move_var)
    _waiting_for_move = False
    _status.config(text="Bot is thinking...")
    return _move_var.get()


def display_result(result: BoardEvaluation, last_mover: Piece):
    """Show the final result. BoardEvaluation.WIN does not say who won, so `last_mover`
    (the piece that made the final move) is the winner when `result` is WIN."""
    _init()
    match result:
        case BoardEvaluation.WIN:
            msg = "X wins!" if last_mover == Piece.X else "O wins!"
        case BoardEvaluation.DRAW:
            msg = "It's a draw!"
        case _:
            return
    _status.config(text=msg + "  (close the window to exit)")
    _root.mainloop()    # keep the window open until the user closes it
