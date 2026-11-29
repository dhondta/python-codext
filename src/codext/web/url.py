# -*- coding: UTF-8 -*-
"""URL Codec - urlencode content encoding.

Percent-encoding (RFC 3986), commonly called URL encoding, writes the characters that are not allowed or reserved in a
 URL as "%" followed by the two hexadecimal digits of the byte. This codec encodes every character but the letters,
 digits, "_" and "-" (and the characters beyond Latin-1, left as is) ; decoding is case-insensitive and decodes any
 token "%xx" (e.g. "%41" for "A", although "A" is never encoded), while a "%" that does not start a token (e.g. in
 "100%") is left as is.

The "-double" variant handles double encoding, as found when an already encoded string is encoded again (e.g. "%2520"
 for a space, "%25" being the encoded "%", as in path traversal payloads such as "..%252f") : it encodes twice and
 decodes twice. As the "%" of a single encoded string is only encoded once, decoding it twice gives the same result as
 decoding it once (e.g. "%20" gives " " either way), unless it holds a literal "%" followed by two hexadecimal digits
 (e.g. "100%2541" gives "100%41" with "url", but "100A" with "url-double").

This codec:
- en/decodes strings from str to str
- en/decodes strings from bytes to bytes
- decodes file content to str (read)
- encodes file content from str to bytes (write)

Reference: https://datatracker.ietf.org/doc/html/rfc3986#section-2.1
"""
from ..__common__ import *


__examples__ = {
    'enc(url|urlencode)': {'?=this/is-a_test/../': "%3F%3Dthis%2Fis-a_test%2F%2E%2E%2F"},
    'dec(url|urlencode)': {'test/test%2etxt': "test/test.txt", 'test%2ftest.txt': "test/test.txt",
                           '%54%65%73%74 100%': "Test 100%", '%zz%4': "%zz%4"},
    'enc(url-double|urlencode_double)': {
        '?=this/is a_test/../': "%253F%253Dthis%252Fis%2520a_test%252F%252E%252E%252F"},
    'dec(url-double|urlencode-double)': {'..%252f..%252fetc%252Fpasswd': "../../etc/passwd",
                                         '%2541%20%41 100%': "A A 100%"},
    'enc-dec(url|url-double)': ["", "test", "?=this/is-a_test/../", "100%41 %%25", "@random{256}"],
}
__guess__ = ["url", "url-double"]


SAFE = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-"
# any "%" followed by two hexadecimal digits (case-insensitive) is a token, whatever the character it stands for (e.g.
#  "%41" for "A", although "A" is never encoded)
TOKEN = re.compile(r"%([0-9A-Fa-f]{2})")


def _encode(text):
    # the characters beyond Latin-1 (not holding in a single byte) are left as is
    return "".join(c if c in SAFE or ord(c) > 255 else f"%{ord(c):02X}" for c in text)


def _decode(text):
    # a "%" that does not start a token (e.g. "100%" or "%zz") is left as is
    return TOKEN.sub(lambda m: chr(int(m.group(1), 16)), text)


def url_encode(double=""):
    def encode(text, errors="strict"):
        r = _encode(text)
        return (_encode(r) if double else r), len(text)
    return encode


def url_decode(double=""):
    def decode(text, errors="strict"):
        r = _decode(text)
        return (_decode(r) if double else r), len(text)
    return decode


add("url", url_encode, url_decode, ignore_case="decode", no_error=True, pattern=r"^url(?:encode)?(?:[-_](double))?$",
    printables_rate=1., expansion_factor=(2., 1.))

