"""Rules, scoring and a beginner computer player for PlayGo, without GTK.

A port of the GTK3 PlayGo rules (``gogame.py``): captures, no suicide, ko,
undo, and territory. Points are ``(x, y)`` with ``(0, 0)`` at the top left.
"""

import io
import pickle
import random

BLACK, WHITE = "B", "W"
SIZES = (19, 13, 9)
KOMI = 5.5
PASS = None


def other(color):
    return WHITE if color == BLACK else BLACK


class IllegalMove(ValueError):
    """The message is shown to the player."""


class GoGame:
    def __init__(self, size=19):
        if size not in SIZES:
            raise ValueError("unsupported board size: %r" % (size,))
        self.size = size
        self.clear()

    def clear(self, stones=None, turn=BLACK):
        """An empty board, or a game that starts from a given position."""
        self.setup = dict(stones or {}), turn
        self.stones = dict(self.setup[0])
        self.turn = turn
        self.captured = {BLACK: 0, WHITE: 0}
        self.moves = []
        self._undo = []

    @property
    def over(self):
        """Two passes in a row end the game."""
        return self.moves[-2:] == [PASS, PASS]

    def neighbors(self, point):
        x, y = point
        return [(a, b) for a, b in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))
                if 0 <= a < self.size and 0 <= b < self.size]

    def group(self, point, stones=None):
        """The solidly connected stones at ``point`` and their free points."""
        stones = self.stones if stones is None else stones
        color = stones[point]
        seen, free, todo = {point}, set(), [point]
        while todo:
            for near in self.neighbors(todo.pop()):
                if near not in stones:
                    free.add(near)
                elif stones[near] == color and near not in seen:
                    seen.add(near)
                    todo.append(near)
        return seen, free

    def _after(self, point, color):
        """The board after a move, and the stones it captures."""
        x, y = point
        if not (0 <= x < self.size and 0 <= y < self.size):
            raise IllegalMove("That point is not on the board.")
        if point in self.stones:
            raise IllegalMove("There already is a stone there!")
        stones = dict(self.stones)
        stones[point] = color
        taken = set()
        for near in self.neighbors(point):
            if stones.get(near) == other(color) and near not in taken:
                members, free = self.group(near, stones)
                if not free:
                    taken |= members
        for stone in taken:
            del stones[stone]
        if not taken and not self.group(point, stones)[1]:
            raise IllegalMove("That stone would have no free point next to it.")
        if taken and self._undo and stones == self._undo[-1][0]:
            raise IllegalMove("Ko: play somewhere else first.")
        return stones, taken

    def legal(self, point, color=None):
        try:
            self._after(point, color or self.turn)
        except IllegalMove:
            return False
        return True

    def play(self, point):
        """Play for the side to move; returns the captured stones."""
        if self.over:
            raise IllegalMove("The game is over. Undo or start a new game.")
        stones, taken = self._after(point, self.turn)
        self._undo.append((self.stones, dict(self.captured)))
        self.stones = stones
        self.captured[self.turn] += len(taken)
        self.moves.append(point)
        self.turn = other(self.turn)
        return taken

    def pass_turn(self):
        if self.over:
            raise IllegalMove("The game is over. Undo or start a new game.")
        self._undo.append((self.stones, dict(self.captured)))
        self.moves.append(PASS)
        self.turn = other(self.turn)

    def undo(self):
        if not self._undo:
            return False
        self.stones, self.captured = self._undo.pop()
        self.moves.pop()
        self.turn = other(self.turn)
        return True

    def territory(self):
        """Empty regions that touch stones of one colour only."""
        found = {BLACK: set(), WHITE: set()}
        seen = set()
        for start in ((x, y) for x in range(self.size) for y in range(self.size)):
            if start in self.stones or start in seen:
                continue
            region, borders, todo = {start}, set(), [start]
            while todo:
                for near in self.neighbors(todo.pop()):
                    if near in self.stones:
                        borders.add(self.stones[near])
                    elif near not in region:
                        region.add(near)
                        todo.append(near)
            seen |= region
            if len(borders) == 1:
                found[borders.pop()] |= region
        return found

    def score(self):
        """Territory plus captured stones; White also gets the komi."""
        land = self.territory()
        return {BLACK: len(land[BLACK]) + self.captured[BLACK],
                WHITE: len(land[WHITE]) + self.captured[WHITE] + KOMI}

    # Saved games

    def to_payload(self):
        payload = {"version": 2, "size": self.size,
                   "moves": [list(move) if move is not PASS else None for move in self.moves]}
        stones, turn = self.setup
        if stones or turn != BLACK:
            payload["setup"] = {"turn": turn, **{color: sorted(list(p) for p, c in stones.items() if c == color)
                                                 for color in (BLACK, WHITE)}}
        return payload

    @classmethod
    def replay(cls, size, moves, setup=None):
        game = cls(size)
        if setup is not None:
            stones = {}
            for color in (BLACK, WHITE):
                for x, y in setup[color]:
                    if (x, y) in stones or type(x) is not int or type(y) is not int \
                            or not (0 <= x < size and 0 <= y < size):
                        raise ValueError("not a PlayGo game")
                    stones[(x, y)] = color
            if setup["turn"] not in (BLACK, WHITE):
                raise ValueError("not a PlayGo game")
            game.clear(stones, setup["turn"])
            if any(not game.group(point)[1] for point in stones):
                raise ValueError("not a PlayGo game")
        for move in moves:
            if move is PASS:
                game.pass_turn()
            else:
                x, y = move
                if type(x) is not int or type(y) is not int:
                    raise ValueError("a move is a pair of whole numbers")
                game.play((x, y))
        return game

    @classmethod
    def from_payload(cls, payload):
        if not isinstance(payload, dict):
            raise ValueError("not a PlayGo game")
        if "moves" in payload:
            if payload.get("version") != 2:
                raise ValueError("a newer PlayGo wrote this game")
            if not isinstance(payload["moves"], list):
                raise ValueError("not a PlayGo game")
            try:
                return cls.replay(payload.get("size"), payload["moves"], payload.get("setup"))
            except (KeyError, TypeError) as error:
                raise ValueError("not a PlayGo game") from error
        return cls._from_first_port(payload)

    @classmethod
    def _from_first_port(cls, payload):
        """The first GTK4 version had a 5x5 board and saved only the stones.

        They are put in the middle of the smallest real board. Groups without
        a free point could exist there, because nothing was ever captured; on
        the larger board every group at its edge has room.
        """
        board, turn = payload.get("board"), payload.get("turn", 1)
        if not isinstance(board, list) or len(board) != 25 or turn not in (1, 2):
            raise ValueError("not a PlayGo game")
        if any(value not in (0, 1, 2) for value in board):
            raise ValueError("not a PlayGo game")
        game = cls(9)
        game.stones = {(2 + i % 5, 2 + i // 5): BLACK if value == 1 else WHITE
                       for i, value in enumerate(board) if value}
        for point in list(game.stones):
            if point in game.stones:
                members, free = game.group(point)
                if not free:
                    for stone in members:
                        del game.stones[stone]
        game.clear(game.stones, BLACK if turn == 1 else WHITE)
        return game


class _PlainUnpickler(pickle.Unpickler):
    """GTK3 PlayGo saved a pickled list of points. Allow lists, tuples and numbers, never code."""

    def find_class(self, module, name):
        raise pickle.UnpicklingError("only plain data is allowed")

    def persistent_load(self, pid):
        raise pickle.UnpicklingError("only plain data is allowed")


def load_gtk3_moves(data):
    try:
        moves = _PlainUnpickler(io.BytesIO(data)).load()
    except Exception as error:  # a broken pickle can raise nearly anything
        raise ValueError("not a PlayGo game") from error
    if not isinstance(moves, list):
        raise ValueError("not a PlayGo game")
    for move in moves:
        if not (isinstance(move, tuple) and len(move) == 2):
            raise ValueError("not a PlayGo game")
    return moves


# Computer player

def _own_eye(game, point, color):
    """A point surrounded by our own stones: filling it only hurts us."""
    return all(game.stones.get(near) == color for near in game.neighbors(point))


def choose_move(game, rng=random):
    """A beginner's move: capture, rescue, attack, then build; or a pass.

    It looks one move ahead only.
    """
    color, enemy = game.turn, other(game.turn)
    best, best_value = PASS, 0.0
    groups = {}
    for stone in game.stones:
        if stone not in groups:
            members, free = game.group(stone)
            for member in members:
                groups[member] = (len(members), free)
    last = game.moves[-1] if game.moves else PASS
    middle = (game.size - 1) / 2
    for x in range(game.size):
        for y in range(game.size):
            point = (x, y)
            if point in game.stones or _own_eye(game, point, color):
                continue
            try:
                stones, taken = game._after(point, color)
            except IllegalMove:
                continue
            free = game.group(point, stones)[1]
            value = 12.0 * len(taken)
            if len(free) == 1 and len(taken) < 2:
                value -= 15.0
            near = [n for n in game.neighbors(point) if n in groups]
            for size, liberties in {id(groups[n][1]): groups[n] for n in near
                                    if game.stones[n] == color}.values():
                if len(liberties) == 1 and len(free) > 1:
                    value += 10.0 * size
            for size, liberties in {id(groups[n][1]): groups[n] for n in near
                                    if game.stones[n] == enemy}.values():
                if len(liberties) == 2:
                    value += 3.0 + size
                elif len(liberties) == 3:
                    value += 1.5
            edge = min(x, y, game.size - 1 - x, game.size - 1 - y)
            value += (-2.0, 0.2, 2.0, 1.6)[edge] if edge < 4 else 0.8
            if last is not PASS:
                value += max(0.0, 2.0 - 0.4 * (abs(x - last[0]) + abs(y - last[1])))
            value -= 0.6 * sum(game.stones.get(n) == color for n in game.neighbors(point))
            value -= 0.02 * (abs(x - middle) + abs(y - middle))
            value += rng.random()
            if value > best_value:
                best, best_value = point, value
    if last is PASS and game.moves:
        # The opponent passed: pass too when that wins.
        score = game.score()
        if score[color] > score[enemy]:
            return PASS
    if best is not PASS and best_value < 4.0:
        # Late in the game, do not fill our own land for nothing.
        land = game.territory()
        if len(game.stones) > game.size * game.size // 3 and (best in land[color] or best in land[enemy]):
            return PASS
    return best
