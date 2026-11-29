# -*- coding: UTF-8 -*-
"""Vigenere Cipher Codec - vigenere content encoding.

The Vigenere cipher, described by Giovan Battista Bellaso in 1553 and later misattributed to Blaise de Vigenere, shifts
 each letter by the value of the corresponding letter of a repeated keyword (A=0, ..., Z=25) ; the case is kept and
 other characters are left as is (they do not consume key letters). This module also holds its variants:

- autoclave (autokey): the key is followed by the plaintext itself instead of being repeated
- Beaufort: each letter is replaced by the key letter minus the text letter (reciprocal)
- Gronsfeld: the key is made of digits (shifts from 0 to 9)
- Porta: each pair of key letters selects one of 13 reciprocal alphabets swapping the halves A-M and N-Z
- Trithemius: the key is the whole alphabet, that is, the shift increases by 1 for each letter

This codec:
- en/decodes strings from str to str
- en/decodes strings from bytes to bytes
- decodes file content to str (read)
- encodes file content from str to bytes (write)

Reference: https://en.wikipedia.org/wiki/Vigen%C3%A8re_cipher
"""
from collections import Counter
from string import ascii_lowercase as LC, ascii_uppercase as UC, digits as DG

from ._crack import expired, period
from ..__common__ import *
from ..text import LETTER_FREQUENCIES, _trigrams

__examples1__ = {
    'enc(autoclave)':         None,
    'enc(autokey-queenly)':   {'ATTACKATDAWN': 'QNXEPVYTWTWP'},
    'enc-dec(autoclave-key)': ['hello world', 'ATTACK AT DAWN', 'Test 1234!', 'Mixed Case 123'],
}
__examples2__ = {
    'enc(beaufort)':            None,
    'enc(beaufort-lemon)':      {'ATTACKATDAWN': 'LLTOLBETLNPR'},
    'enc(beaufort-key)':        {'hello': 'danzq'},
    'enc(beaufort_key)':        {'Hello World': 'Danzq Cwnnh'},
    'enc-dec(beaufort-secret)': ['hello world', 'ATTACK AT DAWN', 'Test 1234!'],
}
__examples3__ = {
    'enc(trithemius-cipher)': {'this is a test': "tikv mx g ambd"},
    'enc(trithemius)':        {'HELLO': "HFNOS", '12345!@#$': "12345!@#$"},
    'enc-dec(trithemius)':    ["Hello, World!", "@random"],
}
__examples4__ = {
    'enc(vigenere)':            None,
    'enc(vigenere-lemon)':      {'ATTACKATDAWN': 'LXFOPVEFRNHR'},
    'enc(vigenere-key)':        {'hello': 'rijvs'},
    'enc(vigenère_key)':        {'Hello World': 'Rijvs Uyvjn'},
    'enc-dec(vigenere-secret)': ['hello world', 'ATTACK AT DAWN', 'Test 1234!'],
}
__examples5__ = {
    'enc(gronsfeld)':             None,
    'enc(gronsfeld-cipher-12a)':  None,
    'enc(gronsfeld-31415)':       {'ATTACKATDAWN': 'DUXBHNBXEFZO'},
    'enc(gronsfeld_0123)':        {'Hello World': 'Hfnoo Xqule'},
    'dec(gronsfeld-cipher-31415)': {'DUXBHNBXEFZO': 'ATTACKATDAWN'},
    'enc-dec(gronsfeld-0|gronsfeld-12345|gronsfeld-9)': ['hello world', 'ATTACK AT DAWN', 'Test 1234!'],
}
__examples6__ = {
    'enc(porta)':               None,
    'enc(porta-fortification)': {'DEFENDTHEEASTWALLOFTHECASTLE': 'SYNNJSCVRNRLAHUTUKUCVRYRLANY'},
    'dec(porta_cipher-fortification)': {'SYNNJSCVRNRLAHUTUKUCVRYRLANY': 'DEFENDTHEEASTWALLOFTHECASTLE'},
    'enc(porta-key)':           {'Hello World': 'Ztxqm Kjcxv'},
    'enc-dec(porta-secret)':    ['hello world', 'ATTACK AT DAWN', 'Test 1234!'],
}
__guess1__ = ["autoclave-key", "autoclave-password", "autoclave-secret"]
__guess2__ = ["beaufort-key", "beaufort-password", "beaufort-secret"]
__guess3__ = ["trithemius"]
__guess4__ = ["vigenere-key", "vigenere-password", "vigenere-secret"]
__guess5__ = ["gronsfeld-1234", "gronsfeld-12345", "gronsfeld-123456"]
__guess6__ = ["porta-key", "porta-password", "porta-secret"]


bchar = lambda c, k, i, d=False: (LC if (b := c in LC) else UC)[(ord(k[i % len(k)]) - ord('a') - \
                                                                 (ord(c) - ord("Aa"[b]))) % 26]
vchar = lambda c, k, i, d=False: (LC if (b := c in LC) else UC)[(ord(c) - ord("Aa"[b]) + \
                                                                 [1, -1][d] * (ord(k[i % len(k)]) - ord('a'))) % 26]


