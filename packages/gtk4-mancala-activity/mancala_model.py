"""Mancala's rules and the wizard, without GTK.

A port of the GTK3 Mancala by Peter Hewitt (``manc.py``). The dishes keep its
numbers, and stones move to the next higher one:

     13 12 11 10  9  8      the wizard, or the second player
    0                 7     the big dishes: 0 is theirs, 7 is yours
      1  2  3  4  5  6      you
"""

import random

STONES = 48
YOU, THEM = 0, 1
HOME = {YOU: 7, THEM: 0}
SIDE = {YOU: range(1, 7), THEM: range(8, 14)}


def deal(rng=random):
    """Three to five stones a dish, 24 a side, as in the GTK3 version."""
    dishes = [0] * 14
    for side in (YOU, THEM):
        while True:
            stones = [rng.randint(3, 5) for _ in range(6)]
            if sum(stones) == STONES // 2:
                break
        for dish, count in zip(SIDE[side], stones):
            dishes[dish] = count
    return dishes


class Mancala:
    def __init__(self, rng=random):
        self.wins = [0, 0]
        self.new_game(rng)

    def new_game(self, rng=random):
        self.dishes = deal(rng)
        self.turn = YOU
        self.over = False

    @property
    def winner(self):
        """None for a draw; only useful once the game is over."""
        yours, theirs = self.dishes[HOME[YOU]], self.dishes[HOME[THEM]]
        return None if yours == theirs else YOU if yours > theirs else THEM

    def choices(self, side=None):
        return [d for d in SIDE[self.turn if side is None else side] if self.dishes[d]]

    @staticmethod
    def _sow(dishes, turn, dish):
        """Move on a copy: (dishes, path of the stones, captured dishes)."""
        dishes = list(dishes)
        stones, dishes[dish] = dishes[dish], 0
        skip, path, at = HOME[1 - turn], [], dish
        while stones:
            at = (at + 1) % 14
            if at == skip:
                continue
            dishes[at] += 1
            path.append(at)
            stones -= 1
        taken = ()
        if at in SIDE[turn] and dishes[at] == 1 and dishes[14 - at]:
            taken = (at, 14 - at)
            dishes[HOME[turn]] += 1 + dishes[14 - at]
            dishes[at] = dishes[14 - at] = 0
        return dishes, path, taken

    def move(self, dish):
        """Empty a dish; returns (path of the stones, captured dishes, plays again)."""
        if self.over or dish not in self.choices():
            raise ValueError("choose a dish with stones on your own side")
        self.dishes, path, taken = self._sow(self.dishes, self.turn, dish)
        again = path[-1] == HOME[self.turn]
        side = self.turn
        if not again:
            self.turn = 1 - side
        if not self.choices():        # nothing to move: the other side goes on
            self.turn = 1 - self.turn
        homes = self.dishes[HOME[YOU]], self.dishes[HOME[THEM]]
        if max(homes) > STONES // 2 or sum(homes) == STONES:
            self.over = True
            if self.winner is not None:
                self.wins[self.winner] += 1
        return path, taken, again

    def wizard_choice(self, rng=random):
        """An extra turn if there is one, else a capture, else any dish."""
        choices = self.choices()
        for dish in reversed(choices):
            _dishes, path, _taken = self._sow(self.dishes, self.turn, dish)
            if path[-1] == HOME[self.turn]:
                return dish
        for dish in reversed(choices):
            if self._sow(self.dishes, self.turn, dish)[2]:
                return dish
        return rng.choice(choices)

    # Saved games

    def to_payload(self):
        return {"version": 2, "dishes": self.dishes, "turn": self.turn, "wins": self.wins}

    @classmethod
    def from_text(cls, text):
        """Open our own games, the first GTK4 version's, and the GTK3 version's two lines of wins."""
        import json
        lines = text.split()
        if len(lines) == 2 and all(line.isdigit() and len(line) < 10 for line in lines):
            game = cls()
            game.wins = [int(line) for line in lines]
            return game
        payload = json.loads(text)
        if not isinstance(payload, dict):
            raise ValueError("not a Mancala game")
        if "pits" in payload:
            pits, stores, turn = payload["pits"], payload.get("stores"), payload.get("turn", 0)
            if not (isinstance(pits, list) and len(pits) == 12 and isinstance(stores, list) and len(stores) == 2):
                raise ValueError("not a Mancala game")
            dishes, wins = [stores[1]] + pits[:6] + [stores[0]] + pits[:5:-1], [0, 0]
        else:
            if payload.get("version") != 2:
                raise ValueError("a newer Mancala wrote this game")
            dishes, turn, wins = payload.get("dishes"), payload.get("turn"), payload.get("wins")
        for numbers, length in ((dishes, 14), (wins, 2)):
            if not (isinstance(numbers, list) and len(numbers) == length
                    and all(type(n) is int and n >= 0 for n in numbers)):
                raise ValueError("not a Mancala game")
        if sum(dishes) != STONES or turn not in (YOU, THEM) or type(turn) is not int:
            raise ValueError("not a Mancala game")
        game = cls()
        game.dishes, game.turn, game.wins = dishes, turn, wins
        game.over = max(dishes[0], dishes[7]) > STONES // 2 or dishes[0] + dishes[7] == STONES
        if not game.over and not game.choices():
            game.turn = 1 - turn
        return game
