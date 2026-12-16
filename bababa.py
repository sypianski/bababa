"""bababa: pronounceable, collision-free identifiers (CVCVCV).

An identifier is an optional prefix plus consonant-vowel syllables, for
example ``vekeha`` or ``ka-vekeha``. The default alphabet has 16 consonants
and 5 vowels, so three syllables give (16 * 5) ** 3 = 512 000 codes per prefix.

How it works
------------
A counter (0, 1, 2, ...) is turned into a code in two steps:

1. the index is scrambled with a multiplicative permutation,
   ``(index * PRIME) % POOL``, so neighbouring indexes give codes that do
   not look alike (``bababa``, ``guroho``, ``mukepe``, ...);
2. the scrambled number is written in mixed radix, as consonant-vowel pairs.

Both steps are bijections, so two different indexes can never give the same
code, and ``decode`` gets the index back. A code carries no meaning and does
not depend on the thing it names. It is given once and stored; never derive
it from content (a hash into a pool this small collides).

The scrambling hides the order of allocation from a casual reader. It is NOT
a security measure: the mapping is trivially reversible.

Only the standard library is used. Python 3.8 or newer.
"""

from __future__ import annotations

import math
import sqlite3
from typing import List, Optional

__version__ = "0.2.0"
__all__ = ["Codec", "DEFAULT", "ChecksumError", "encode", "decode", "parse",
           "checksum", "is_valid", "Allocator"]

CONSONANTS = "bdfghklmnprstvyz"  # 16 letters; no c, j, q, w, x
VOWELS = "aeiou"                 # 5 letters
SYLLABLES = 3
PRIME = 15485863                 # any number coprime to the pool works


class ChecksumError(ValueError):
    """The check syllable does not match the code (a typo, most likely)."""


def _largest_prime_upto(n: int) -> int:
    for p in range(n, 1, -1):
        if all(p % d for d in range(2, int(p ** 0.5) + 1)):
            return p
    return 0


