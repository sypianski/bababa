import sqlite3
import unittest

import bababa
from bababa import Allocator, Codec


class CodecTests(unittest.TestCase):
    def test_first_code_is_bababa(self):
        self.assertEqual(bababa.encode(0), "bababa")

    def test_pool_size(self):
        self.assertEqual(bababa.DEFAULT.pool, 512_000)

    def test_every_index_gives_a_distinct_code_and_round_trips(self):
        seen = set()
        for i in range(bababa.DEFAULT.pool):
            code = bababa.encode(i)
            self.assertEqual(len(code), 6)
            seen.add(code)
        self.assertEqual(len(seen), bababa.DEFAULT.pool)
        for i in (0, 1, 2, 999, 123_456, 511_999):
            self.assertEqual(bababa.decode(bababa.encode(i)), i)

    def test_neighbours_do_not_look_alike(self):
        self.assertNotEqual(bababa.encode(1)[:2], bababa.encode(0)[:2])

    def test_codes_alternate_consonant_and_vowel(self):
        for i in (0, 7, 4242, 511_999):
            code = bababa.encode(i)
            for pos, ch in enumerate(code):
                self.assertIn(ch, bababa.CONSONANTS if pos % 2 == 0 else bababa.VOWELS)

    def test_known_codes_from_existing_projects_decode_and_encode_back(self):
        for code in ("vekeha", "gidive", "nonive"):
            self.assertEqual(bababa.encode(bababa.decode(code)), code)

    def test_invalid_input(self):
        for bad in ("", "bababab", "abcdef", "bababj", "BABABA", None, 7):
            self.assertFalse(bababa.is_valid(bad))
            with self.assertRaises(ValueError):
                bababa.decode(bad)
        for bad in (-1, 512_000):
            with self.assertRaises(ValueError):
                bababa.encode(bad)

    def test_other_shapes(self):
        two = Codec(syllables=2, prime=7)  # 6400 codes
        self.assertEqual(two.pool, 6400)
        self.assertEqual(len({two.encode(i) for i in range(two.pool)}), 6400)
        with self.assertRaises(ValueError):
            Codec(syllables=2, prime=10)  # shares a factor with 6400
        with self.assertRaises(ValueError):
            Codec(consonants="bb")


class AllocatorTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.alloc = Allocator(self.conn)

    def test_sequence_and_prefixes_are_independent(self):
        self.assertEqual(self.alloc.next("ka"), "ka-" + bababa.encode(0))
        self.assertEqual(self.alloc.next("ka"), "ka-" + bababa.encode(1))
        self.assertEqual(self.alloc.next("ki"), "ki-" + bababa.encode(0))
        self.assertEqual(self.alloc.used("ka"), 2)

    def test_batch_peek_and_no_prefix(self):
        self.assertEqual(self.alloc.peek("x"), "x-bababa")
        batch = self.alloc.next_many("x", 3)
        self.assertEqual(batch, ["x-" + bababa.encode(i) for i in range(3)])
        self.assertEqual(self.alloc.peek("x"), "x-" + bababa.encode(3))
        self.assertEqual(self.alloc.next(""), "bababa")
        self.assertEqual(self.alloc.next_many("x", 0), [])

    def test_counter_survives_reconnect(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "ids.db")
            c1 = sqlite3.connect(path)
            Allocator(c1).next_many("po", 5)
            c1.close()
            c2 = sqlite3.connect(path)
            self.assertEqual(Allocator(c2).next("po"), "po-" + bababa.encode(5))
            c2.close()

    def test_reset_and_exhaustion(self):
        self.alloc.reset("ka", 100)
        self.assertEqual(self.alloc.next("ka"), "ka-" + bababa.encode(100))
        small = Allocator(self.conn, Codec(syllables=1, prime=3), table="small")
        self.assertEqual(small.codec.pool, 80)
        small.next_many("z", 80)
        with self.assertRaises(RuntimeError):
            small.next("z")
        self.assertEqual(small.used("z"), 80)  # a failed call reserves nothing
        with self.assertRaises(ValueError):
            self.alloc.reset("ka", 512_001)

    def test_inside_callers_transaction(self):
        self.conn.execute("CREATE TABLE t (code TEXT UNIQUE)")
        self.conn.execute("INSERT INTO t VALUES ('seed')")  # opens a transaction
        code = self.alloc.next("ka")
        self.conn.rollback()  # caller rolls back: the counter goes back too
        self.assertEqual(self.alloc.next("ka"), code)

    def test_unsafe_table_name(self):
        with self.assertRaises(ValueError):
            Allocator(self.conn, table="x; DROP TABLE y")


if __name__ == "__main__":
    unittest.main()
