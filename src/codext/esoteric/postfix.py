# -*- coding: UTF-8 -*-
"""Postfix Codec - Reverse Polish Notation calculator content encoding.

This is a tiny calculator working with Reverse Polish Notation (RPN), i.e. a postfix notation: a number is pushed onto
 the stack, the operators "+", "-" and "*" pop two values (the second operand first, e.g. "7 2 -" gives 5) and push the
 result, and "." pops a value and outputs it as a character. Encoding generates a program that prints the text (as
 UTF-8), each byte being pushed then printed, or, with the "-add-N", "-sub-N" and "-mul-N" variants, pushed as the
 result of an operation with the number N (e.g. "92 7 + ." for "c" with "-add-7", the multiplication giving the
 quotient, then the remainder added, e.g. "14 7 * 1 + ." with "-mul-7") ; decoding runs the program (whatever the
 variant) and returns its output.

When decoding, the tokens are separated by whitespace and the numbers may be negative (e.g. "-4 7 + ."). An invalid
 token, an operator lacking its operands or outputting a value out of the range of a byte is an error ; with a
 non-strict errors handling, an invalid token is handled as such, the program stops when an operand is lacking and the
 value is output modulo 256.

This codec:
- en/decodes strings from str to str
- en/decodes strings from bytes to bytes
- decodes file content to str (read)
- encodes file content from str to bytes (write)
"""
import re

from ..__common__ import *


__examples__ = {
    'enc(postfix|rpn)':      {'': "", 'Hi': "72 . 105 ."},
    'enc(postfix-add-7)':    {'c': "92 7 + .", '\x03': "-4 7 + ."},
    'enc(postfix-sub-7)':    {'c': "106 7 - ."},
    'enc(postfix-mul-7)':    {'c': "14 7 * 1 + .", '\x03': "0 7 * 3 + ."},
    'enc(postfix-mul-0)':    {'c': None},
    'dec(postfix)':          {
        '84 . 104 . 105 . 115 . 32 . 105 . 115 . 32 . 97 . 32 . 116 . 101 . 115 . 116 .': "This is a test",
        '72 .\n105 .':        "Hi",
        '-4 7 + . 7 3 - .':   "\x03\x04",
        '2 3 4 * + .':        "\x0e",
        '':                   "",
        '72 x .':             None,
        '72 + .':             None,
        '.':                  None,
        '256 .':              None,
        '1 2 - .':            None,
    },
    'enc-dec(postfix)':        ["", "Hello World!", "@random{256}", "Café, ñandú & 10€", "\x00a\x00"],
    'enc-dec(postfix-add-7)':  ["Hello World!", "@random{256}"],
    'enc-dec(postfix-sub-42)': ["Hello World!", "@random{256}"],
    'enc-dec(rpn-mul-16)':     ["Hello World!", "@random{256}"],
}
__guess__ = ["postfix"]


_OPERATIONS = {'+': lambda a, b: a + b, '-': lambda a, b: a - b, '*': lambda a, b: a * b}


def postfix_encode(op=None, n=None):
    n = int(n or 0)
    if op == "mul" and n == 0:
        raise LookupError("Bad parameter for encoding 'postfix': cannot multiply by 0")
    def encode(text, errors="strict"):
        tokens = []
        for c in b(text):
            if op == "add":
                tokens.append(f"{c - n} {n} +")
            elif op == "sub":
                tokens.append(f"{c + n} {n} -")
            elif op == "mul":
                tokens.append(f"{c // n} {n} * {c % n} +")
            else:
                tokens.append(str(c))
            tokens.append(".")
        return (r := " ".join(tokens)), len(r)
    return encode


def postfix_decode(*args):
    def decode(text, errors="strict"):
        _h, stack, out = handle_error("postfix", errors, decode=True, kind="token"), [], bytearray()
        _ho = handle_error("postfix", errors, decode=True, kind="output of value")
        for m in re.finditer(r"\S+", ensure_str(text)):
            t, pos = m.group(), m.start()
            if re.fullmatch(r"-?\d+", t):
                stack.append(int(t))
            elif t in _OPERATIONS or t == ".":
                # an operator lacking its operands ends the program
                if len(stack) < (1 if t == "." else 2):
                    handle_error("postfix", errors, decode=True, kind="operator")(t, pos)
                    break
                if t == ".":
                    if not 0 <= (v := stack.pop()) <= 255:
                        # with a non-strict errors handling, the value is output modulo 256
                        _ho(str(v), pos)
                    out.append(v % 256)
                else:
                    a = stack.pop()
                    stack.append(_OPERATIONS[t](stack.pop(), a))
            else:
                _h(t, pos)
        return (r := ensure_str(bytes(out))), len(r)
    return decode


# while guessing, a bonus is given for an input made of numbers and operators only, ending with an output
_program = lambda o, *a: re.fullmatch(r"\s*(?:(?:-?\d+|[-+*.])\s+)*\.\s*", o.text) is not None
add("postfix", postfix_encode, postfix_decode, r"^(?:postfix|rpn)(?:[-_](add|sub|mul)[-_]?(\d+))?$",
    len_charset=15, printables_rate=1., expansion_factor=(8., .13), bonus_func=_program, examples=__examples__,
    guess=__guess__)
