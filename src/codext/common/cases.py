# -*- coding: UTF-8 -*-
"""Case Codecs - simple string case manipulations.

These are case-related codecs for manipulating strings, for use with other codecs in encoding/decoding chains:

- uppercase, lowercase, capitalize, title and swapcase, whose decoding applies the reverse operation (as far as
   possible, as the original case is lost) ; while guessing, the first four ones are only considered for an input that
   they can produce (e.g. not a mixed-case input for uppercase)
- camelcase, pascalcase, slugify (or kebab case), snakecase and screaming snake case, which only encode, as the
   separators between the words are lost
- casebits, which only encodes, converting the case of the letters of a mixed-case text to bits (lowercase as 0 and
   uppercase as 1, or the opposite with "casebits-inv"), keeping the whitespaces (e.g. the spaces between the words) and ignoring the other characters, as the
   letters themselves are lost

These codecs:
- en/decodes strings from str to str
- en/decodes strings from bytes to bytes
- decodes file content to str (read)
- encodes file content from str to bytes (write)
"""
import re

from ..__common__ import add, ensure_str


pascal = lambda i, e="strict": ("".join(x.capitalize() for x in re.findall(r"[0-9a-z]+", i.lower())), len(i))
add("camelcase", lambda i, e="strict": uncapitalize(pascal(i, e)[0]), None, r"^camel(?:[-_]?case)?$")
add("pascalcase", pascal, None, r"^pascal(?:[-_]?case)?$")

capitalize = lambda i, e="strict": (i.capitalize(), len(i))
uncapitalize = lambda i, e="strict": (i[0].lower() + i[1:] if len(i) > 0 else "", len(i))
add("capitalize", capitalize, uncapitalize, penalty=.2, reversible=True)

lowercase, uppercase = lambda i, e="strict": (i.lower(), len(i)), lambda i, e="strict": (i.upper(), len(i))
add("uppercase", uppercase, lowercase, r"^upper(?:case)?$", penalty=.2, reversible=True)
add("lowercase", lowercase, uppercase, r"^lower(?:case)?$", penalty=.2, reversible=True)

slugify = lambda i, e="strict", d="-": (re.sub(r"[^0-9a-z]+", d, i.lower()).strip(d), len(i))
add("slugify", lambda i, e="strict": slugify(i, e), None, r"^(?:slug(?:ify)?|(?:dash|kebab)(?:[-_]?case)?)$")
add("snakecase", lambda i, e="strict": slugify(i, e, "_"), None, r"^snake(?:[-_]?case)?$")
add("screamingsnakecase", lambda i, e="strict": slugify(i, e, "_").upper(), None, r"^screaming[-_]snake(?:[-_]?case)?$")

swapcase = lambda i, e="strict": (i.swapcase(), len(i))
add("swapcase", swapcase, swapcase, r"^(?:(?:flip|swap)(?:[-_]?case)?|invert(?:case)?)$", penalty=.2)

title = lambda i, e="strict": (i.title(), len(i))
untitle = lambda i, e="strict": (" ".join(w[0].lower() + w[1:] if len(w) > 0 else "" for w in i.split()), len(i))
add("title", title, untitle, penalty=.2, reversible=True)


def casebits_encode(inv=""):
    bits = "10" if inv else "01"
    def encode(text, errors="strict"):
        t = ensure_str(text)
        return "".join(c if c.isspace() else bits[c.isupper()] for c in t if c.isspace() or c.lower() != c.upper()), \
               len(t)
    return encode


add("casebits", casebits_encode, None, r"^case[-_]?(?:to[-_]?|2)?bits?(?:[-_](inv(?:erted)?))?$")
