from functools import lru_cache

import pytest

import board_logic as bl
from ds import Piece, Board_state

E, X, O = Piece.EMPTY, Piece.X, Piece.O
LINES = ((0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6))


def make(s):
    """'XO. .X. ..O' -> board list. Spaces are ignored; X, O, . are the cells."""
    return [{"X": X, "O": O, ".": E}[c] for c in s.replace(" ", "")]


# ---------------------------------------------------------------- evaluate_board

@pytest.mark.parametrize("line", LINES)
@pytest.mark.parametrize("piece, expected", [(X, Board_state.X_WIN), (O, Board_state.O_WIN)])
def test_every_line_wins_for_both_players(line, piece, expected):
    board = [E] * 9
    for i in line:
        board[i] = piece
    assert bl.evaluate_board(board) == expected


def test_full_board_without_winner_is_a_draw():
    assert bl.evaluate_board(make("XOX XOO OXX")) == Board_state.DRAW


def test_unfinished_game_is_not_a_draw():
    assert bl.evaluate_board(make("XO. .X. ..O")) == Board_state.NON_TERMINAL
    assert bl.evaluate_board([E] * 9) == Board_state.NON_TERMINAL


def test_win_on_the_last_cell_is_a_win_not_a_draw():
    # board is full, but X completed the 0-4-8 diagonal
    assert bl.evaluate_board(make("XOX OXO OXX")) == Board_state.X_WIN


# ---------------------------------------------------------------- play_move

def test_play_move_can_use_cell_zero():
    board = make(".XX .OO ...")          # X wins by playing cell 0
    result = bl.play_move(board, X)
    assert board[0] == X
    assert result == Board_state.X_WIN


# ---------------------------------------------------------------- move choice

@pytest.mark.parametrize("board, player, cell, expected", [
    (".XX .OO ...", X, 0, Board_state.X_WIN),    # X completes the top row
    (".OO X.X .X.", O, 0, Board_state.O_WIN),    # O completes the top row
])
def test_takes_an_immediate_win(board, player, cell, expected):
    # (cell is the lowest empty cell, so it is also the first winning move the search meets)
    _, best_pos, best = bl.move_generator(make(board), player)
    assert best_pos == cell
    assert best == expected


@pytest.mark.parametrize("board, player", [
    ("X.. OO. X..", X),     # O threatens 3-4-5; any move except 5 loses at once
    ("O.. XX. O.X", O),     # X threatens 3-4-5; any move except 5 loses at once
])
def test_blocks_an_immediate_loss(board, player):
    _, best_pos, _ = bl.move_generator(make(board), player)
    assert best_pos == 5


def test_empty_board_is_a_draw_with_best_play():
    _, _, best = bl.move_generator([E] * 9, X)
    assert best == Board_state.DRAW


# ---------------------------------------------------------------- independent check of the search

@lru_cache(maxsize=None)
def ref_score(board, player):
    """Plain textbook minimax on a tuple board. Slow but obviously correct."""
    state = bl.evaluate_board(list(board))
    if state != Board_state.NON_TERMINAL:
        return int(state)
    scores = []
    for i in range(9):
        if board[i] == E:
            nb = list(board)
            nb[i] = player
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
    positions = reachable_unfinished_positions()
    assert len(positions) == 4520
    for board, player in positions:
        _, _, best = bl.move_generator(board, player)
        assert int(best) == ref_score(tuple(board), player), (board, player)


# ---------------------------------------------------------------- whole engine

def _human_plays_everything(board, human, bot, results):
    for i in range(9):
        if board[i] != E:
            continue
        b = board.copy()
        b[i] = human
        state = bl.evaluate_board(b)
        if state == Board_state.NON_TERMINAL:
            state = bl.play_move(b, bot)
        if state == Board_state.NON_TERMINAL:
            _human_plays_everything(b, human, bot, results)
        else:
            results.append(state)


def test_bot_never_loses_as_o():
    results = []
    _human_plays_everything([E] * 9, X, O, results)
    assert results and Board_state.X_WIN not in results


def test_bot_never_loses_as_x():
    board = [E] * 9
    bl.play_move(board, X)               # bot opens
    results = []
    _human_plays_everything(board, O, X, results)
    assert results and Board_state.O_WIN not in results


# ---------------------------------------------------------------- node counter

def test_node_counter_counts_calls():
    # one empty cell, X to move, the last move gives a draw -> exactly one call, no recursion
    bl.nodes_searched = 0
    _, _, best = bl.move_generator(make("XOX XOO OX."), X)
    assert bl.nodes_searched == 1
    assert best == Board_state.DRAW


def test_node_counter_report(capsys):
    bl.nodes_searched = 0
    bl.move_generator([E] * 9, X)
    with capsys.disabled():
        print(f"\n[nodes searched from the empty board: {bl.nodes_searched}]")
    assert bl.nodes_searched > 0
