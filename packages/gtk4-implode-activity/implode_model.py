"""Implode's game state without GTK: levels, moves, undo and redo, saving.

The board and the puzzle generator (``board.py``, ``boardgen.py``) are the
GTK3 version's own files, so a seed makes the same puzzle in both, and saved
games have the same format (``implodegame.py``).
"""

import random

from board import Board
from boardgen import generate_board

LEVELS = (("Easy", (8, 6), 0), ("Medium", (12, 10), 0), ("Hard", (20, 15), 2))
COLORS = 5
FILE_TYPE, FILE_VERSION = "Implode save game", [1, 0]


def _whole(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("not an Implode game")
    return value


class ImplodeGame:
    def __init__(self, level=0, seed=None):
        self.level = level
        self.new_game(seed)

    def new_game(self, seed=None):
        self.seed = random.randint(0, 99999) if seed is None else seed
        self.replay()

    def replay(self):
        """Start the same puzzle again."""
        _name, self.size, self.fragmentation = LEVELS[self.level]
        self.board, self.winning_moves = generate_board(
            seed=self.seed, fragmentation=self.fragmentation, max_colors=COLORS, max_size=self.size)
        self.undo_stack, self.redo_stack = [], []
        self.won = False

    @property
    def stuck(self):
        return not self.board.is_empty() and not self.board.get_all_contiguous()

    def group(self, x, y):
        """The blocks that a click removes: three or more of one colour that touch."""
        cells = self.board.get_contiguous(x, y)
        return cells if len(cells) >= 3 else set()

    def remove(self, x, y):
        cells = self.group(x, y)
        if not cells:
            return 0
        self.redo_stack = []
        self.undo_stack.append((self.board.clone(), min(cells)))
        self.board.clear_pieces(cells)
        self.board.drop_pieces()
        self.board.remove_empty_columns()
        if self.board.is_empty():
            self.won = True
            self.undo_stack = []
        return len(cells)

    def undo(self):
        if not self.undo_stack:
            return False
        board, move = self.undo_stack.pop()
        self.redo_stack.append((self.board, move))
        self.board = board
        return True

    def redo(self):
        if not self.redo_stack:
            return False
        board, move = self.redo_stack.pop()
        self.undo_stack.append((self.board, move))
        self.board = board
        return True

    def solvable_steps(self):
        """How many moves to take back until the rest of the known solution fits."""
        moves = [move for _board, move in self.undo_stack]
        for keep in range(len(moves), -1, -1):
            if moves[:keep] == self.winning_moves[:keep]:
                return len(moves) - keep
        return len(moves)

    # Saved games

    @staticmethod
    def _encode(board, move=None):
        width, height = board.width, board.height
        data = [board.get_value(x, y) for y in range(height) for x in range(width)]
        return [width, height] + data + list(move or ())

    @staticmethod
    def _decode(state, with_move):
        if not isinstance(state, list) or len(state) < 2:
            raise ValueError("not an Implode game")
        width, height = _whole(state[0], 0, 30), _whole(state[1], 0, 30)
        if len(state) != 2 + width * height + (2 if with_move else 0):
            raise ValueError("not an Implode game")
        board = Board()
        for i, value in enumerate(state[2:2 + width * height]):
            if value is not None:
                board.set_value(i % width, i // width, _whole(value, 1, COLORS))
        settled = board.clone()
        settled.drop_pieces()
        settled.remove_empty_columns()
        if settled != board:
            raise ValueError("not an Implode game")
        if not with_move:
            return board
        return board, (_whole(state[-2], 0, 30), _whole(state[-1], 0, 30))

    def to_payload(self):
        return [FILE_TYPE, FILE_VERSION, {
            "difficulty": self.level, "seed": self.seed, "size": list(self.size),
            "fragmentation": self.fragmentation, "board": self._encode(self.board),
            "undo_stack": [self._encode(b, m) for b, m in self.undo_stack],
            "redo_stack": [self._encode(b, m) for b, m in self.redo_stack],
            "win_draw_flag": self.won, "win_color": 0,
            "winning_moves": [list(move) for move in self.winning_moves]}]

    @classmethod
    def from_payload(cls, payload):
        if isinstance(payload, dict) and isinstance(payload.get("blocks"), list) and len(payload["blocks"]) == 9 \
                and all(v is None or type(v) is int for v in payload["blocks"]):
            return cls()    # the first GTK4 version had one fixed set of nine blocks: nothing worth keeping
        if not (isinstance(payload, list) and len(payload) == 3 and payload[0] == FILE_TYPE
                and isinstance(payload[1], list) and isinstance(payload[2], dict)):
            raise ValueError("not an Implode game")
        try:
            if payload[1] > FILE_VERSION:
                raise ValueError("a newer Implode wrote this game")
            data = payload[2]
            game = cls(_whole(data["difficulty"], 0, len(LEVELS) - 1), _whole(data["seed"], 0, 99999))
            if data.get("win_draw_flag"):
                return cls(game.level)     # the GTK3 version starts a new puzzle too
            game.board = cls._decode(data["board"], False)
            game.undo_stack = [cls._decode(state, True) for state in data["undo_stack"]]
            game.redo_stack = [cls._decode(state, True) for state in data["redo_stack"]]
            game.winning_moves = [(_whole(x, 0, 30), _whole(y, 0, 30)) for x, y in data.get("winning_moves", [])]
        except (KeyError, TypeError, IndexError) as error:
            raise ValueError("not an Implode game") from error
        return game
