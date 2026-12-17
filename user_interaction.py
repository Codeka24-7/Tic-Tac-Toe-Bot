import time
import tkinter as tk
from ds import *
from board_logic import evaluate_board, LINES

# The GUI is event-driven, but main.py is a simple top-to-bottom loop.
# To keep main.py simple, each public function below BLOCKS until the user has
# done what it asks for (picked a mode, clicked a square, closed the window).

# Crisp (non-blurry) text on scaled Windows displays.
try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

# ---------- palette ----------
BG = "#0d1021"
PANEL = "#161a32"
TILE = "#1e2447"
TILE_HOVER = "#2b3366"
TEXT = "#e8ebff"
MUTED = "#7f87b5"
X_COL, X_GLOW, X_GHOST = "#4cc9f0", "#1a5873", "#2a5470"
O_COL, O_GLOW, O_GHOST = "#ff6b9d", "#6b2745", "#6a3350"
WIN_COL, WIN_GLOW = "#ffd166", "#7a5b14"
FONT = "Segoe UI"

# ---------- layout (filled in by _layout() to fit the screen) ----------
CELL = MARGIN = GAP = PAD = BOARD = BAR = HEIGHT = 0
S = 1.0     # scale factor relative to a 140 px cell


def _layout(cell):
    global CELL, MARGIN, GAP, PAD, BOARD, BAR, HEIGHT, S
    CELL = int(cell)
    S = CELL / 140
    MARGIN = round(20 * S)
    GAP = round(7 * S)
    PAD = round(36 * S)
    BOARD = 3 * CELL + 2 * MARGIN
    BAR = round(110 * S)            # strip under the board for buttons / info
    HEIGHT = BOARD + BAR


def _w(px):
    """Scale a line width / radius with the board size."""
    return max(1, round(px * S))


def _color(p):
    return X_COL if p == Piece.X else O_COL


def _name(p):
    return "X" if p == Piece.X else "O"


# ---------- module state ----------
_root = None
_status = None
_home = None            # canvas: home screen
_editor = None          # canvas: "start from a position" screen
_game = None            # canvas: the game itself
_game_view = None
_editor_view = None
_choice_var = None      # holds "X" or "O" once the user picks a side
_move_var = None        # holds the clicked cell index (0-8)
_setup_moves = []       # cells placed in the position editor, in order
_player = Piece.X
_closed = False


# ---------- small helpers ----------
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


def _tick(dt=0.012):
    """Repaint and pause briefly (used by animations). Exit if the window was closed."""
    if _closed:
        raise SystemExit
    try:
        _root.update()
    except tk.TclError:
        raise SystemExit
    time.sleep(dt)


def _set_status(text, color=TEXT):
    _status.config(text=text, fg=color)


def _round_rect(c, x0, y0, x1, y1, r, **kw):
    pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r,
           x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1,
           x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
    return c.create_polygon(pts, smooth=True, **kw)


def _tile_box(i):
    col, row = i % 3, i // 3
    x0 = MARGIN + col * CELL + GAP
    y0 = MARGIN + row * CELL + GAP
    return x0, y0, x0 + CELL - 2 * GAP, y0 + CELL - 2 * GAP


def _glyph_box(i):
    x0, y0, x1, y1 = _tile_box(i)
    p = PAD - GAP
    return x0 + p, y0 + p, x1 - p, y1 - p


def _cell_at(x, y):
    if x < MARGIN or y < MARGIN:
        return -1
    col, row = (x - MARGIN) // CELL, (y - MARGIN) // CELL
    if not (0 <= col < 3 and 0 <= row < 3):
        return -1
    return int(row * 3 + col)


def _show(canvas):
    for c in (_home, _editor, _game):
        if c is not canvas:
            c.pack_forget()
    canvas.pack(padx=_w(20))


def _hoverable(c, tag, on_click, bg_tag=None, normal=TILE, hover=TILE_HOVER):
    """Make every item with `tag` light up on hover and call `on_click` when clicked."""
    bg_tag = bg_tag or tag + "_bg"

    def enter(_e):
        c.itemconfig(bg_tag, fill=hover)
        c.config(cursor="hand2")

    def leave(_e):
        c.itemconfig(bg_tag, fill=normal)
        c.config(cursor="")

    c.tag_bind(tag, "<Enter>", enter)
    c.tag_bind(tag, "<Leave>", leave)
    c.tag_bind(tag, "<Button-1>", lambda _e: on_click())


