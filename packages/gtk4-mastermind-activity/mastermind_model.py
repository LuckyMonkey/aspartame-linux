"""Mastermind's rules, without GTK.

A port of the GTK3 Mastermind (Copyright (C) 2017 Cristian García, LGPLv3 or
later): four levels, ten guesses, and a code that never repeats a colour.
Balls keep that version's numbers; EMPTY is a hole without a ball.
"""

import ast
import random

EMPTY = -1
EASY, MEDIUM, ADVANCED, EXPERT = range(4)
LEVELS = ("Easy", "Medium", "Advanced", "Expert")
COLUMNS = (2, 3, 4, 5)
COLORS = (4, 6, 8, 8)
ROWS = 10
BALLS = ("red", "green", "sky blue", "brown", "purple", "pink", "blue", "yellow")


def score(code, guess):
    """(balls in the right place, right colours in the wrong place)."""
    exact = sum(a == b for a, b in zip(code, guess))
    common = sum(min(code.count(ball), guess.count(ball)) for ball in set(guess))
    return exact, common - exact


class Mastermind:
    def __init__(self, level=MEDIUM, rng=random):
        self.new_game(level, rng)

    def new_game(self, level=None, rng=random):
        self.level = self.level if level is None else level
        self.code = rng.sample(range(self.colors), self.columns)
        self.guesses = []
        self.current = [EMPTY] * self.columns

    @property
    def columns(self):
        return COLUMNS[self.level]

    @property
    def colors(self):
        return COLORS[self.level]

    @property
    def won(self):
        return bool(self.guesses) and self.guesses[-1] == self.code

    @property
    def over(self):
        return self.won or len(self.guesses) == ROWS

    @property
    def ready(self):
        return not self.over and EMPTY not in self.current

    def place(self, column, ball):
        """Put a ball (or EMPTY) in a hole of the row being filled."""
        if self.over or not 0 <= column < self.columns or not EMPTY <= ball < self.colors:
            raise ValueError("no such hole or ball")
        self.current[column] = ball

    def swap(self, one, two):
        row = self.current
        row[one], row[two] = row[two], row[one]

    def check(self):
        """Count the filled row as a guess; returns its score."""
        if not self.ready:
            raise ValueError("fill every hole first")
        guess = self.current
        self.guesses.append(guess)
        self.current = [EMPTY] * self.columns
        return score(self.code, guess)

    # Saved games

    def to_payload(self):
        return {"version": 2, "difficulty": self.level, "code": self.code,
                "guesses": self.guesses, "current": self.current}

    @classmethod
    def _restore(cls, level, code, guesses, current):
        if type(level) is not int or not 0 <= level < len(LEVELS):
            raise ValueError("not a Mastermind game")
        game = cls(level)

        def row(balls, lowest):
            return (isinstance(balls, list) and len(balls) == game.columns
                    and all(type(ball) is int and lowest <= ball < game.colors for ball in balls))

        if not (row(code, 0) and row(current, EMPTY) and isinstance(guesses, list)
                and len(guesses) <= ROWS and all(row(guess, 0) for guess in guesses)
                and code not in guesses[:-1]):
            raise ValueError("not a Mastermind game")
        game.code, game.guesses = list(code), [list(guess) for guess in guesses]
        game.current = [EMPTY] * game.columns if game.over else list(current)
        return game

    @classmethod
    def from_payload(cls, payload):
        """Open our own games and those of the first GTK4 version; refuse anything else."""
        if not isinstance(payload, dict) or payload.get("version", 1) not in (1, 2):
            raise ValueError("not a Mastermind game, or one from a newer version")
        if "version" in payload:
            return cls._restore(payload.get("difficulty"), payload.get("code"),
                                payload.get("guesses"), payload.get("current"))
        rows = [payload.get("secret"), payload.get("current")]
        if not isinstance(payload.get("guesses"), list):
            raise ValueError("not a Mastermind game")
        rows += payload["guesses"]
        if not all(isinstance(row, list) and all(ball in BALLS for ball in row) for row in rows):
            raise ValueError("not a Mastermind game")
        code, current, *guesses = [[BALLS.index(ball) for ball in row] for row in rows]
        current += [EMPTY] * (COLUMNS[ADVANCED] - len(current))
        return cls._restore(ADVANCED, code, guesses, current)

    @classmethod
    def from_gtk3(cls, metadata):
        """Open a game of the GTK3 version, which kept it in the Journal entry's metadata.

        It wrote Python literals (read here without running them) and forgot
        the difficulty, which the length of the code gives back.
        """
        def value(key):
            text = metadata[key]
            text = bytes(text).decode("utf-8") if isinstance(text, (bytes, bytearray)) else str(text)
            return ast.literal_eval(text)

        try:
            level, code, balls = value("level"), value("correct"), value("balls")
            columns = [balls[x] for x in range(len(code))]
            if type(level) is not int or not 0 <= level <= ROWS or any(len(c) != ROWS for c in columns):
                raise ValueError("not a Mastermind game")
            rows = [list(row) for row in zip(*columns)]
            current = rows[level] if level < ROWS else [EMPTY] * len(code)
            return cls._restore(COLUMNS.index(len(code)), code, rows[:level], current)
        except (KeyError, IndexError, TypeError, SyntaxError, MemoryError, RecursionError) as error:
            raise ValueError("not a Mastermind game") from error
