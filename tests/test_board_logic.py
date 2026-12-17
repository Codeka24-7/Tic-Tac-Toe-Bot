from functools import lru_cache

import pytest

import board_logic as bl
from ds import Piece, Board_state

E, X, O = Piece.EMPTY, Piece.X, Piece.O
LINES = ((0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6))


def make(s):
    """'XO. .X. ..O' -> board list. Spaces are ignored; X, O, . are the cells."""
    return [{"X": X, "O": O, ".": E}[c] for c in s.replace(" ", "")]


def code(board):
    """The board as a base-3 number: empty 0, X 1, O 2 (cell i has weight 3**i). Must match board_logic."""
    return sum({E: 0, X: 1, O: 2}[c] * 3 ** i for i, c in enumerate(board))


def search(board, player):
    """move_generator with the hash worked out from the board -> (best_pos, best_score)."""
    return bl.move_generator(board, player, code(board))


@pytest.fixture(autouse=True)
def fresh_memo():
    """Every test starts with an empty memo table and a zeroed counter, so test order never matters."""
    bl.mem = [None] * (3 ** 9)
    bl.nodes_searched = 0


# ---------------------------------------------------------------- evaluate_board

@pytest.mark.parametrize("line", LINES)
@pytest.mark.parametrize("piece, expected", [(X, Board_state.WIN), (O, Board_state.WIN)])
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
    assert bl.evaluate_board(make("XOX OXO OXX")) == Board_state.WIN


# ---------------------------------------------------------------- play_move

def test_play_move_can_use_cell_zero():
    board = make(".XX .OO ...")          # X wins by playing cell 0
    new_hash = bl.play_move(board, X, code(board))
    assert board[0] == X
    assert bl.evaluate_board(board) == Board_state.WIN
    assert new_hash == code(board)       # the returned hash matches the new board


def test_play_move_returns_the_hash_of_the_new_board():
    board = [E] * 9
    h = 0
    for player in (X, O, X, O):
        h = bl.play_move(board, player, h)
        assert h == code(board)


# ---------------------------------------------------------------- move choice

@pytest.mark.parametrize("board, player, cell, expected", [
    (".XX .OO ...", X, 0, Board_state.WIN),    # X completes the top row
    (".OO X.X .X.", O, 0, Board_state.WIN),    # O completes the top row
])
def test_takes_an_immediate_win(board, player, cell, expected):
    # (cell is the lowest empty cell, so it is also the first winning move the search meets)
    best_pos, best = search(make(board), player)
    assert best_pos == cell
    assert best == expected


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
    positions = reachable_unfinished_positions()
    assert len(positions) == 4520
    for board, player in positions:
        _, best = search(board, player)
        # negamax scores from the mover's side, ref_score from X's side: int(player) is +1 for X, -1 for O
        assert int(best) == int(player) * ref_score(tuple(board), player), (board, player)


# ---------------------------------------------------------------- whole engine

def _human_plays_everything(board, h, human, bot, results):
    """Human tries every legal move at every turn; the bot answers with play_move."""
    for i in range(9):
        if board[i] != E:
            continue
        b = board.copy()
        b[i] = human
        h1 = h + {X: 1, O: 2}[human] * 3 ** i          # the hash main.py keeps for the user's move
        state = bl.evaluate_board(b)
        mover = human
        if state == Board_state.NON_TERMINAL:
            h1 = bl.play_move(b, bot, h1)
            assert h1 == code(b)                        # hash stayed in step with the board
            state = bl.evaluate_board(b)
            mover = bot
        if state == Board_state.NON_TERMINAL:
            _human_plays_everything(b, h1, human, bot, results)
        elif state == Board_state.WIN:                  # WIN means the player who just moved won
            results.append("human wins" if mover == human else "bot wins")
        else:
            results.append("draw")


def test_bot_never_loses_as_o():
    results = []
    _human_plays_everything([E] * 9, 0, X, O, results)
    assert results and "human wins" not in results


def test_bot_never_loses_as_x():
    board = [E] * 9
    h = bl.play_move(board, X, 0)        # bot opens
    results = []
    _human_plays_everything(board, h, O, X, results)
    assert results and "human wins" not in results


# ---------------------------------------------------------------- node counter and memo

def test_node_counter_counts_calls():
    # one empty cell, X to move, the last move gives a draw -> exactly one call, no recursion
    best_pos, best = search(make("XOX XOO OX."), X)
    assert bl.nodes_searched == 1
    assert (best_pos, best) == (8, Board_state.DRAW)


def test_memo_answers_a_repeated_position_in_one_call():
    search([E] * 9, X)
    first = bl.nodes_searched
    search([E] * 9, X)
    assert bl.nodes_searched == first + 1     # second time: one call, straight from the table


def test_memo_cuts_the_work_from_the_empty_board(capsys):
    search([E] * 9, X)
    with capsys.disabled():
        print(f"\n[nodes searched from the empty board: {bl.nodes_searched}  (was 294778 before memoization)]")
    assert bl.nodes_searched < 20_000
