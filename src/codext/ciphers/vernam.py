# -*- coding: UTF-8 -*-
"""Vernam Cipher Codec - vernam content encoding.

The Vernam cipher, patented by Gilbert Vernam in 1919, XORs each character of the text with the corresponding character
 of a repeated key ; with a random key as long as the text, used only once, it becomes the one-time pad. As XOR is its
 own inverse, decoding is the same as encoding.

This codec:
- en/decodes strings from str to str
- en/decodes strings from bytes to bytes
- decodes file content to str (read)
- encodes file content from str to bytes (write)

Reference: https://en.wikipedia.org/wiki/Gilbert_Vernam
"""
from collections import Counter

from ._crack import expired, period, TEXT_SCORE
from ..__common__ import *


__examples__ = {
    'enc(vernam|vernam-cipher)': None,
    'enc(vernam-key)':           {'this is a test': "\x1f\r\x10\x18E\x10\x18E\x18K\x11\x1c\x18\x11"},
    'enc(vernam_cipher-Key)':    {'this is a test': "?\r\x108E\x108E\x18k\x11\x1c8\x11"},
    'dec(vernam-key)':           {"\x1f\r\x10\x18E\x10\x18E\x18K\x11\x1c\x18\x11": 'this is a test'},
    'enc-dec(vernam-secret|vernam-a b!)': ["", "this is a test", "@random{256}", "Caf\xe9 €"],
}
__guess__ = ["vernam-key", "vernam-password", "vernam-secret"]


def vernam(key=None):
    def code(text, errors="strict"):
        if not key:
            raise LookupError("Bad parameter for encoding 'vernam': key must be a non-empty string")
        r = "".join(chr(ord(c) ^ ord(key[i % len(key)])) for i, c in enumerate(ensure_str(text)))
        return r, len(r)
    return code


def vernam_crack(text, max_key_length=None, deadline=None, n_sizes=6):
    """ Take the key sizes whose successive blocks are the closest (normalized Hamming distance), then, for each of
         them, each key character as the one that makes the corresponding characters look the most as a text. """
    values = [ord(c) for c in ensure_str(text)]
    sample, sizes = values[:4096], []
    for k in range(1, min(max_key_length or 32, max(1, len(values) // 2)) + 1):
        blocks = [sample[i:i+k] for i in range(0, len(sample) - k + 1, k)]
        if len(blocks) < 2:
            break
        d = sum(bin(x ^ y).count("1") for b1, b2 in zip(blocks, blocks[1:]) for x, y in zip(b1, b2))
        sizes.append((d / (k * (len(blocks) - 1)), k))
    keys = []
    for _, k in sorted(sizes)[:n_sizes]:
        key = []
        for i in range(k):
            counts = Counter(values[i::k])
            # the key characters cannot be a newline, as the codec name could not hold it
            key.append(max((x for x in range(1, 256) if x != 10), key=lambda x: sum(
                n * (TEXT_SCORE[c ^ x] if c ^ x < 256 else 0.) for c, n in counts.items())))
        if (key := period(key)) not in keys:
            keys.append(key)
        if expired(deadline):
            break
    for key in keys:
        yield "vernam-" + "".join(map(chr, key))


add("vernam", vernam, vernam, r"^vernam(?:[-_]cipher)?(?:[-_](.+))?$", examples=__examples__, guess=__guess__,
    transitive=True, penalty=.1, crack=vernam_crack)
