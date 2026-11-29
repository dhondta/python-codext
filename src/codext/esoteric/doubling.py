# -*- coding: UTF-8 -*-
"""Doubling Machine Codec - toy accumulator machine content encoding.

The doubling machine is a toy machine with a single accumulator, starting at 0, and four commands: "*" (double the
 accumulator), "+" (add one to it), "z" (reset it to 0) and "." (output it as a character, without changing it).
 Encoding generates a program that prints the text (as UTF-8), each byte being built from a reset accumulator by
 doubling it for each of its bits (from the most significant one) and adding one for the bits set (e.g. "z*+*+**." for
 12) ; decoding runs the program and returns its output.

When decoding, the commands may be separated by whitespace. Other characters, as well as outputting an accumulator
 greater than 255, are errors ; with a non-strict errors handling, the accumulator is then output modulo 256.

This codec:
- en/decodes strings from str to str
- en/decodes strings from bytes to bytes
- decodes file content to str (read)
- encodes file content from str to bytes (write)
"""
import re

from ..__common__ import *


__examples__ = {
    'enc(doubling-machine|doubling)': {'': "", 'Hi': "z*+***+***.z*+*+**+***+.", '\x00': "z."},
    'dec(doubling-machine)':          {
        'z*+**+**+**.z*+*+**+***.z*+*+**+***+.z*+*+*+***+*+.z*+*****.z*+*+**+***+.z*+*+*+***+*+.z*+*****.z*+*+*****'
        '+.z*+*****.z*+*+*+**+**.z*+*+***+**+.z*+*+*+***+*+.z*+*+*+**+**.':
            "This is a test",
        'z*+***+***.\nz*+*+**+***+.': "Hi",
        '+*+*+*+*+*+.+.':           "?@",
        '*.':                       "\x00",
        '':                         "",
        'z*+***+***x.':             None,
        'z*+********.':             None,
    },
    'enc-dec(doubling-machine)':      ["", "Hello World!", "@random{256}", "Café, ñandú & 10€", "\x00a\x00"],
}
__guess__ = ["doubling-machine"]


def doubling_encode(text, errors="strict"):
    r = "".join("z" + "".join("*+" if bit == "1" else "*" for bit in (bin(c)[2:] if c else "")) + "." for c in b(text))
    return r, len(r)


def doubling_decode(text, errors="strict"):
    _h, acc, out = handle_error("doubling-machine", errors, decode=True), 0, bytearray()
    _ho = handle_error("doubling-machine", errors, decode=True, kind="output of accumulator")
    for i, c in enumerate(ensure_str(text)):
        if c == "*":
            acc *= 2
        elif c == "+":
            acc += 1
        elif c == "z":
            acc = 0
        elif c == ".":
            if acc > 255:
                # with a non-strict errors handling, the accumulator is output modulo 256
                _ho(str(acc), i)
            out.append(acc % 256)
        elif not c.isspace():
            _h(c, i)
    return (r := ensure_str(bytes(out))), len(r)


# while guessing, a bonus is given for an input made of commands only and ending with an output
_program = lambda o, *a: re.fullmatch(r"[z*+.\s]*\.\s*", o.text) is not None
add("doubling-machine", doubling_encode, doubling_decode, r"^doubling(?:[-_]?machine)?$", len_charset=4,
    printables_rate=1., expansion_factor=(8., .13), bonus_func=_program, examples=__examples__,
    guess=__guess__)
