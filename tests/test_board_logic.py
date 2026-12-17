from functools import lru_cache

import pytest

import board_logic as bl
from ds import Piece, Board_state
from search import Searcher

E, X, O = Piece.EMPTY, Piece.X, Piece.O
LINES = ((0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6))


def make(s):
    """'XO. .X. ..O' -> board list. Spaces are ignored; X, O, . are the cells."""
    return [{"X": X, "O": O, ".": E}[c] for c in s.replace(" ", "")]


def code(board):
    """The board as a base-3 number: empty 0, X 1, O 2 (cell i has weight 3**i). Must match the hash in search.py."""
    return sum({E: 0, X: 1, O: 2}[c] * 3 ** i for i, c in enumerate(board))


def search(board, player, searcher=None):
    """Searcher.move_generator with the hash worked out from the board -> (best_pos, best_score).
    Pass a searcher to reuse its memo; by default every call gets a brand-new one."""
    if searcher is None:
        searcher = Searcher()
    return searcher.move_generator(board, player, code(board))


# ---------------------------------------------------------------- evaluate_board

@pytest.mark.parametrize("line", LINES)
@pytest.mark.parametrize("piece", [X, O])
def test_every_line_wins_for_both_players(line, piece):
    board = [E] * 9
    for i in line:
        board[i] = piece
    assert bl.evaluate_board(board) == Board_state.WIN       # full scan
    assert bl.evaluate_board(board, line[0]) == Board_state.WIN   # last-move check, from each cell of the line
    assert bl.evaluate_board(board, line[2]) == Board_state.WIN


def test_full_board_without_winner_is_a_draw():
    assert bl.evaluate_board(make("XOX XOO OXX")) == Board_state.DRAW
    assert bl.evaluate_board(make("XOX XOO OXX"), 8) == Board_state.DRAW


def test_unfinished_game_is_not_a_draw():
    assert bl.evaluate_board(make("XO. .X. ..O")) == Board_state.NON_TERMINAL
    assert bl.evaluate_board([E] * 9) == Board_state.NON_TERMINAL
    assert bl.evaluate_board(make("XO. .X. ..O"), 4) == Board_state.NON_TERMINAL


def test_win_on_the_last_cell_is_a_win_not_a_draw():
    # board is full, but X completed the 0-4-8 diagonal
    assert bl.evaluate_board(make("XOX OXO OXX")) == Board_state.WIN
    assert bl.evaluate_board(make("XOX OXO OXX"), 8) == Board_state.WIN


def test_result_is_a_board_state_not_a_bool():
    # a bare True/False would compare equal to WIN/DRAW and hide a missing draw / non-terminal check
    assert isinstance(bl.evaluate_board(make("XO. .X. ..O"), 4), Board_state)
    assert isinstance(bl.evaluate_board(make("XOX XOO OXX"), 8), Board_state)


def test_last_move_check_agrees_with_full_scan_everywhere():
    # evaluate_board(board, cell) only looks at the lines through `cell`; it must never disagree with scanning every line
    for board, player in reachable_unfinished_positions():
        for i in range(9):
            if board[i] == E:
                child = board.copy()
                child[i] = player
                assert bl.evaluate_board(child, i) == bl.evaluate_board(child), (child, i)


# ---------------------------------------------------------------- best_move

def test_best_move_takes_the_winning_cell():
    board = make(".XX .OO ...")          # X wins by playing cell 0
    assert Searcher().best_move(board, X, code(board)) == 0


def test_best_move_does_not_change_the_board():
    board = make(".XX .OO ...")
    before = board.copy()
    Searcher().best_move(board, X, code(board))
    assert board == before               # placing the piece is the caller's job


def test_best_move_on_a_full_board_is_none():
    board = make("XOX XOO OXX")
    assert Searcher().best_move(board, X, code(board)) is None


# ---------------------------------------------------------------- move choice

@pytest.mark.parametrize("board, player, cell", [
    (".XX .OO ...", X, 0),    # X completes the top row
    (".OO X.X .X.", O, 0),    # O completes the top row
])
def test_takes_an_immediate_win(board, player, cell):
    # (cell is the lowest empty cell, so it is also the first winning move the search meets)
    # negamax scores from the mover's side, so a win is +1 for either player
    best_pos, best = search(make(board), player)
    assert best_pos == cell
    assert best == Board_state.WIN


@pytest.mark.parametrize("board, player", [
    ("X.. OO. X..", X),     # O threatens 3-4-5; any move except 5 loses at once
    ("O.. XX. O.X", O),     # X threatens 3-4-5; any move except 5 loses at once
])
def test_blocks_an_immediate_loss(board, player):
    best_pos, _ = search(make(board), player)
    assert best_pos == 5


def test_empty_board_is_a_draw_with_best_play():
    _, best = search([E] * 9, X)
    assert best == Board_state.DRAW


