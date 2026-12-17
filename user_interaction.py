import time
import tkinter as tk
from ds import *
from board_logic import evaluate_board, LINES

# The GUI is event-driven, but main.py is a simple top-to-bottom loop.
# To keep main.py simple, each public method of TicTacToeGUI BLOCKS until the user
# has done what it asks for (picked a mode, clicked a square, closed the window).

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


# ---------- stateless helpers ----------
def _color(p):
    return X_COL if p == Piece.X else O_COL


def _name(p):
    return "X" if p == Piece.X else "O"


def _round_rect(c, x0, y0, x1, y1, r, **kw):
    pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r,
           x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1,
           x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
    return c.create_polygon(pts, smooth=True, **kw)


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


# ---------- a clickable 3x3 board on a canvas ----------
class _BoardView:
    """Draws a board on `canvas`; when active, hovering shows a ghost of
    `ghost()` and clicking an empty square calls `on_pick(index)`.
    `gui` supplies the layout (tile boxes, scaling) and the drawing helpers."""

    def __init__(self, gui, canvas, on_pick, ghost):
        self.gui = gui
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
        g = self.gui
        old = self.board
        self.board = list(board)
        self.hover = -1
        self.c.delete("board")
        self.c.delete("ghost")
        self.tiles = [_round_rect(self.c, *g._tile_box(i), g._w(18), fill=TILE,
                                  outline="", tags=("board",)) for i in range(9)]
        new_cells = []
        for i, p in enumerate(self.board):
            if p == Piece.EMPTY:
                continue
            if animate_new and old[i] == Piece.EMPTY:
                new_cells.append(i)
            else:
                g._draw_piece(self.c, g._glyph_box(i), p, tags=("board",))
        g.root.update()
        for i in new_cells:
            g._draw_piece(self.c, g._glyph_box(i), self.board[i], tags=("board",), animate=True)
        g.root.update()

    def set_hover(self, idx):
        g = self.gui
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
                g._draw_x(self.c, g._glyph_box(idx), col, TILE_HOVER, tags=("ghost",))
            else:
                g._draw_o(self.c, g._glyph_box(idx), col, TILE_HOVER, tags=("ghost",))
        self.c.config(cursor="hand2" if idx >= 0 else "")

    def _motion(self, e):
        self.set_hover(self.gui._cell_at(e.x, e.y))

    def _click(self, e):
        idx = self.gui._cell_at(e.x, e.y)
        if self.active and idx >= 0 and self.board[idx] == Piece.EMPTY:
            self.set_hover(-1)
            self.on_pick(idx)