class Codec:
    """A fixed alphabet, length and permutation. Instances are immutable.

    Optional check syllable
    -----------------------
    ``encode(i, check=True)`` appends a consonant-vowel syllable after a
    hyphen: ``vekeha-ro``. It is the weighted sum of the letters' positions
    in their alphabets (weights 1, 2, 3, ...) modulo the largest prime that
    fits in one syllable (79 for the default alphabet). Because that modulus
    is prime and larger than any letter difference, it always catches a
    single wrong letter and any two letters swapped. Two wrong letters at
    once slip through in about 2.4% of cases (measured on 200 000 random
    double errors), and an arbitrary garbled string in about 1 of 79. The
    core code is unchanged, so codes made without the check stay valid.
    """

    def __init__(self, consonants: str = CONSONANTS, vowels: str = VOWELS,
                 syllables: int = SYLLABLES, prime: int = PRIME) -> None:
        if syllables < 1:
            raise ValueError("syllables must be at least 1")
        if len(set(consonants)) != len(consonants) or len(set(vowels)) != len(vowels):
            raise ValueError("letters must be unique within consonants and within vowels")
        if set(consonants) & set(vowels):
            raise ValueError("a letter cannot be both consonant and vowel")
        self.consonants = consonants
        self.vowels = vowels
        self.syllables = syllables
        self.pool = (len(consonants) * len(vowels)) ** syllables
        if math.gcd(prime, self.pool) != 1:
            raise ValueError(f"prime {prime} must be coprime to the pool size {self.pool}")
        self.prime = prime
        self._inverse = pow(prime, -1, self.pool)
        modulus = _largest_prime_upto(len(consonants) * len(vowels))
        self._check_mod = modulus if modulus > self.length else 0

    @property
    def length(self) -> int:
        """Number of letters in a code."""
        return 2 * self.syllables

    def checksum(self, code: str) -> str:
        """The check syllable (two letters) for a code."""
        if not self._check_mod:
            raise ValueError("this alphabet is too small for a check syllable")
        if not self.is_valid(code):
            raise ValueError(f"{code!r} is not a valid {self.length}-letter code")
        total = 0
        for i, ch in enumerate(code):
            letters = self.consonants if i % 2 == 0 else self.vowels
            total += (i + 1) * letters.index(ch)
        c = total % self._check_mod
        return self.consonants[c // len(self.vowels)] + self.vowels[c % len(self.vowels)]

    def parse(self, text: str):
        """Split ``[prefix-]code[-check]`` into ``(prefix, index, has_check)``.

        The prefix may be empty. If a check syllable is present it is
        verified, and ``ChecksumError`` is raised when it does not match.
        """
        parts = text.split("-") if isinstance(text, str) else []
        has_check = len(parts) >= 2 and len(parts[-1]) == 2 and self.is_valid(parts[-2])
        n = 2 if has_check else 1  # how many trailing parts belong to the code
        if len(parts) < n or not self.is_valid(parts[-n]):
            raise ValueError(f"{text!r} does not contain a valid {self.length}-letter code")
        code = parts[-n]
        if has_check:
            expected = self.checksum(code)  # ValueError if the alphabet has no check
            if parts[-1] != expected:
                raise ChecksumError(
                    f"{text!r}: the check syllable should be {expected!r}; "
                    "a letter was probably mistyped")
        return "-".join(parts[:-n]), self.decode(code), has_check

    def encode(self, index: int, check: bool = False) -> str:
        """Index 0..pool-1 -> code; with ``check=True``, ``code-check``."""
        code = self._encode(index)
        return f"{code}-{self.checksum(code)}" if check else code

    def _encode(self, index: int) -> str:
        if not 0 <= index < self.pool:
            raise ValueError(f"index {index} is outside 0..{self.pool - 1}")
        m = (index * self.prime) % self.pool
        nc, nv = len(self.consonants), len(self.vowels)
        out = []
        for _ in range(self.syllables):
            v = m % nv
            m //= nv
            c = m % nc
            m //= nc
            out.append(self.consonants[c] + self.vowels[v])
        return "".join(reversed(out))

    def decode(self, code: str) -> int:
        """Code -> index. Raises ValueError for anything that is not a code."""
        if not self.is_valid(code):
            raise ValueError(f"{code!r} is not a valid {self.length}-letter code")
        nc, nv = len(self.consonants), len(self.vowels)
        m = 0
        for i in range(self.syllables):
            m = m * nc + self.consonants.index(code[2 * i])
            m = m * nv + self.vowels.index(code[2 * i + 1])
        return (m * self._inverse) % self.pool

    def is_valid(self, code: str) -> bool:
        """True if the string has the right shape (letters alternate C, V)."""
        if not isinstance(code, str) or len(code) != self.length:
            return False
        return all(
            ch in (self.consonants if i % 2 == 0 else self.vowels)
            for i, ch in enumerate(code)
        )


DEFAULT = Codec()


def encode(index: int, check: bool = False) -> str:
    """Index -> code, with the default alphabet (512 000 codes).

    ``check=True`` appends the check syllable: ``vekeha-ro``.
    """
    return DEFAULT.encode(index, check)


def checksum(code: str) -> str:
    """The check syllable for a code, with the default alphabet."""
    return DEFAULT.checksum(code)


def parse(text: str):
    """``[prefix-]code[-check]`` -> ``(prefix, index, has_check)``; verifies the check."""
    return DEFAULT.parse(text)


def decode(code: str) -> int:
    """Code -> index, with the default alphabet."""
    return DEFAULT.decode(code)


def is_valid(code: str) -> bool:
    """Shape check with the default alphabet."""
    return DEFAULT.is_valid(code)


class Allocator:
    """Hands out codes one after another, one counter per prefix, in SQLite.

    ``Allocator(conn).next("ka")`` returns ``"ka-bababa"``, then the next
    code, and so on. The counter lives in the table ``id_counters`` of the
    database you pass in, so codes and data stay together. Concurrent writers
    are serialised by ``BEGIN IMMEDIATE``.

    If the connection is already inside a transaction, the counter is updated
    in that transaction and you commit it yourself; otherwise the allocator
    opens and commits its own.
    """

    def __init__(self, conn: sqlite3.Connection, codec: Codec = DEFAULT,
                 table: str = "id_counters", check: bool = False) -> None:
        if not table.isidentifier():
            raise ValueError(f"unsafe table name {table!r}")
        self.conn = conn
        self.codec = codec
        self.table = table
        self.check = check  # True: labels end in a check syllable, ka-vekeha-ro
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS {table} ("
            "prefix TEXT PRIMARY KEY, next_index INTEGER NOT NULL)"
        )
        conn.commit()

    def _label(self, prefix: str, index: int) -> str:
        code = self.codec.encode(index, self.check)
        return f"{prefix}-{code}" if prefix else code

    def next_many(self, prefix: str, n: int) -> List[str]:
        """Reserve n consecutive indexes for the prefix and return their codes."""
        if n <= 0:
            return []
        own = not self.conn.in_transaction
        if own:
            self.conn.execute("BEGIN IMMEDIATE")
        try:
            row = self.conn.execute(
                f"SELECT next_index FROM {self.table} WHERE prefix = ?", (prefix,)
            ).fetchone()
            start = row[0] if row else 0
            end = start + n
            if end > self.codec.pool:
                raise RuntimeError(
                    f"prefix {prefix!r} is exhausted: {end} > pool of {self.codec.pool}"
                )
            self.conn.execute(
                f"INSERT INTO {self.table}(prefix, next_index) VALUES (?, ?) "
                "ON CONFLICT(prefix) DO UPDATE SET next_index = excluded.next_index",
                (prefix, end),
            )
            if own:
                self.conn.commit()
        except Exception:
            if own:
                self.conn.rollback()
            raise
        return [self._label(prefix, i) for i in range(start, end)]

    def next(self, prefix: str) -> str:
        """Reserve one code."""
        return self.next_many(prefix, 1)[0]

    def peek(self, prefix: str) -> str:
        """The code that ``next`` would return, without reserving it."""
        row = self.conn.execute(
            f"SELECT next_index FROM {self.table} WHERE prefix = ?", (prefix,)
        ).fetchone()
        return self._label(prefix, row[0] if row else 0)

    def used(self, prefix: str) -> int:
        """How many codes of this prefix have been handed out."""
        row = self.conn.execute(
            f"SELECT next_index FROM {self.table} WHERE prefix = ?", (prefix,)
        ).fetchone()
        return row[0] if row else 0

    def reset(self, prefix: str, value: int) -> None:
        """Set the counter, e.g. to start after codes that already exist."""
        if not 0 <= value <= self.codec.pool:
            raise ValueError(f"value {value} is outside 0..{self.codec.pool}")
        own = not self.conn.in_transaction
        self.conn.execute(
            f"INSERT INTO {self.table}(prefix, next_index) VALUES (?, ?) "
            "ON CONFLICT(prefix) DO UPDATE SET next_index = excluded.next_index",
            (prefix, value),
        )
        if own:
            self.conn.commit()


def _main(argv: Optional[List[str]] = None) -> int:
    import argparse

    p = argparse.ArgumentParser(prog="bababa", description="Pronounceable CVCVCV codes.")
    sub = p.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("encode", help="index -> code")
    e.add_argument("index", type=int, nargs="+")
    e.add_argument("--check", action="store_true", help="append the check syllable")
    d = sub.add_parser("decode", help="[prefix-]code[-check] -> index")
    d.add_argument("code", nargs="+")
    args = p.parse_args(argv)
    try:
        if args.cmd == "encode":
            for i in args.index:
                print(encode(i, args.check))
        else:
            for c in args.code:
                print(parse(c.lower())[1])
    except ValueError as err:
        print(f"bababa: {err}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
