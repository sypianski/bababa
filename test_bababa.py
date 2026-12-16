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


class CheckTests(unittest.TestCase):
    SAMPLE = range(0, 512_000, 1013)  # ~500 codes spread over the pool

    def test_check_is_off_by_default_and_core_code_is_unchanged(self):
        self.assertEqual(bababa.encode(0), "bababa")
        full = bababa.encode(0, check=True)
        self.assertRegex(full, r"^bababa-[a-z]{2}$")
        self.assertEqual(full.split("-")[0], "bababa")
        self.assertFalse(bababa.is_valid(full))  # the strict shape check is for the bare code

    def test_parse_with_and_without_prefix_and_check(self):
        code = bababa.encode(2468)
        full = bababa.encode(2468, check=True)
        self.assertEqual(bababa.parse(code), ("", 2468, False))
        self.assertEqual(bababa.parse("ka-" + code), ("ka", 2468, False))
        self.assertEqual(bababa.parse(full), ("", 2468, True))
        self.assertEqual(bababa.parse("ka-" + full), ("ka", 2468, True))
        self.assertEqual(bababa.parse("a-b-" + full), ("a-b", 2468, True))

    def test_every_single_wrong_letter_is_caught(self):
        for i in self.SAMPLE:
            code = bababa.encode(i)
            check = bababa.checksum(code)
            for pos in range(6):
                letters = bababa.CONSONANTS if pos % 2 == 0 else bababa.VOWELS
                for other in letters:
                    if other == code[pos]:
                        continue
                    bad = code[:pos] + other + code[pos + 1:]
                    with self.assertRaises(bababa.ChecksumError):
                        bababa.parse(f"{bad}-{check}")

    def test_every_swap_of_two_letters_is_caught(self):
        for i in self.SAMPLE:
            code = bababa.encode(i)
            check = bababa.checksum(code)
            for a in range(6):
                for b in range(a + 2, 6, 2):  # same class, so the shape stays valid
                    if code[a] == code[b]:
                        continue
                    chars = list(code)
                    chars[a], chars[b] = chars[b], chars[a]
                    with self.assertRaises(bababa.ChecksumError):
                        bababa.parse("".join(chars) + "-" + check)

    def test_a_wrong_check_syllable_is_caught(self):
        code = bababa.encode(77)
        good = bababa.checksum(code)
        wrong = "ba" if good != "ba" else "be"
        with self.assertRaises(bababa.ChecksumError):
            bababa.parse(f"{code}-{wrong}")
        self.assertTrue(issubclass(bababa.ChecksumError, ValueError))

    def test_parse_rejects_garbage(self):
        for bad in ("", "-", "ka-", "ka-bababj", "bababa-r", "bababa-ro-ro", None, 5):
            with self.assertRaises(ValueError):
                bababa.parse(bad)

    def test_checksum_covers_all_80_syllable_values_range(self):
        values = {bababa.checksum(bababa.encode(i)) for i in range(0, 512_000, 7)}
        self.assertGreater(len(values), 70)  # spread over the 79 usable values

    def test_alphabet_too_small_for_a_check(self):
        tiny = Codec(consonants="bd", vowels="ao", syllables=2, prime=3)
        self.assertEqual(tiny.pool, 16)
        with self.assertRaises(ValueError):
            tiny.encode(1, check=True)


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

    def test_labels_with_check_syllable(self):
        checked = Allocator(self.conn, table="with_check", check=True)
        label = checked.next("ka")
        self.assertEqual(label, "ka-" + bababa.encode(0, check=True))
        self.assertEqual(bababa.parse(label), ("ka", 0, True))
        self.assertEqual(self.alloc.next("ka"), "ka-" + bababa.encode(0))  # default: no check

    def test_unsafe_table_name(self):
        with self.assertRaises(ValueError):
            Allocator(self.conn, table="x; DROP TABLE y")


if __name__ == "__main__":
    unittest.main()
