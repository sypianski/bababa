# bababa

Pronounceable identifiers that never collide: `vekeha`, `ka-vekeha`, `po-gidive`.

An ID is an optional prefix and six letters, consonant-vowel three times
(**CVCVCV**). You can read it aloud, dictate it over the phone, and type it
back without looking at a screen. There are 512 000 codes per prefix.

The idea is not new. Similar systems include
[proquints](https://arxiv.org/html/0901.4016),
[Urbit `@p` names](https://github.com/urbit/urbit-ob),
[Bubble Babble](https://www.mit.edu/~kenta/one/bubblebabble/spec/jrtrjwzi/draft-huima-01.txt),
[Koremutake](https://metacpan.org/pod/String::Koremutake) and the
[PGP word list](https://en.wikipedia.org/wiki/PGP_word_list); see
[Prior art](#prior-art) for how bababa differs.

```python
>>> import bababa
>>> [bababa.encode(i) for i in range(4)]
['bababa', 'guroho', 'mukepe', 'sozuvu']
>>> bababa.decode('mukepe')
2
```

With a database, one counter per prefix hands them out in turn:

```python
import sqlite3, bababa

conn = sqlite3.connect("records.db")
ids = bababa.Allocator(conn)

ids.next("ka")          # 'ka-bababa'
ids.next("ka")          # 'ka-guroho'
ids.next("ki")          # 'ki-bababa'   (each prefix has its own counter)
ids.next_many("po", 3)  # ['po-bababa', 'po-guroho', 'po-mukepe']
```

Command line: `python3 bababa.py encode 0 1 2 [--check]` and `python3 bababa.py decode ka-guroho`.

## Why

UUIDs and hashes are fine for machines and miserable for people. When a
reader has to quote a record in an email, a footnote, or a phone call, a
short code that sounds like a word is much less error-prone than
`e1-5b178999`.

## How it works

1. A counter (0, 1, 2, ...) is stored per prefix.
2. The counter is scrambled with `(index * PRIME) % POOL`, so consecutive
   records do not get similar-looking codes.
3. The result is written as consonant-vowel pairs, using 16 consonants
   (`bdfghklmnprstvyz`, no c, j, q, w, x) and 5 vowels (`aeiou`).

Steps 2 and 3 are both bijections on `0 .. 511 999`. **Two different
counters can never give the same code**, and `decode` returns the counter.
That is the whole trick, and it is why you do not need a collision check.

Rules that follow from it:

- **Assign once, store the result.** A code is a label you hand out, not a
  hash of the content. Hash the content into a pool this small and
  collisions are certain.
- **A code means nothing.** It does not encode the name, date or type of the
  thing; that is what the prefix is for.
- **Not a secret.** The mapping is trivially reversible. This hides the
  order of allocation from a casual reader and nothing more. Do not use it
  for tokens, passwords or access control.
- **Mind the pool.** 512 000 per prefix is plenty for a catalogue and far
  too few for a web service. `Allocator` raises when a prefix runs out.

Different shapes are one line: `bababa.Codec(syllables=2, prime=7)` gives a
6 400-code pool of CVCV codes. The prime only has to share no factor with
the pool size.

## Check syllable (optional)

Without a check, every `CVCVCV` string is a valid code, so a typo silently
points at another record. Ask for a check syllable and a typo is caught:

```python
>>> bababa.encode(1, check=True)
'guroho-fi'
>>> bababa.parse('ka-guroho-fi')      # (prefix, index, has_check)
('ka', 1, True)
>>> bababa.parse('ka-guruho-fi')      # one letter mistyped
bababa.ChecksumError: 'ka-guruho-fi': the check syllable should be 'ge'; a letter was probably mistyped
```

`Allocator(conn, check=True)` hands out labels in this form (`ka-guroho-fi`).

- The check is two letters after a hyphen. The core code does not change, so
  existing codes stay valid and the check is **off by default**.
- It always catches **one wrong letter** and **any two letters swapped**.
  Two wrong letters at once slip through in about 2.4% of cases, and a
  garbled string in about 1 of 79. It is a typo catcher, not integrity.
- It is a weighted sum modulo 79 (the largest prime that fits one
  syllable), and the weights are the letter positions 1 to 6.
- `parse` accepts `[prefix-]code[-check]` and verifies the check when it is
  there. `decode` stays strict: the bare six-letter code only.

## Limitations

- **The prefix is part of the ID.** `ka-bababa` and `ki-bababa` are
  different records; the bare code repeats across prefixes.
- **One central counter.** Codes come from a counter in one SQLite
  database, so you cannot mint them offline on several machines at once, as
  you can with UUIDs.
- **The constants are the format.** Changing the alphabet, the length or
  the prime changes every code. Treat the defaults as a specification.
- **`decode` reveals the order.** The index is the creation order, so a
  code tells how many records came before it.
- **Accidental words.** Codes are not filtered, so some will spell a word,
  or something rude, in some language.
- **Pronunciation depends on the language.** `y` is a consonant here, and
  `h`, `g`, `z` are read differently around the world. The alphabet suits
  Indo-European languages best. On a bad phone line `b d p t v` and `m n`
  still get confused; the check syllable helps with that, it does not
  remove it.
- **Tested only on Python 3.12.** The code uses nothing newer than 3.8, but
  that is a claim from reading, not from running.

## Prior art

I looked for the same idea and found relatives, but no standard for
pronounceable *unique IDs* and no widely used implementation of this exact
design (a counter per prefix, a bijective scramble, a code assigned once and
kept). I may have missed something; please open an issue if you know of it.

- [Proquints](https://arxiv.org/html/0901.4016) (Wilkerson, 2009;
  [IETF draft](https://datatracker.ietf.org/doc/html/draft-rayner-proquint-09)):
  the closest relative. Five-letter CVCVC groups, 16 bits each. It encodes
  binary data such as IPv4 addresses, with no counter or pool. Still a draft.
- [Urbit `@p`](https://github.com/urbit/urbit-ob): syllable names for a
  32-bit identity, scrambled before writing. The nearest thing to a
  pronounceable name used as a real identity.
- [Bubble Babble](https://www.mit.edu/~kenta/one/bubblebabble/spec/jrtrjwzi/draft-huima-01.txt)
  (Huima, 2000): pronounceable pseudo-words for binary data, with a checksum.
- [Koremutake](https://metacpan.org/pod/String::Koremutake): a number to
  syllables, proposed for "memorable random strings" as persistent IDs.
- [PGP word list](https://en.wikipedia.org/wiki/PGP_word_list): two
  alternating word lists, so a skipped or swapped word is caught.
- [Optimus](https://github.com/jenssegers/optimus): the same multiplicative
  permutation (Knuth), used to hide sequential integer IDs.
- [FIPS 181](https://csrc.nist.gov/pubs/fips/181/final) (withdrawn):
  pronounceable passwords. A warning rather than a model; such generators
  turned out weak.
- The standard for unique IDs is still [UUID, RFC 9562](https://rfc-editor.org/rfc/rfc9562).

I found no independent study showing such codes are easier to dictate than
other formats. The claim is plausible and untested here.

## Install

One file, standard library only. Written for Python 3.8 or newer, tested on
3.12 (see Limitations). Copy `bababa.py` into
your project, or `pip install git+https://github.com/sypianski/bababa`.

Run the tests: `python3 -m unittest`.

## Licence

MIT.
