"""Reversi's rules and a computer player, without GTK.

The rules are those of the GTK3 Reversi (``reversi.py``, Copyright (C) 2007
David Lee Ludwig, GPLv2 or later): player 1 starts, and a player who cannot
move waits while the other goes on. The GTK3 version is for two people only;
the computer player here is new.
"""

import random

SIZE = 8
STEPS = ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))
# What a square is worth to the computer: corners are safe, squares beside them give them away.
WORTH = (
    (100, -20, 10, 5, 5, 10, -20, 100),
    (-20, -50, -2, -2, -2, -2, -50, -20),
    (10, -2, 1, 1, 1, 1, -2, 10),
    (5, -2, 1, 0, 0, 1, -2, 5),
    (5, -2, 1, 0, 0, 1, -2, 5),
    (10, -2, 1, 1, 1, 1, -2, 10),
    (-20, -50, -2, -2, -2, -2, -50, -20),
    (100, -20, 10, 5, 5, 10, -20, 100),
)
FULL_SEARCH = 6     # with this many empty squares left the computer counts every ending
WIN = 100000


def flips(board, player, x, y):
    """The pieces a move turns over; empty when it is not allowed."""
    if board[y][x]:
        return []
    found = []
    for dx, dy in STEPS:
        line, xx, yy = [], x + dx, y + dy
        while 0 <= xx < SIZE and 0 <= yy < SIZE and board[yy][xx] == 3 - player:
            line.append((xx, yy))
            xx += dx
            yy += dy
        if line and 0 <= xx < SIZE and 0 <= yy < SIZE and board[yy][xx] == player:
            found += line
    return found


def moves(board, player):
    """Every allowed move with the pieces it turns over."""
    found = {}
    for y in range(SIZE):
        for x in range(SIZE):
            turned = flips(board, player, x, y)
            if turned:
                found[x, y] = turned
    return found


def count(board, player):
    return sum(row.count(player) for row in board)


class Reversi:
    def __init__(self):
        self.new_game()

    def new_game(self):
        self.board = [[0] * SIZE for _ in range(SIZE)]
        self.board[3][4] = self.board[4][3] = 1
        self.board[3][3] = self.board[4][4] = 2
        self.player = 1
        self.over = False

    def moves(self):
        return {} if self.over else moves(self.board, self.player)

    def count(self, player):
        return count(self.board, player)

    @property
    def winner(self):
        """None for a draw; only useful once the game is over."""
        one, two = self.count(1), self.count(2)
        return None if one == two else 1 if one > two else 2

    def play(self, x, y):
        """Put a piece down; returns the pieces it turned over."""
        turned = self.moves().get((x, y))
        if not turned:
            raise ValueError("a piece must turn over at least one other")
        self.board = _after(self.board, self.player, (x, y), turned)
        self.player = 3 - self.player
        self._settle()
        return turned

    def _settle(self):
        """A player without a move waits; when neither has one, the game is over."""
        self.over = False
        if not moves(self.board, self.player):
            self.player = 3 - self.player
            self.over = not moves(self.board, self.player)

    # Saved games

    def to_payload(self):
        return {"version": 2, "board": self.board, "player": self.player}

    @classmethod
    def from_payload(cls, payload):
        """Open our own games and those of the first GTK4 version; refuse anything else."""
        if not isinstance(payload, dict) or payload.get("version", 1) not in (1, 2):
            raise ValueError("not a Reversi game, or one from a newer version")
        board, player = payload.get("board"), payload.get("player")
        if not (isinstance(board, list) and len(board) == SIZE
                and all(isinstance(row, list) and len(row) == SIZE
                        and all(type(n) is int and n in (0, 1, 2) for n in row) for row in board)
                and all(board[y][x] for y in (3, 4) for x in (3, 4))    # filled from the start
                and type(player) is int and player in (1, 2)):
            raise ValueError("not a Reversi game")
        game = cls()
        game.board, game.player = [list(row) for row in board], player
        if not moves(game.board, player):
            waiting = 3 - player
            game.over = not moves(game.board, waiting)
            game.player = player if game.over else waiting
        return game


# The computer player

def _after(board, player, move, turned):
    board = [list(row) for row in board]
    for x, y in [move] + turned:
        board[y][x] = player
    return board


def _value(board, player):
    """How good the board looks: the squares held, and room to move."""
    total = 0
    for row, worths in zip(board, WORTH):
        for piece, worth in zip(row, worths):
            if piece:
                total += worth if piece == player else -worth
    return total + 5 * (len(moves(board, player)) - len(moves(board, 3 - player)))


def _search(board, player, depth, low, high):
    """The best value the player can reach (negamax with alpha-beta)."""
    choices = moves(board, player)
    if not choices:
        if not moves(board, 3 - player):
            lead = count(board, player) - count(board, 3 - player)
            return lead * WIN
        return -_search(board, 3 - player, depth, -high, -low)
    if depth <= 0:
        return _value(board, player)
    for move, turned in choices.items():
        value = -_search(_after(board, player, move, turned), 3 - player, depth - 1, -high, -low)
        low = max(low, value)
        if low >= high:
            break
    return low


def choose_move(game, rng=random):
    """The computer's move: it looks at your reply, and near the end at every ending."""
    choices = list(game.moves().items())
    if not choices:
        raise ValueError("no move to choose")
    rng.shuffle(choices)
    empty = count(game.board, 0)
    depth = empty if empty <= FULL_SEARCH else 1
    best, best_value = None, None
    for move, turned in choices:
        low = -float("inf") if best is None else best_value
        value = -_search(_after(game.board, game.player, move, turned), 3 - game.player,
                         depth, -float("inf"), -low)
        if best is None or value > best_value:
            best, best_value = move, value
    return best