def pchar(c, k, i, d=False):
    """ Porta: the key letters pairs (AB, CD, ..., YZ) select one of 13 reciprocal alphabets swapping the halves A-M
         and N-Z ; hence, decoding is the same as encoding. """
    alph, s, x = LC if c in LC else UC, (ord(k[i % len(k)]) - ord('a')) // 2, ord(c.lower()) - ord('a')
    return alph[13 + (x + s) % 13 if x < 13 else (x - 13 - s) % 13]


def __make(enc, char_func, key_stream=False, key_desc="alphabetic"):
    def _code(decode=False):
        def _wrapper(key):
            def _subwrapper(text, errors="strict"):
                if not (k := key.lower()) or not k.isalpha():
                    raise LookupError(f"Bad parameter for encoding '{enc}': key must be a non-empty {key_desc} string")
                if key_stream and not decode:
                    k += "".join(c.lower() for c in ensure_str(text) if c in LC or c in UC)
                result, i = [], 0
                if key_stream and decode:
                    k = list(k)
                for c in ensure_str(text):
                    if c in LC or c in UC:
                        result.append(dc := char_func(c, k, i, decode))
                        if key_stream and decode:
                            k.append(dc.lower())
                        i += 1
                    else:
                        result.append(c)
                return (r := "".join(result)), len(r)
            return _subwrapper
        return _wrapper
    return _code(), _code(True)


def _crack(cipher):
    """ Make the crack function of a polyalphabetic substitution (Beaufort, Gronsfeld or Vigenere): for each key length,
         each key letter is the shift that distributes the corresponding letters the most as in a text (the classic
         attack of the Vigenere cipher, by frequency analysis of each column), the best keys being then refined letter
         by letter with the trigrams of the whole output. """
    def crack(text, max_key_length=None, deadline=None):
        letters = [ord(c) - 97 for c in ensure_str(text).lower() if "a" <= c <= "z"]
        # a Beaufort letter is the key letter minus the plaintext letter, unlike a Vigenere letter (the plaintext
        #  letter plus the key letter) ; a Gronsfeld key is made of digits, that is, of shifts from 0 to 9
        plain = (lambda c, s: (s - c) % 26) if cipher == "beaufort" else (lambda c, s: (c - s) % 26)
        shifts = range(10) if cipher == "gronsfeld" else range(26)
        decode = lambda key: "".join(chr(97 + plain(c, key[i % len(key)])) for i, c in enumerate(letters))
        keys = []
        for k in range(1, min(max_key_length or 20, max(1, len(letters) // 2)) + 1):
            key = []
            for i in range(k):
                counts = Counter(letters[i::k])
                key.append(max(shifts, key=lambda s: sum(n * LETTER_FREQUENCIES[plain(c, s)]
                                                         for c, n in counts.items())))
            if (key := period(key)) not in keys:
                keys.append(key)
            if expired(deadline):
                break
        # the frequency analysis of a column can miss its shift when the column holds few letters (e.g. "rpinbow"
        #  instead of "rainbow"), hence the best keys are refined letter by letter with the trigrams of the output
        keys.sort(key=lambda key: -_trigrams(decode(key)))
        for key in keys[:3]:
            best, improved = _trigrams(decode(key)), True
            while improved and not expired(deadline):
                improved = False
                for i in range(len(key)):
                    for s in shifts:
                        if s != key[i] and (score := _trigrams(decode(key[:i] + [s] + key[i+1:]))) > best:
                            best, key[i], improved = score, s, True
        for key in keys:
            yield f"{cipher}-" + "".join(str(s) if cipher == "gronsfeld" else chr(97 + s) for s in key)
    return crack


add("autoclave", *__make("autoclave", vchar, True), r"auto(?:clave|key)(?:[-_]cipher)?(?:[-_]([a-zA-Z]+))?$",
    examples=__examples1__, guess=__guess1__, penalty=.1)

add("beaufort", *__make("beaufort", bchar), r"beaufort(?:[-_]cipher)?(?:[-_]([a-zA-Z]+))?$",
    examples=__examples2__, guess=__guess2__, penalty=.1, crack=_crack("beaufort"))

enc, dec = __make("trithemius", vchar)
def __gronsfeld(f):
    """ Turn the digits of the key into the letters with the same shift (0 to 9 into a to j), a key made of digits being
         given as an integer by the codec name pattern. """
    def _wrapper(key=None):
        key = "" if key is None else str(key)
        return f(key.translate(str.maketrans(DG, LC[:10])) if key.isdigit() else "")
    return _wrapper


add("gronsfeld", *map(__gronsfeld, __make("gronsfeld", vchar, key_desc="numeric")),
    r"gronsfeld(?:[-_]cipher)?(?:[-_]([0-9]+))?$", examples=__examples5__, guess=__guess5__, penalty=.1,
    crack=_crack("gronsfeld"))

add("porta", *__make("porta", pchar), r"porta(?:[-_]cipher)?(?:[-_]([a-zA-Z]+))?$",
    examples=__examples6__, guess=__guess6__, penalty=.1)

add("trithemius", enc(k := "ABCDEFGHIJKLMNOPQRSTUVWXYZ"), dec(k), r"trithemius(?:[-_]cipher)?$",
    examples=__examples3__, guess=__guess3__, penalty=.1)

add("vigenere", *__make("vigenere", vchar), r"vigen[eè]re(?:[-_]cipher)?(?:[-_]([a-zA-Z]+))?$",
    examples=__examples4__, guess=__guess4__, penalty=.1, crack=_crack("vigenere"))

