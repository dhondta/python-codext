# -*- coding: UTF-8 -*-
"""Tiny VM Codec - toy stack machine content encoding.

Tiny VM is a toy stack machine whose program is a sequence of bytes, written in hexadecimal, with four opcodes: 01 nn
 (PUSH the byte nn onto the stack), 02 (OUT: pop a byte and append it to the output), 03 (ADD: pop a, pop b, push
 (a + b) mod 256) and 04 (XOR: pop a, pop b, push a XOR b). Encoding generates a program that prints the text (as UTF-8),
 each byte being pushed then printed, or, with the "-add-N" and "-xor-N" variants, pushed as the result of an addition
 or of a XOR with the key N (from 0 to 255) ; decoding runs the program (whatever the variant) and returns its output.

When decoding, the hexadecimal digits may be uppercase and separated by whitespace. With a non-strict errors handling,
 invalid characters are handled as such, while an unknown opcode or an instruction lacking its operands (e.g. popping
 from an empty stack) stops the program.

This codec:
- en/decodes strings from str to str
- en/decodes strings from bytes to bytes
- decodes file content to str (read)
- encodes file content from str to bytes (write)
"""
import re

from ..__common__ import *


__examples__ = {
    'enc(tiny-vm|tinyvm)':  {'': "", 'Hi': "014802016902"},
    'enc(tiny-vm-xor-90)':  {'c': "0139015a0402"},
    'enc(tiny-vm-add-1)':   {'c': "016201010302"},
    'enc(tiny-vm-xor-256)': {'c': None},
    'dec(tiny-vm)':         {
        '015402016802016902017302012002016902017302012002016102012002017402016502017302017402': "This is a test",
        '01 48 02 01 69 02':  "Hi",
        '0148\n0169\n0202':   "iH",
        '016201FF0302':       "a",
        '':                   "",
        '01':                 None,
        '02':                 None,
        '014803':             None,
        '0148050102':         None,
        '014802x':            None,
        '014802016':          None,
    },
    'enc-dec(tiny-vm)':        ["", "Hello World!", "@random{256}", "Café, ñandú & 10€", "\x00a\x00"],
    'enc-dec(tiny-vm-xor-90)': ["Hello World!", "@random{256}"],
    'enc-dec(tiny-vm-add-200)': ["Hello World!", "@random{256}"],
}
__guess__ = ["tiny-vm"]


PUSH, OUT, ADD, XOR = 1, 2, 3, 4


def tinyvm_encode(op=None, key=None):
    key = int(key or 0)
    if key > 255:
        raise LookupError(f"Bad parameter for encoding 'tiny-vm': key {key} is not a byte")
    def encode(text, errors="strict"):
        prg = bytearray()
        for c in b(text):
            if op == "add":
                prg += bytes([PUSH, (c - key) % 256, PUSH, key, ADD])
            elif op == "xor":
                prg += bytes([PUSH, c ^ key, PUSH, key, XOR])
            else:
                prg += bytes([PUSH, c])
            prg.append(OUT)
        return (r := prg.hex()), len(r)
    return encode


def tinyvm_decode(*args):
    def decode(text, errors="strict"):
        _h, digits, pos = handle_error("tiny-vm", errors, decode=True), "", []
        for i, c in enumerate(ensure_str(text)):
            if c in "0123456789abcdefABCDEF":
                digits += c
                pos.append(i)
            elif not c.isspace():
                _h(c, i)
        if len(digits) % 2:
            _h(digits[-1], pos[-1])
            digits = digits[:-1]
        prg, stack, out, i = bytes.fromhex(digits), [], bytearray(), 0
        _hi = handle_error("tiny-vm", errors, decode=True, kind="instruction")
        while i < len(prg):
            op, need = prg[i], {PUSH: 0, OUT: 1, ADD: 2, XOR: 2}.get(prg[i])
            # an unknown opcode, a PUSH lacking its operand or popping from a too small stack ends the program
            if need is None or op == PUSH and i + 1 >= len(prg) or len(stack) < need:
                _hi(prg[i:i+2].hex(), pos[2 * i])
                break
            if op == PUSH:
                stack.append(prg[i + 1])
                i += 1
            elif op == OUT:
                out.append(stack.pop())
            else:
                a, b = stack.pop(), stack.pop()
                stack.append((a + b) % 256 if op == ADD else a ^ b)
            i += 1
        return (r := ensure_str(bytes(out))), len(r)
    return decode


# while guessing, a bonus is given for an input made of instructions only (a byte to be pushed, or another opcode)
_PROGRAM = re.compile(r"(?:01[0-9a-f]{2}|0[2-4])+")
_program = lambda o, *a: _PROGRAM.fullmatch(re.sub(r"\s", "", o.text).lower()) is not None
add("tiny-vm", tinyvm_encode, tinyvm_decode, r"^tiny[-_]?vm(?:[-_](add|xor)[-_]?(\d{1,3}))?$", len_charset=16,
    len_multiple=2, printables_rate=1., expansion_factor=(6., .1), bonus_func=_program,
    examples=__examples__, guess=__guess__)