def _button(c, x0, y0, x1, y1, text, on_click, fg=TEXT, tag=None, size=12):
    tag = tag or "btn_" + text
    _round_rect(c, x0, y0, x1, y1, (y1 - y0) / 2, fill=TILE, outline="",
                tags=(tag, tag + "_bg"))
    c.create_text((x0 + x1) / 2, (y0 + y1) / 2, text=text, fill=fg,
                  font=(FONT, size, "bold"), tags=(tag,))
    _hoverable(c, tag, on_click)


# ---------- drawing pieces ----------
def _draw_x(c, box, col, glow, width=9, tags=(), animate=False):
    width = _w(width)
    x0, y0, x1, y1 = box
    strokes = [((x0, y0), (x1, y1)), ((x1, y0), (x0, y1))]
    for (a, b) in strokes:
        g = c.create_line(*a, *b, width=width + _w(8), fill=glow, capstyle="round", tags=tags)
        m = c.create_line(*a, *b, width=width, fill=col, capstyle="round", tags=tags)
        if animate:
            steps = 8
            for s in range(1, steps + 1):
                t = s / steps
                ex, ey = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                c.coords(g, *a, ex, ey)
                c.coords(m, *a, ex, ey)
                _tick()


def _draw_o(c, box, col, glow, width=9, tags=(), animate=False):
    width = _w(width)
    x0, y0, x1, y1 = box
    if animate:
        g = c.create_arc(x0, y0, x1, y1, start=90, extent=0, style="arc",
                         width=width + _w(8), outline=glow, tags=tags)
        m = c.create_arc(x0, y0, x1, y1, start=90, extent=0, style="arc",
                         width=width, outline=col, tags=tags)
        steps = 16
        for s in range(1, steps):
            c.itemconfig(g, extent=-360 * s / steps)
            c.itemconfig(m, extent=-360 * s / steps)
            _tick()
        c.delete(g)
        c.delete(m)
    c.create_oval(x0, y0, x1, y1, width=width + _w(8), outline=glow, tags=tags)
    c.create_oval(x0, y0, x1, y1, width=width, outline=col, tags=tags)


def _draw_piece(c, box, p, tags=(), animate=False, width=9):
    if p == Piece.X:
        _draw_x(c, box, X_COL, X_GLOW, width=width, tags=tags, animate=animate)
    elif p == Piece.O:
        _draw_o(c, box, O_COL, O_GLOW, width=width, tags=tags, animate=animate)


# ---------- a clickable 3x3 board on a canvas ----------
class _BoardView:
    """Draws a board on `canvas`; when active, hovering shows a ghost of
    `ghost()` and clicking an empty square calls `on_pick(index)`."""

    def __init__(self, canvas, on_pick, ghost):
        self.c = canvas
        self.on_pick = on_pick
        self.ghost = ghost
        self.board = [Piece.EMPTY] * 9
        self.tiles = []
        self.hover = -1
        self.active = False
        canvas.bind("<Button-1>", self._click, add="+")
        canvas.bind("<Motion>", self._motion, add="+")
        canvas.bind("<Leave>", lambda _e: self.set_hover(-1), add="+")

    def redraw(self, board, animate_new=False):
        old = self.board
        self.board = list(board)
        self.hover = -1
        self.c.delete("board")
        self.c.delete("ghost")
        self.tiles = [_round_rect(self.c, *_tile_box(i), _w(18), fill=TILE,
                                  outline="", tags=("board",)) for i in range(9)]
        new_cells = []
        for i, p in enumerate(self.board):
            if p == Piece.EMPTY:
                continue
            if animate_new and old[i] == Piece.EMPTY:
                new_cells.append(i)
            else:
                _draw_piece(self.c, _glyph_box(i), p, tags=("board",))
        _root.update()
        for i in new_cells:
            _draw_piece(self.c, _glyph_box(i), self.board[i], tags=("board",), animate=True)
        _root.update()

    def set_hover(self, idx):
        if not self.active or idx < 0 or self.board[idx] != Piece.EMPTY:
            idx = -1
        if idx == self.hover:
            return
        if 0 <= self.hover < len(self.tiles):
            self.c.itemconfig(self.tiles[self.hover], fill=TILE)
        self.c.delete("ghost")
        self.hover = idx
        if idx >= 0:
            self.c.itemconfig(self.tiles[idx], fill=TILE_HOVER)
            p = self.ghost()
            col = X_GHOST if p == Piece.X else O_GHOST
            if p == Piece.X:
                _draw_x(self.c, _glyph_box(idx), col, TILE_HOVER, tags=("ghost",))
            else:
                _draw_o(self.c, _glyph_box(idx), col, TILE_HOVER, tags=("ghost",))
        self.c.config(cursor="hand2" if idx >= 0 else "")

    def _motion(self, e):
        self.set_hover(_cell_at(e.x, e.y))

    def _click(self, e):
        idx = _cell_at(e.x, e.y)
        if self.active and idx >= 0 and self.board[idx] == Piece.EMPTY:
            self.set_hover(-1)
            self.on_pick(idx)


