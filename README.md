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

Command line: `python3 bababa.py encode 0 1 2` and `python3 bababa.py decode ka-guroho`.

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

One file, standard library only, Python 3.8 or newer. Copy `bababa.py` into
your project, or `pip install git+https://github.com/sypianski/bababa`.

Run the tests: `python3 -m unittest`.

## Licence

MIT.