# ---------------------------------------------------------------- independent check of the search

@lru_cache(maxsize=None)
def ref_score(board, player):
    """Plain textbook minimax on a tuple board, always scored from X's side
    (+1 X wins, -1 O wins, 0 draw). Deliberately NOT negamax, so it is an independent check."""
    scores = []
    for i in range(9):
        if board[i] == E:
            nb = list(board)
            nb[i] = player
            state = bl.evaluate_board(nb)
            if state == Board_state.WIN:          # the player who just moved completed a line
                scores.append(+1 if player == X else -1)
            elif state == Board_state.DRAW:
                scores.append(0)
            else:
                scores.append(ref_score(tuple(nb), Piece(-player)))
    return max(scores) if player == X else min(scores)


def reachable_unfinished_positions():
    seen, out, stack = set(), [], [((E,) * 9, X)]
    while stack:
        b, p = stack.pop()
        if b in seen:
            continue
        seen.add(b)
        if bl.evaluate_board(list(b)) != Board_state.NON_TERMINAL:
            continue
        out.append((list(b), p))
        for i in range(9):
            if b[i] == E:
                nb = list(b)
                nb[i] = p
                stack.append((tuple(nb), Piece(-p)))
    return out


def test_search_score_matches_reference_minimax_on_every_position():
    # This is the safety net for memoization and alpha-beta: they must not change any score.
    searcher = Searcher()                 # one shared memo, like a real game: stale entries would show up here
    positions = reachable_unfinished_positions()
    assert len(positions) == 4520
    for board, player in positions:
        _, best = search(board, player, searcher)
        # negamax scores from the mover's side, ref_score from X's side: int(player) is +1 for X, -1 for O
        assert int(best) == int(player) * ref_score(tuple(board), player), (board, player)


# ---------------------------------------------------------------- whole engine

def _bot_reply(searcher, board, h, bot):
    """What main.py does on the bot's turn: ask for a cell, place it, update the hash. Returns (hash, cell)."""
    cell = searcher.best_move(board, bot, h)
    board[cell] = bot
    return h + {X: 1, O: 2}[bot] * 3 ** cell, cell


def _human_plays_everything(searcher, board, h, human, bot, results):
    """Human tries every legal move at every turn; the bot answers with best_move."""
    for i in range(9):
        if board[i] != E:
            continue
        b = board.copy()
        b[i] = human
        h1 = h + {X: 1, O: 2}[human] * 3 ** i           # the hash main.py keeps for the user's move
        state = bl.evaluate_board(b, i)
        mover = human
        if state == Board_state.NON_TERMINAL:
            h1, cell = _bot_reply(searcher, b, h1, bot)
            assert h1 == code(b)                        # hash stayed in step with the board
            state = bl.evaluate_board(b, cell)
            mover = bot
        if state == Board_state.NON_TERMINAL:
            _human_plays_everything(searcher, b, h1, human, bot, results)
        elif state == Board_state.WIN:                  # WIN means the player who just moved won
            results.append("human wins" if mover == human else "bot wins")
        else:
            results.append("draw")


def test_bot_never_loses_as_o():
    results = []
    _human_plays_everything(Searcher(), [E] * 9, 0, X, O, results)
    assert results and "human wins" not in results


def test_bot_never_loses_as_x():
    board = [E] * 9
    searcher = Searcher()
    h, _ = _bot_reply(searcher, board, 0, X)             # bot opens
    results = []
    _human_plays_everything(searcher, board, h, O, X, results)
    assert results and "human wins" not in results


# ---------------------------------------------------------------- node counter and memo

def test_node_counter_counts_calls():
    # one empty cell, X to move, the last move gives a draw -> exactly one call, no recursion
    searcher = Searcher()
    best_pos, best = search(make("XOX XOO OX."), X, searcher)
    assert searcher.nodes_searched == 1
    assert (best_pos, best) == (8, Board_state.DRAW)


def test_memo_answers_a_repeated_position_in_one_call():
    searcher = Searcher()
    search([E] * 9, X, searcher)
    first = searcher.nodes_searched
    search([E] * 9, X, searcher)
    assert searcher.nodes_searched == first + 1     # second time: one call, straight from the table


def test_memo_cuts_the_work_from_the_empty_board(capsys):
    searcher = Searcher()
    search([E] * 9, X, searcher)
    with capsys.disabled():
        print(f"\n[nodes searched from the empty board: {searcher.nodes_searched}  (was 294778 before memoization)]")
    assert searcher.nodes_searched < 20_000


def test_two_searchers_do_not_share_state():
    # the reason Searcher is a class: no hidden module-level memo or counter to reset between tests
    a, b = Searcher(), Searcher()
    search([E] * 9, X, a)
    assert a.nodes_searched > 0
    assert b.nodes_searched == 0
    assert all(entry is None for entry in b.mem)