# ---------- home screen ----------
def _choose(piece_name):
    _setup_moves.clear()
    _choice_var.set(piece_name)


def _build_home():
    c = _home
    W, H = BOARD, HEIGHT
    c.create_text(W / 2, H * 0.06, text="Choose how to play", fill=TEXT,
                  font=(FONT, 22, "bold"))
    c.create_text(W / 2, H * 0.115, text="X always moves first", fill=MUTED, font=(FONT, 12))

    gap = _w(22)
    top, ch = H * 0.17, H * 0.47
    cw = (W - 2 * MARGIN - gap) / 2
    for k, piece in enumerate((Piece.X, Piece.O)):
        x0 = MARGIN + k * (cw + gap)
        tag = "card_" + _name(piece)
        _round_rect(c, x0, top, x0 + cw, top + ch, _w(26), fill=TILE, outline="",
                    tags=(tag, tag + "_bg"))
        side = min(cw, ch) * 0.48
        cx, cy = x0 + cw / 2, top + ch * 0.42
        _draw_piece(c, (cx - side / 2, cy - side / 2, cx + side / 2, cy + side / 2),
                    piece, tags=(tag,), width=12)
        c.create_text(cx, top + ch * 0.80, text="Play as " + _name(piece),
                      fill=_color(piece), font=(FONT, 17, "bold"), tags=(tag,))
        c.create_text(cx, top + ch * 0.90,
                      text="you move first" if piece == Piece.X else "bot moves first",
                      fill=MUTED, font=(FONT, 11), tags=(tag,))
        _hoverable(c, tag, lambda n=_name(piece): _choose(n))

    # wide card: start from a position
    tag = "card_pos"
    y0 = top + ch + gap
    y1 = H - MARGIN
    _round_rect(c, MARGIN, y0, W - MARGIN, y1, _w(26), fill=TILE, outline="",
                tags=(tag, tag + "_bg"))
    # mini board icon
    ih = (y1 - y0) * 0.62
    ix0, iy0 = MARGIN + (y1 - y0) * 0.22, (y0 + y1) / 2 - ih / 2
    cs = ih / 3
    sample = {0: Piece.X, 4: Piece.O, 8: Piece.X, 2: Piece.O}
    for i in range(9):
        bx, by = ix0 + (i % 3) * cs, iy0 + (i // 3) * cs
        _round_rect(c, bx + 2, by + 2, bx + cs - 2, by + cs - 2, _w(5), fill=PANEL,
                    outline="", tags=(tag,))
        if i in sample:
            p = cs * 0.25
            _draw_piece(c, (bx + p, by + p, bx + cs - p, by + cs - p), sample[i],
                        tags=(tag,), width=3)
    tx = ix0 + ih + _w(26)
    c.create_text(tx, (y0 + y1) / 2 - _w(14), text="Start from a position", anchor="w",
                  fill=TEXT, font=(FONT, 17, "bold"), tags=(tag,))
    c.create_text(tx, (y0 + y1) / 2 + _w(16), anchor="w", fill=MUTED, font=(FONT, 11),
                  text="Place X and O yourself, then play on", tags=(tag,))
    _hoverable(c, tag, _open_editor)


def _open_home():
    _set_status("Welcome!")
    _show(_home)


# ---------- position editor ----------
def _editor_board():
    b = [Piece.EMPTY] * 9
    for k, cell in enumerate(_setup_moves):
        b[cell] = Piece.X if k % 2 == 0 else Piece.O
    return b


def _next_piece():
    return Piece.X if len(_setup_moves) % 2 == 0 else Piece.O


def _editor_status(msg=None, color=None):
    if msg:
        _set_status(msg, color or WIN_COL)
        return
    nxt = _next_piece()
    _set_status(f"Set up the board  ·  next: {_name(nxt)}", _color(nxt))


def _editor_place(idx):
    board = _editor_board()
    board[idx] = _next_piece()
    if evaluate_board(board, idx) != BoardEvaluation.NON_TERMINAL:
        _editor_status("That move would end the game, try another square")
        return
    _setup_moves.append(idx)
    _editor_view.redraw(_editor_board(), animate_new=True)
    _editor_status()
    _editor_view.set_hover(_cell_at(_editor.winfo_pointerx() - _editor.winfo_rootx(),
                                    _editor.winfo_pointery() - _editor.winfo_rooty()))


def _editor_undo():
    if _setup_moves:
        _setup_moves.pop()
        _editor_view.redraw(_editor_board())
    _editor_status()


def _editor_clear():
    _setup_moves.clear()
    _editor_view.redraw(_editor_board())
    _editor_status()


def _build_editor():
    global _editor_view
    c = _editor
    _editor_view = _BoardView(c, _editor_place, _next_piece)

    y0 = BOARD + (BAR - _w(52)) / 2 - _w(10)
    y1 = y0 + _w(52)
    labels = [("Back", _open_home, TEXT, 1.0),
              ("Undo", _editor_undo, TEXT, 1.0),
              ("Clear", _editor_clear, TEXT, 1.0),
              ("Play X", lambda: _choice_var.set("X"), X_COL, 1.25),
              ("Play O", lambda: _choice_var.set("O"), O_COL, 1.25)]
    gap = _w(10)
    unit = (BOARD - 2 * MARGIN - gap * (len(labels) - 1)) / sum(l[3] for l in labels)
    x = MARGIN
    for text, fn, fg, weight in labels:
        w = unit * weight
        _button(c, x, y0, x + w, y1, text, fn, fg=fg, tag="ed_" + text.replace(" ", ""))
        x += w + gap
    c.create_text(BOARD / 2, y1 + _w(22), fill=MUTED, font=(FONT, 10),
                  text="Click squares to place X and O in turn, then pick your side")


def _open_editor():
    _show(_editor)
    _editor_view.active = True
    _editor_view.redraw(_editor_board())
    _editor_status()


# ---------- window ----------
def _init():
    """Create the window the first time any function below is called."""
    global _root, _status, _home, _editor, _game, _game_view, _choice_var, _move_var
    if _closed:
        raise SystemExit
    if _root is not None:
        return

    _root = tk.Tk()
    _root.title("Tic Tac Toe")
    _root.configure(bg=BG)
    _root.resizable(False, False)
    _root.protocol("WM_DELETE_WINDOW", _on_close)

    _choice_var = tk.StringVar(master=_root)
    _move_var = tk.IntVar(master=_root, value=-1)

    tk.Label(_root, text="TIC  TAC  TOE", bg=BG, fg=TEXT,
             font=(FONT, 30, "bold")).pack(pady=(18, 0))
    tk.Label(_root, text="you vs. the search engine", bg=BG, fg=MUTED,
             font=(FONT, 11)).pack()
    _status = tk.Label(_root, text="", bg=PANEL, fg=TEXT, font=(FONT, 14, "bold"),
                       padx=28, pady=8)
    _status.pack(pady=(12, 10))

    # size the board to fit the screen (header + title bar + taskbar must fit too)
    _root.update_idletasks()
    header = _root.winfo_reqheight()
    sw, sh = _root.winfo_screenwidth(), _root.winfo_screenheight()
    avail_h = sh - header - _w(130) - 40
    cell = min(240, avail_h / (3 + 150 / 140), (sw - 120) / 3.4)
    _layout(max(110, cell))

    _home = tk.Canvas(_root, width=BOARD, height=HEIGHT, bg=BG, highlightthickness=0)
    _editor = tk.Canvas(_root, width=BOARD, height=HEIGHT, bg=BG, highlightthickness=0)
    _game = tk.Canvas(_root, width=BOARD, height=HEIGHT, bg=BG, highlightthickness=0)
    _game_view = _BoardView(_game, _move_var.set, lambda: _player)
    _build_home()
    _build_editor()

    _home.pack(padx=_w(20))
    tk.Frame(_root, height=_w(14), bg=BG).pack(side="bottom")

    # centre the window; set only the position so the window keeps its natural size
    _root.update_idletasks()
    w, h = _root.winfo_reqwidth(), _root.winfo_reqheight()
    x = max(0, (sw - w) // 2)
    y = max(0, (sh - h) // 2 - 30)
    _root.geometry(f"+{x}+{y}")


def _draw_game_bar(note=None):
    c = _game
    c.delete("bar")
    y = BOARD + BAR * 0.38
    bot = Piece(-_player)
    c.create_text(BOARD / 2 - _w(70), y, text="You", fill=MUTED, font=(FONT, 13),
                  anchor="e", tags=("bar",))
    c.create_text(BOARD / 2 - _w(60), y, text=_name(_player), fill=_color(_player),
                  font=(FONT, 18, "bold"), anchor="w", tags=("bar",))
    c.create_text(BOARD / 2, y, text="vs", fill=MUTED, font=(FONT, 12), tags=("bar",))
    c.create_text(BOARD / 2 + _w(60), y, text=_name(bot), fill=_color(bot),
                  font=(FONT, 18, "bold"), anchor="e", tags=("bar",))
    c.create_text(BOARD / 2 + _w(70), y, text="Bot", fill=MUTED, font=(FONT, 13),
                  anchor="w", tags=("bar",))
    if note:
        c.create_text(BOARD / 2, BOARD + BAR * 0.72, text=note, fill=MUTED,
                      font=(FONT, 11), tags=("bar",))


# ---------- public API ----------
def ask_choice():
    """Show the home screen. Returns (user_piece, start_moves): start_moves is the list
    of cells placed in the position editor, in order (empty for a normal game).
    Replay them with GameState.place to reach the starting position."""
    global _player
    _init()
    _open_home()
    _wait(_choice_var)
    _editor_view.active = False
    _player = Piece.X if _choice_var.get() == "X" else Piece.O
    moves = list(_setup_moves)
    _game_view.board = _editor_board()      # so draw_board doesn't re-animate these
    _show(_game)
    _draw_game_bar()
    return _player, moves


def draw_board(board):
    _init()
    _game_view.redraw(board, animate_new=True)


def get_user_move():
    """Wait for the user to click an empty square. Returns its index (0-8)."""
    _init()
    _set_status("Your move", _color(_player))
    _game_view.active = True
    _wait(_move_var)
    _game_view.active = False
    _game_view.set_hover(-1)
    _set_status("Bot is thinking...", MUTED)
    return _move_var.get()


def display_result(result: BoardEvaluation, last_mover: Piece):
    """Show the final result. BoardEvaluation.WIN does not say who won, so `last_mover`
    (the piece that made the final move) is the winner when `result` is WIN."""
    _init()
    match result:
        case BoardEvaluation.WIN:
            msg = "You win!" if last_mover == _player else "Bot wins!"
            msg = f"{_name(last_mover)} wins  ·  {msg}"
            color = WIN_COL
            for line in LINES:
                if all(_game_view.board[i] == last_mover for i in line):
                    _highlight_line(line[0], line[2])
                    break
        case BoardEvaluation.DRAW:
            msg, color = "It's a draw!", MUTED
        case _:
            return
    _set_status(msg, color)
    _draw_game_bar("close the window to exit")
    _root.mainloop()    # keep the window open until the user closes it


def _highlight_line(a, c):
    """Animate a golden strike-through across the winning three squares."""
    x0, y0, x1, y1 = _tile_box(a)
    ax, ay = (x0 + x1) / 2, (y0 + y1) / 2
    x0, y0, x1, y1 = _tile_box(c)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    g = _game.create_line(ax, ay, ax, ay, width=_w(22), fill=WIN_GLOW, capstyle="round",
                          tags=("board",))
    m = _game.create_line(ax, ay, ax, ay, width=_w(9), fill=WIN_COL, capstyle="round",
                          tags=("board",))
    steps = 14
    for s in range(1, steps + 1):
        t = s / steps
        _game.coords(g, ax, ay, ax + (cx - ax) * t, ay + (cy - ay) * t)
        _game.coords(m, ax, ay, ax + (cx - ax) * t, ay + (cy - ay) * t)
        _tick()