# ---------- the window ----------
class TicTacToeGUI:
    """The whole tic-tac-toe window: home screen, position editor and the game board.
    Creating it opens the window. The public methods are ask_choice, draw_board,
    get_user_move and display_result."""

    def __init__(self):
        self.closed = False
        self.scale = 1.0            # board scale factor; _layout() sets the real one
        self.setup_moves = []       # cells placed in the position editor, in order
        self.player = Piece.X       # the piece the user plays

        self.root = tk.Tk()
        self.root.title("Tic Tac Toe")
        self.root.configure(bg=BG)
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.choice_var = tk.StringVar(master=self.root)    # holds "X" or "O" once the user picks a side
        self.move_var = tk.IntVar(master=self.root, value=-1)   # holds the clicked cell index (0-8)

        tk.Label(self.root, text="TIC  TAC  TOE", bg=BG, fg=TEXT,
                 font=(FONT, 30, "bold")).pack(pady=(18, 0))
        tk.Label(self.root, text="you vs. the search engine", bg=BG, fg=MUTED,
                 font=(FONT, 11)).pack()
        self.status = tk.Label(self.root, text="", bg=PANEL, fg=TEXT, font=(FONT, 14, "bold"),
                               padx=28, pady=8)
        self.status.pack(pady=(12, 10))

        # size the board to fit the screen (header + title bar + taskbar must fit too)
        self.root.update_idletasks()
        header = self.root.winfo_reqheight()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        avail_h = sh - header - self._w(130) - 40
        cell = min(240, avail_h / (3 + 150 / 140), (sw - 120) / 3.4)
        self._layout(max(110, cell))

        self.home = tk.Canvas(self.root, width=self.board_px, height=self.height, bg=BG, highlightthickness=0)
        self.editor = tk.Canvas(self.root, width=self.board_px, height=self.height, bg=BG, highlightthickness=0)
        self.game = tk.Canvas(self.root, width=self.board_px, height=self.height, bg=BG, highlightthickness=0)
        self.game_view = _BoardView(self, self.game, self.move_var.set, lambda: self.player)
        self._build_home()
        self._build_editor()

        self.home.pack(padx=self._w(20))
        tk.Frame(self.root, height=self._w(14), bg=BG).pack(side="bottom")

        # centre the window; set only the position so the window keeps its natural size
        self.root.update_idletasks()
        w, h = self.root.winfo_reqwidth(), self.root.winfo_reqheight()
        x = max(0, (sw - w) // 2)
        y = max(0, (sh - h) // 2 - 30)
        self.root.geometry(f"+{x}+{y}")

    # ---------- layout (fitted to the screen once, in __init__) ----------
    def _layout(self, cell):
        self.cell = int(cell)
        self.scale = self.cell / 140                  # scale factor relative to a 140 px cell
        self.margin = round(20 * self.scale)
        self.gap = round(7 * self.scale)
        self.pad = round(36 * self.scale)
        self.board_px = 3 * self.cell + 2 * self.margin
        self.bar = round(110 * self.scale)            # strip under the board for buttons / info
        self.height = self.board_px + self.bar

    def _w(self, px):
        """Scale a line width / radius with the board size."""
        return max(1, round(px * self.scale))

    def _tile_box(self, i):
        col, row = i % 3, i // 3
        x0 = self.margin + col * self.cell + self.gap
        y0 = self.margin + row * self.cell + self.gap
        return x0, y0, x0 + self.cell - 2 * self.gap, y0 + self.cell - 2 * self.gap

    def _glyph_box(self, i):
        x0, y0, x1, y1 = self._tile_box(i)
        p = self.pad - self.gap
        return x0 + p, y0 + p, x1 - p, y1 - p

    def _cell_at(self, x, y):
        if x < self.margin or y < self.margin:
            return -1
        col, row = (x - self.margin) // self.cell, (y - self.margin) // self.cell
        if not (0 <= col < 3 and 0 <= row < 3):
            return -1
        return int(row * 3 + col)

    def _show(self, canvas):
        for c in (self.home, self.editor, self.game):
            if c is not canvas:
                c.pack_forget()
        canvas.pack(padx=self._w(20))

    # ---------- small helpers ----------
    def _on_close(self):
        self.closed = True
        # wake up anything that is blocked waiting, then close the window
        self.choice_var.set("")
        self.move_var.set(-1)
        self.root.destroy()

    def _check_open(self):
        if self.closed:
            raise SystemExit

    def _wait(self, var):
        """Block until `var` is written to. Exit the program if the window was closed."""
        try:
            self.root.wait_variable(var)
        except tk.TclError:
            raise SystemExit
        self._check_open()

    def _tick(self, dt=0.012):
        """Repaint and pause briefly (used by animations). Exit if the window was closed."""
        self._check_open()
        try:
            self.root.update()
        except tk.TclError:
            raise SystemExit
        time.sleep(dt)

    def _set_status(self, text, color=TEXT):
        self.status.config(text=text, fg=color)

    # ---------- drawing pieces ----------
    def _draw_x(self, c, box, col, glow, width=9, tags=(), animate=False):
        width = self._w(width)
        x0, y0, x1, y1 = box
        strokes = [((x0, y0), (x1, y1)), ((x1, y0), (x0, y1))]
        for (a, b) in strokes:
            g = c.create_line(*a, *b, width=width + self._w(8), fill=glow, capstyle="round", tags=tags)
            m = c.create_line(*a, *b, width=width, fill=col, capstyle="round", tags=tags)
            if animate:
                steps = 8
                for s in range(1, steps + 1):
                    t = s / steps
                    ex, ey = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                    c.coords(g, *a, ex, ey)
                    c.coords(m, *a, ex, ey)
                    self._tick()

    def _draw_o(self, c, box, col, glow, width=9, tags=(), animate=False):
        width = self._w(width)
        x0, y0, x1, y1 = box
        if animate:
            g = c.create_arc(x0, y0, x1, y1, start=90, extent=0, style="arc",
                             width=width + self._w(8), outline=glow, tags=tags)
            m = c.create_arc(x0, y0, x1, y1, start=90, extent=0, style="arc",
                             width=width, outline=col, tags=tags)
            steps = 16
            for s in range(1, steps):
                c.itemconfig(g, extent=-360 * s / steps)
                c.itemconfig(m, extent=-360 * s / steps)
                self._tick()
            c.delete(g)
            c.delete(m)
        c.create_oval(x0, y0, x1, y1, width=width + self._w(8), outline=glow, tags=tags)
        c.create_oval(x0, y0, x1, y1, width=width, outline=col, tags=tags)

    def _draw_piece(self, c, box, p, tags=(), animate=False, width=9):
        if p == Piece.X:
            self._draw_x(c, box, X_COL, X_GLOW, width=width, tags=tags, animate=animate)
        elif p == Piece.O:
            self._draw_o(c, box, O_COL, O_GLOW, width=width, tags=tags, animate=animate)

    # ---------- home screen ----------
    def _choose(self, piece_name):
        self.setup_moves.clear()
        self.choice_var.set(piece_name)

    def _build_home(self):
        c = self.home
        W, H = self.board_px, self.height
        margin = self.margin
        c.create_text(W / 2, H * 0.06, text="Choose how to play", fill=TEXT,
                      font=(FONT, 22, "bold"))
        c.create_text(W / 2, H * 0.115, text="X always moves first", fill=MUTED, font=(FONT, 12))

        gap = self._w(22)
        top, ch = H * 0.17, H * 0.47
        cw = (W - 2 * margin - gap) / 2
        for k, piece in enumerate((Piece.X, Piece.O)):
            x0 = margin + k * (cw + gap)
            tag = "card_" + _name(piece)
            _round_rect(c, x0, top, x0 + cw, top + ch, self._w(26), fill=TILE, outline="",
                        tags=(tag, tag + "_bg"))
            side = min(cw, ch) * 0.48
            cx, cy = x0 + cw / 2, top + ch * 0.42
            self._draw_piece(c, (cx - side / 2, cy - side / 2, cx + side / 2, cy + side / 2),
                             piece, tags=(tag,), width=12)
            c.create_text(cx, top + ch * 0.80, text="Play as " + _name(piece),
                          fill=_color(piece), font=(FONT, 17, "bold"), tags=(tag,))
            c.create_text(cx, top + ch * 0.90,
                          text="you move first" if piece == Piece.X else "bot moves first",
                          fill=MUTED, font=(FONT, 11), tags=(tag,))
            _hoverable(c, tag, lambda n=_name(piece): self._choose(n))

        # wide card: start from a position
        tag = "card_pos"
        y0 = top + ch + gap
        y1 = H - margin
        _round_rect(c, margin, y0, W - margin, y1, self._w(26), fill=TILE, outline="",
                    tags=(tag, tag + "_bg"))
        # mini board icon
        ih = (y1 - y0) * 0.62
        ix0, iy0 = margin + (y1 - y0) * 0.22, (y0 + y1) / 2 - ih / 2
        cs = ih / 3
        sample = {0: Piece.X, 4: Piece.O, 8: Piece.X, 2: Piece.O}
        for i in range(9):
            bx, by = ix0 + (i % 3) * cs, iy0 + (i // 3) * cs
            _round_rect(c, bx + 2, by + 2, bx + cs - 2, by + cs - 2, self._w(5), fill=PANEL,
                        outline="", tags=(tag,))
            if i in sample:
                p = cs * 0.25
                self._draw_piece(c, (bx + p, by + p, bx + cs - p, by + cs - p), sample[i],
                                 tags=(tag,), width=3)
        tx = ix0 + ih + self._w(26)
        c.create_text(tx, (y0 + y1) / 2 - self._w(14), text="Start from a position", anchor="w",
                      fill=TEXT, font=(FONT, 17, "bold"), tags=(tag,))
        c.create_text(tx, (y0 + y1) / 2 + self._w(16), anchor="w", fill=MUTED, font=(FONT, 11),
                      text="Place X and O yourself, then play on", tags=(tag,))
        _hoverable(c, tag, self._open_editor)

    def _open_home(self):
        self._set_status("Welcome!")
        self._show(self.home)

    # ---------- position editor ----------
    def _editor_board(self):
        b = [Piece.EMPTY] * 9
        for k, cell in enumerate(self.setup_moves):
            b[cell] = Piece.X if k % 2 == 0 else Piece.O
        return b

    def _next_piece(self):
        return Piece.X if len(self.setup_moves) % 2 == 0 else Piece.O

    def _editor_status(self, msg=None, color=None):
        if msg:
            self._set_status(msg, color or WIN_COL)
            return
        nxt = self._next_piece()
        self._set_status(f"Set up the board  ·  next: {_name(nxt)}", _color(nxt))

    def _editor_place(self, idx):
        board = self._editor_board()
        board[idx] = self._next_piece()
        if evaluate_board(board, idx) != BoardEvaluation.NON_TERMINAL:
            self._editor_status("That move would end the game, try another square")
            return
        self.setup_moves.append(idx)
        self.editor_view.redraw(self._editor_board(), animate_new=True)
        self._editor_status()
        self.editor_view.set_hover(self._cell_at(self.editor.winfo_pointerx() - self.editor.winfo_rootx(),
                                                 self.editor.winfo_pointery() - self.editor.winfo_rooty()))

    def _editor_undo(self):
        if self.setup_moves:
            self.setup_moves.pop()
            self.editor_view.redraw(self._editor_board())
        self._editor_status()

    def _editor_clear(self):
        self.setup_moves.clear()
        self.editor_view.redraw(self._editor_board())
        self._editor_status()

    def _build_editor(self):
        c = self.editor
        self.editor_view = _BoardView(self, c, self._editor_place, self._next_piece)

        y0 = self.board_px + (self.bar - self._w(52)) / 2 - self._w(10)
        y1 = y0 + self._w(52)
        labels = [("Back", self._open_home, TEXT, 1.0),
                  ("Undo", self._editor_undo, TEXT, 1.0),
                  ("Clear", self._editor_clear, TEXT, 1.0),
                  ("Play X", lambda: self.choice_var.set("X"), X_COL, 1.25),
                  ("Play O", lambda: self.choice_var.set("O"), O_COL, 1.25)]
        gap = self._w(10)
        unit = (self.board_px - 2 * self.margin - gap * (len(labels) - 1)) / sum(l[3] for l in labels)
        x = self.margin
        for text, fn, fg, weight in labels:
            w = unit * weight
            _button(c, x, y0, x + w, y1, text, fn, fg=fg, tag="ed_" + text.replace(" ", ""))
            x += w + gap
        c.create_text(self.board_px / 2, y1 + self._w(22), fill=MUTED, font=(FONT, 10),
                      text="Click squares to place X and O in turn, then pick your side")

    def _open_editor(self):
        self._show(self.editor)
        self.editor_view.active = True
        self.editor_view.redraw(self._editor_board())
        self._editor_status()

    # ---------- game screen ----------
    def _draw_game_bar(self, note=None):
        c = self.game
        c.delete("bar")
        W = self.board_px
        y = W + self.bar * 0.38
        bot = Piece(-self.player)
        c.create_text(W / 2 - self._w(70), y, text="You", fill=MUTED, font=(FONT, 13),
                      anchor="e", tags=("bar",))
        c.create_text(W / 2 - self._w(60), y, text=_name(self.player), fill=_color(self.player),
                      font=(FONT, 18, "bold"), anchor="w", tags=("bar",))
        c.create_text(W / 2, y, text="vs", fill=MUTED, font=(FONT, 12), tags=("bar",))
        c.create_text(W / 2 + self._w(60), y, text=_name(bot), fill=_color(bot),
                      font=(FONT, 18, "bold"), anchor="e", tags=("bar",))
        c.create_text(W / 2 + self._w(70), y, text="Bot", fill=MUTED, font=(FONT, 13),
                      anchor="w", tags=("bar",))
        if note:
            c.create_text(W / 2, W + self.bar * 0.72, text=note, fill=MUTED,
                          font=(FONT, 11), tags=("bar",))

    def _highlight_line(self, a, c):
        """Animate a golden strike-through across the winning three squares."""
        x0, y0, x1, y1 = self._tile_box(a)
        ax, ay = (x0 + x1) / 2, (y0 + y1) / 2
        x0, y0, x1, y1 = self._tile_box(c)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        g = self.game.create_line(ax, ay, ax, ay, width=self._w(22), fill=WIN_GLOW, capstyle="round",
                                  tags=("board",))
        m = self.game.create_line(ax, ay, ax, ay, width=self._w(9), fill=WIN_COL, capstyle="round",
                                  tags=("board",))
        steps = 14
        for s in range(1, steps + 1):
            t = s / steps
            self.game.coords(g, ax, ay, ax + (cx - ax) * t, ay + (cy - ay) * t)
            self.game.coords(m, ax, ay, ax + (cx - ax) * t, ay + (cy - ay) * t)
            self._tick()

    # ---------- public API ----------
    def ask_choice(self):
        """Show the home screen. Returns (user_piece, start_moves): start_moves is the list
        of cells placed in the position editor, in order (empty for a normal game).
        Replay them with GameState.place to reach the starting position."""
        self._check_open()
        self._open_home()
        self._wait(self.choice_var)
        self.editor_view.active = False
        self.player = Piece.X if self.choice_var.get() == "X" else Piece.O
        moves = list(self.setup_moves)
        self.game_view.board = self._editor_board()      # so draw_board doesn't re-animate these
        self._show(self.game)
        self._draw_game_bar()
        return self.player, moves

    def draw_board(self, board):
        self._check_open()
        self.game_view.redraw(board, animate_new=True)

    def get_user_move(self):
        """Wait for the user to click an empty square. Returns its index (0-8)."""
        self._check_open()
        self._set_status("Your move", _color(self.player))
        self.game_view.active = True
        self._wait(self.move_var)
        self.game_view.active = False
        self.game_view.set_hover(-1)
        self._set_status("Bot is thinking...", MUTED)
        return self.move_var.get()

    def display_result(self, result: BoardEvaluation, last_mover: Piece):
        """Show the final result. BoardEvaluation.WIN does not say who won, so `last_mover`
        (the piece that made the final move) is the winner when `result` is WIN."""
        self._check_open()
        match result:
            case BoardEvaluation.WIN:
                msg = "You win!" if last_mover == self.player else "Bot wins!"
                msg = f"{_name(last_mover)} wins  ·  {msg}"
                color = WIN_COL
                for line in LINES:
                    if all(self.game_view.board[i] == last_mover for i in line):
                        self._highlight_line(line[0], line[2])
                        break
            case BoardEvaluation.DRAW:
                msg, color = "It's a draw!", MUTED
            case _:
                return
        self._set_status(msg, color)
        self._draw_game_bar("close the window to exit")
        self.root.mainloop()    # keep the window open until the user closes it
