"""The rules of Last One Loses and the computer player, without GTK.

They follow the web version by OLPC France (``js/lolgame.js``): 13 sticks,
each side takes one to three, and whoever takes the last one loses. The
saved game keeps that version's format.
"""

import random

SIZE = 13
MOST = 3                # sticks in one turn
MAX_SIZE = 30
YOU, COMPUTER = 0, 1
EASY, MEDIUM, HARD = 1, 2, 3


class LastOneLoses:
    def __init__(self, size=SIZE, level=EASY):
        self.size, self.level = size, level
        self.new_game()

    def new_game(self):
        self.count = self.size
        self.turn = YOU

    @property
    def over(self):
        return self.count == 0

    @property
    def winner(self):
        """Whoever took the last stick has lost, and keeps the turn."""
        return 1 - self.turn if self.over else None

    @property
    def fresh(self):
        return self.count == self.size

    def switch(self):
        """Let the other side begin; only before the first move."""
        if not self.fresh:
            raise ValueError("the game has begun")
        self.turn = 1 - self.turn

    def most(self):
        return min(MOST, self.count)

    def take(self, number):
        if not 1 <= number <= self.most():
            raise ValueError("take one, two or three sticks")
        self.count -= number
        if not self.over:
            self.turn = 1 - self.turn

    def think(self, rng=random):
        """The computer's move.

        One stick, five, nine, or any further multiple of four and one more
        is a lost position. An easy opponent sees only the first, a medium
        one the first two, a hard one all of them; otherwise it guesses,
        and never takes the last stick unless it must.
        """
        spare = (self.count - 1) % 4
        lost = self.count - spare
        if spare and (self.level >= HARD or lost <= (1 if self.level == EASY else 5)):
            return spare
        return rng.randint(1, max(1, min(MOST, self.count - 1)))

    # Saved games

    def to_payload(self):
        return {"size": self.size, "count": self.count, "level": self.level, "player": self.turn}

    @classmethod
    def from_payload(cls, payload):
        """Open games of the web version, which are also ours, and of the first GTK4 version."""
        if not isinstance(payload, dict):
            raise ValueError("not a Last One Loses game")
        if set(payload) == {"pile"}:        # 15 tokens, and no opponent
            payload = {"size": 15, "count": payload["pile"], "level": EASY, "player": YOU}
        size, count, level, turn = (payload.get(key) for key in ("size", "count", "level", "player"))
        if not (all(type(n) is int for n in (size, count, level, turn)) and 1 <= size <= MAX_SIZE
                and 0 <= count <= size and level in (EASY, MEDIUM, HARD) and turn in (YOU, COMPUTER)):
            raise ValueError("not a Last One Loses game")
        game = cls(size, level)
        game.count, game.turn = count, turn
        return game
