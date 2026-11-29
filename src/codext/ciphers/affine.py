# -*- coding: UTF-8 -*-
"""Affine Cipher Codec - affine content encoding.

The affine cipher is a monoalphabetic substitution cipher where each character of index x in the alphabet is replaced by
 the character of index (a * x + b) mod m, m being the length of the alphabet ; a must be coprime with m for the
 substitution to be reversible (with a = 1, this is a Caesar cipher). The alphabet is given as a mask (e.g. "?l?u?s" for
 lowercase letters, uppercase letters and symbols) followed by the key "a,b" (e.g. "affine-?l?u-5,8").

This codec:
- en/decodes strings from str to str
- en/decodes strings from bytes to bytes
- decodes file content to str (read)
- encodes file content from str to bytes (write)

Reference: https://crypto.interactive-maths.com/affine-cipher.html
"""
import heapq
from collections import Counter
from math import gcd

from ._crack import expired, TEXT_SCORE
from ..__common__ import *


__guess__ = []


def encmap_factory(mask=None):
    mask = mask or "?l?u?s-1,2"
    mask, key = mask.split("-")
    a, b = map(int, key.split(","))
    alphabet = get_alphabet_from_mask(mask)
    encmap = {c: alphabet[(a * alphabet.index(c) + b) % len(alphabet)] for c in alphabet}
    if len(set(encmap.keys())) != len(set(encmap.values())):
        raise LookupError("Bad parameter for encoding 'affine': {}, {}".format(a, b))
    if ' ' not in encmap.keys():
        encmap[' '] = " "
    return encmap


# usual alphabets, as masks, tried by the crack function (the one of the codec by default first)
CRACK_MASKS = ["?l?u?s", "?l?u", "?l", "?u", "?l?s", "?u?s", "?l?u?d", "?l?u?d?s"]


def affine_crack(text, max_key_length=None, deadline=None, n_best=10, n_rated=100, sample=300):
    """ For each usual alphabet holding every letter of the ciphertext (the other characters out of the alphabet being
         left as is, e.g. a space, or the braces of a flag encoded with errors="leave") and whose cases of letters both
         show in the ciphertext, rate every pair of parameters
         (a coprime with the length of the alphabet, and b) by how much the characters of its output are frequent in a
         text (from their counts, without decoding the ciphertext), then rate the best pairs (or all of them for a
         short ciphertext, e.g. a flag, whose few letters make the frequencies unreliable) as codext.crack does, from
         the output of the first characters, and yield the encodings with the best ones of each alphabet (as the larger
         alphabets, with more pairs, would otherwise crowd out the smaller ones). """
    from ..crack import _score
    text = ensure_str(text)
    counts, found, head = Counter(text), [], text[:sample]
    short = sum(c.isalpha() for c in text) < 64
    weight = lambda c: TEXT_SCORE[ord(c)] if ord(c) < 256 else -10.
    # the alphabet holds every letter of the ciphertext ; besides, its lowercase and uppercase letters show in the
    #  ciphertext, as the letters of the text are spread over the whole alphabet (e.g. a lowercase ciphertext does not
    #  come from "?l?u"), unless no such alphabet is found (unlike the digits and the space, which a short text may not
    #  be encoded to)
    covering = [m for m in CRACK_MASKS if all(c in get_alphabet_from_mask(m) for c in counts if c.isalpha())]
    cases = {"l": any(c.islower() for c in counts), "u": any(c.isupper() for c in counts)}
    masks = [m for m in covering if all(cases.get(k, True) for k in m[1::2])] or covering
    for mask in masks:
        alphabet = get_alphabet_from_mask(mask)
        m, index, w = len(alphabet), {c: i for i, c in enumerate(alphabet)}, [weight(c) for c in alphabet]
        # the characters left as is (out of the alphabet) weigh the same for every pair of parameters
        fixed = sum(n * weight(c) for c, n in counts.items() if c not in index)
        items, pairs = [(index[c], n) for c, n in counts.items() if c in index], []
        for a in range(1, m):
            if gcd(a, m) != 1:
                continue
            ai = pow(a, -1, m)
            for b in range(m):
                pairs.append((fixed + sum(n * w[ai * (y - b) % m] for y, n in items), a, ai, b))
            if expired(deadline):
                break
        if not short:
            pairs = heapq.nlargest(n_rated, pairs)
        rated = []
        for _, a, ai, b in pairs:
            out = "".join(alphabet[ai * (index[c] - b) % m] if c in index else c for c in head)
            rated.append((_score(out), mask, a, b))
        found.extend(heapq.nlargest(n_best, rated))
        if expired(deadline):
            break
    for _, mask, a, b in sorted(found, reverse=True):
        yield f"affine-{mask}-{a},{b}"


add_map("affine", encmap_factory, pattern=r"^affine(?:[-_]cipher)?(?:[-_](.+?\-\d+\,\d+))?$", crack=affine_crack)

