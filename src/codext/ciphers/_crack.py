# -*- coding: UTF-8 -*-
"""Helpers for the crack functions of the ciphers (see the crack argument of add and add_map).

A crack function takes the ciphertext, a maximum key length (or None for its own default) and a deadline (a value of
 time.perf_counter after which it shall stop searching, or None), and yields the encodings (with their keys) to be
 tried, from the most likely one ; codext.crack decodes the ciphertext with each of them and ranks the outputs.
"""
from string import printable
from time import perf_counter

from ..text import LETTER_FREQUENCIES


__all__ = ["expired", "period", "TEXT_SCORE"]

# score of a character as part of a text (letters by their frequency, a space as a frequent letter), e.g. for choosing
#  the key byte of a repeating-key XOR
TEXT_SCORE = [0.] * 256
for _i in range(256):
    _c = chr(_i)
    if _c.isalpha() and _c.isascii():
        TEXT_SCORE[_i] = LETTER_FREQUENCIES[ord(_c.lower()) - 97]
    elif _c == " ":
        TEXT_SCORE[_i] = 13.
    elif _c in ".,;:!?'\"-()\n0123456789":
        TEXT_SCORE[_i] = 1.
    elif _c in printable:
        TEXT_SCORE[_i] = -2.
    else:
        TEXT_SCORE[_i] = -10.


def expired(deadline):
    """ Tell whether the given deadline (a value of time.perf_counter, or None for no deadline) is reached. """
    return deadline is not None and perf_counter() > deadline


def period(key):
    """ Reduce a key to its smallest period (e.g. "rainbowrainbow" to "rainbow"), as a multiple of the key length
         gives the same key repeated. """
    for k in range(1, len(key)):
        if len(key) % k == 0 and key[:k] * (len(key) // k) == key:
            return key[:k]
    return key
