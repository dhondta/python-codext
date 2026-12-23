#!/usr/bin/env python
# -*- coding: UTF-8 -*-
"""Base codecs tests.

"""
import codext
import sys
from unittest import TestCase

from codext.__common__ import *
from codext.base._base import _generate_charset
from codext.base.baseN import base, main2, main32, main64url


class TestCodecsBase(TestCase):
    def setUp(self):
        global STR
        STR = "this is a test"
    
    def test_new_base_codec(self):
        for i in [0, 1, 256]:
            self.assertRaises(ValueError, _generate_charset, i)
        b10 = lambda *a: "0123456789"
        base(b10, "base10")
        B10 = "2361031878030638688519054699098996"
        self.assertEqual(codecs.encode(STR, "base10"), B10)
        self.assertEqual(codecs.encode(b(STR), "base10"), b(B10))
        self.assertEqual(codecs.decode(B10, "base10"), STR)
        self.assertEqual(codecs.decode(b(B10), "base10"), b(STR))
        self.assertRaises(ValueError, base, 1, "test")
        b11 = "0123456789a"
        base(b11, "base11")
        B11 = "113342054335735319526632a26972419"
        self.assertEqual(codecs.encode(STR, "base11"), B11)
        self.assertEqual(codecs.decode(B11, "base11"), STR)
        self.assertRaises(ValueError, base, object(), "test")
        self.assertIsNone(base({'': "01234"}, r"^base5(test)?$"))
        self.assertIsNotNone(codecs.encode(STR, "base5test"))
        self.assertRaises(ValueError, base, {'': "01234"}, "base5-test", pow2=True)
        self.assertEqual("", codecs.decode("", "base5test"))
    
    def test_codec_base1(self):
        C = "A"
        for i in range(3):
            self.assertIsNotNone(codecs.encode(i * C, "base1"))
        self.assertRaises(ValueError, codecs.encode, 4 * C, "unary")
        self.assertEqual(codecs.decode("AAAAA", "base1"), "\x05")
    
    def test_codec_base2(self):
        STR = "test"
        B2 = "01110100011001010111001101110100"
        self.assertEqual(codecs.encode(STR, "base2"), B2)
        self.assertEqual(codecs.encode(b(STR), "base2"), b(B2))
        self.assertEqual(codecs.decode(B2, "base2"), STR)
        self.assertEqual(codecs.decode(b(B2), "base2"), b(STR))
        B2 = "10001011100110101000110010001011"
        self.assertEqual(codecs.encode(STR, "base2-inv"), B2)
        self.assertEqual(codecs.decode(B2, "base2-inv"), STR)
        B2 = "abbbabaaabbaabababbbaabbabbbabaa"
        self.assertEqual(codecs.encode(STR, "base2-ab"), B2)
        self.assertEqual(codecs.decode(B2, "base2-ab"), STR)
        B2 = "CDDDCDCCCDDCCDCDCDDDCCDDCDDDCDCC"
        self.assertEqual(codecs.encode(STR, "base2-CD"), B2)
        self.assertEqual(codecs.decode(B2, "base2-CD"), STR)
        B2 = "34443433344334343444334434443433"
        self.assertEqual(codecs.encode(STR, "base2-34"), B2)
        self.assertEqual(codecs.decode(B2, "base2-34"), STR)
        # longer sentence, with and without space-separated bytes: must be decoded and guessed
        STR3 = "This is some ASCII text, and I like it very much."
        B2 = " ".join(format(ord(c), "08b") for c in STR3)
        self.assertTrue(B2.startswith("01010100 01101000 01101001 01110011 00100000"))
        for s in [B2, B2.replace(" ", "")]:
            self.assertEqual(codecs.decode(s, "base2"), STR3)
            self.assertEqual(codecs.decode(b(s), "base2"), b(STR3))
            self.assertEqual(codext.guess(s), {('base2', ): STR3})

    def test_codec_base3(self):
        STR = "test"
        B3 = "23112113223321323322"
        self.assertEqual(codecs.encode(STR, "base3"), B3)
        self.assertEqual(codecs.encode(b(STR), "base3"), b(B3))
        self.assertEqual(codecs.decode(B3, "base3"), STR)
        self.assertEqual(codecs.decode(b(B3), "base3"), b(STR))
        B3 = "21332331221123121122"
        self.assertEqual(codecs.encode(STR, "base3-inv"), B3)
        self.assertEqual(codecs.decode(B3, "base3-inv"), STR)
        B3 = "bcaabaacbbccbacbccbb"
        self.assertEqual(codecs.encode(STR, "base3-abc"), B3)
        self.assertEqual(codecs.decode(B3, "base3-abc"), STR)
        self.assertRaises(LookupError, codecs.encode, "test", "base3-ab")
        self.assertRaises(LookupError, codecs.encode, "test", "base3-abcd")
    
    def test_codec_base4(self):
        STR = "test"
        B4 = "2421232224142421"
        self.assertEqual(codecs.encode(STR, "base4"), B4)
        self.assertEqual(codecs.encode(b(STR), "base4"), b(B4))
        self.assertEqual(codecs.decode(B4, "base4"), STR)
        self.assertEqual(codecs.decode(b(B4), "base4"), b(STR))
        B4 = "3134323331413134"
        self.assertEqual(codecs.encode(STR, "base4-inv"), B4)
        self.assertEqual(codecs.decode(B4, "base4-inv"), STR)
        B4 = "bdbabcbbbdadbdba"
        self.assertEqual(codecs.encode(STR, "base4-abcd"), B4)
        self.assertEqual(codecs.decode(B4, "base4-abcd"), STR)
        self.assertRaises(LookupError, codecs.encode, "test", "base4-abc")
        self.assertRaises(LookupError, codecs.encode, "test", "base4-abcde")
    
    def test_codec_base8(self):
        STR = "test"
        B8 = "dfagcfgddfa====="
        self.assertEqual(codecs.encode(STR, "base8"), B8)
        self.assertEqual(codecs.encode(b(STR), "base8"), b(B8))
        self.assertEqual(codecs.decode(B8, "base8"), STR)
        self.assertEqual(codecs.decode(b(B8), "base8"), b(STR))
        B8 = "echbfcbeech====="
        self.assertEqual(codecs.encode(STR, "base8-inv"), B8)
        self.assertEqual(codecs.decode(B8, "base8-inv"), STR)
        B8 = "35062563350====="
        self.assertEqual(codecs.encode(STR, "base8-01234567"), B8)
        self.assertEqual(codecs.decode(B8, "base8-01234567"), STR)
        self.assertRaises(LookupError, codecs.encode, "test", "base8-0123456")
        self.assertRaises(LookupError, codecs.encode, "test", "base8-012345678")

    def test_codec_base10(self):
        B10 = "2361031878030638688519054699098996"
        self.assertEqual(codecs.encode(STR, "base10"), B10)
        self.assertEqual(codecs.encode(b(STR), "base10"), b(B10))
        self.assertEqual(codecs.decode(B10, "base10"), STR)
        self.assertEqual(codecs.decode(b(B10), "base10"), b(STR))
        for alias in ["int", "integer", "dec", "decimal"]:
            self.assertEqual(codecs.encode(STR, alias), B10)
            self.assertEqual(codecs.decode(B10, alias), STR)
        # leading null bytes must be preserved as leading '0' characters
        self.assertEqual(codecs.encode("\x00abc", "base10"), "06382179")
        self.assertEqual(codecs.encode("\x00", "base10"), "0")
        self.assertEqual(codecs.encode("\x00\x00abc", "base10"), "006382179")
        self.assertEqual(codecs.decode("06382179", "base10"), "\x00abc")
        self.assertEqual(codecs.decode("00", "base10"), "\x00\x00")
        self.assertEqual(codecs.encode(b("\x00abc"), "base10"), b("06382179"))
        self.assertEqual(codecs.decode(b("06382179"), "base10"), b("\x00abc"))
        # a value whose big integer ends in a 0xe nibble must survive decoding
        self.assertEqual(codecs.decode(codecs.encode(b"d\xc6\xfe", "base10"), "base10"), b"d\xc6\xfe")
        # large inputs must not hit the int<->str conversion digit limit
        for data in [b"\x00\xff\xfe", b"\x00\x00", b"\x2a" * 2048]:
            self.assertEqual(codecs.decode(codecs.encode(data, "base10"), "base10"), data)

    def test_codec_base16(self):
        B16 = "7468697320697320612074657374"
        self.assertEqual(codecs.encode(STR, "base16"), B16)
        self.assertEqual(codecs.encode(b(STR), "base16"), b(B16))
        self.assertEqual(codecs.decode(B16, "base16"), STR)
        self.assertEqual(codecs.decode(b(B16), "base16"), b(STR))
        B16 += "?"
        self.assertRaises(ValueError, codecs.decode, B16, "base16")
        self.assertEqual(codecs.decode(B16, "base16", "ignore"), STR)
        self.assertEqual(codecs.decode(B16, "base16", "replace"), STR + "\x00")
        self.assertRaises(ValueError, codecs.decode, B16, "base16", "BAD")
        STR2 = "=:;"
        B16_1 = "3d3a3b"
        B16_2 = "3D3A3B"
        B16_3 = "3D3a3B"  # mixed case: should fail
        self.assertEqual(codecs.encode(STR2, "hex"), B16_2)
        self.assertEqual(codecs.decode(B16_1, "hex"), STR2)
        self.assertEqual(codecs.decode(B16_2, "hex"), STR2)
        self.assertRaises(ValueError, codecs.decode, B16_3, "hex")
        # longer sentence (uppercase digits): must be decoded and guessed
        STR3 = "Hey! This is an example of base16 encoding."
        B16_4 = "48657921205468697320697320616E206578616D706C65206F662062617365313620656E636F64696E672E"
        self.assertEqual(codecs.decode(B16_4, "base16"), STR3)
        self.assertEqual(codecs.decode(B16_4.lower(), "base16"), STR3)
        self.assertEqual(codext.guess(B16_4), {('base16', ): STR3})
        self.assertEqual(codext.guess(B16_4.lower()), {('base16', ): STR3})
        # space-separated bytes (e.g. as given by a hex dump): must be decoded and guessed
        STR4 = "This is some ASCII text, and I like it very much."
        B16_5 = " ".join(format(ord(c), "02X") for c in STR4)
        self.assertTrue(B16_5.startswith("54 68 69 73 20 69 73 20 73 6F 6D 65") and B16_5.endswith(" 63 68 2E"))
        for s in [B16_5, B16_5.lower()]:
            self.assertEqual(codecs.decode(s, "base16"), STR4)
            self.assertEqual(codecs.decode(b(s), "base16"), b(STR4))
            self.assertEqual(codext.guess(s), {('base16', ): STR4})

    def test_codec_base32(self):
        for b32, enc in zip(["ORUGS4ZANFZSAYJAORSXG5A=", "qtwg1h3ypf31yajyqt1zg7y=", "EHK6ISP0D5PI0O90EHIN6T0=",
                             "fjn6kwt0e5tk0s90fjkr6x0=", "EHM6JWS0D5SJ0R90EHJQ6X0=",
                             "gjn8kws1f7sk1rb1gjkq8x1="],
                            ["base32", "zbase32", "base32-hex", "geohash", "crockford", "base32-nano"]):
            self.assertEqual(codecs.encode(STR, enc), b32)
            self.assertEqual(codecs.encode(b(STR), enc), b(b32))
            self.assertEqual(codecs.decode(b32, enc), STR)
            self.assertEqual(codecs.decode(b(b32), enc), b(STR))
            self.assertRaises(ValueError, codecs.decode, b32.rstrip("="), enc)
            self.assertRaises(ValueError, codecs.decode, b32.rstrip("="), enc, "BAD")
        # longer sentence: must be decoded and guessed
        STR3 = "Hey! This is an example of base32 encoding."
        B32 = "JBSXSIJAKRUGS4ZANFZSAYLOEBSXQYLNOBWGKIDPMYQGEYLTMUZTEIDFNZRW6ZDJNZTS4==="
        self.assertEqual(codecs.decode(B32, "base32"), STR3)
        self.assertEqual(codecs.decode(b(B32), "base32"), b(STR3))
        self.assertEqual(codext.guess(B32), {('base32', ): STR3})
    
    def test_codec_base36(self):
        B36 = "4WMHTK6UZL044O91NKCEB8"
        self.assertEqual(codecs.encode(STR, "base36"), B36)
        self.assertEqual(codecs.encode(b(STR), "base36"), b(B36))
        self.assertEqual(codecs.decode(B36, "base36"), STR)
        self.assertEqual(codecs.decode(b(B36), "base36"), b(STR))
        B36 = "E6WR3UG49VAEEYJBXUMOLI"
        self.assertEqual(codecs.encode(STR, "base36-inv"), B36)
        self.assertEqual(codecs.decode(B36, "base36-inv"), STR)
        self.assertRaises(ValueError, codecs.decode, B36 + "?", "base36-inv")
        self.assertRaises(ValueError, codecs.decode, B36 + "?", "base36", "BAD")
        self.assertEqual(codecs.decode(B36 + "?", "base36-inv", "ignore"), STR)
    
    def test_codec_base58(self):
        B58 = "jo91waLQA1NNeBmZKUF"
        self.assertEqual(codecs.encode(STR, "base58"), B58)
        self.assertEqual(codecs.encode(b(STR), "base58"), b(B58))
        self.assertEqual(codecs.decode(B58, "base58"), STR)
        self.assertEqual(codecs.decode(b(B58), "base58"), b(STR))
        B58 = "jo9rA2LQwr44eBmZK7E"
        self.assertEqual(codecs.encode(STR, "base58-ripple"), B58)
        self.assertEqual(codecs.decode(B58, "base58-rp"), STR)
        B58 = "JN91Wzkpa1nnDbLyjtf"
        self.assertEqual(codecs.encode(STR, "base58-flickr"), B58)
        self.assertEqual(codecs.encode(STR, "base58-shorturl"), B58)
        self.assertEqual(codecs.decode(B58, "base58-fl"), STR)
        self.assertEqual(codecs.encode(STR, "base58-short-url"), B58)
        self.assertEqual(codecs.encode(STR, "base58-url"), B58)
        # leading null bytes must be preserved as leading charset[0] ('1')
        self.assertEqual(codecs.encode("\x00abc", "base58"), "1ZiCa")
        self.assertEqual(codecs.encode("\x00", "base58"), "1")
        self.assertEqual(codecs.encode("\x00\x00abc", "base58"), "11ZiCa")
        self.assertEqual(codecs.decode("1ZiCa", "base58"), "\x00abc")
        self.assertEqual(codecs.decode("11ZiCa", "base58"), "\x00\x00abc")
        self.assertEqual(codecs.encode(b("\x00abc"), "base58"), b("1ZiCa"))
        self.assertEqual(codecs.decode(b("1ZiCa"), "base58"), b("\x00abc"))

    def test_codec_base58_monero(self):
        # encoding by blocks of 8 bytes, unlike Bitcoin's Base58 which encodes the input as a whole
        self.assertEqual(codecs.encode("\xff" * 9, "base58-monero"), "jpXCZedGfVQ5Q")
        self.assertNotEqual(codecs.encode("\xff" * 9, "base58-monero"), codecs.encode("\xff" * 9, "base58-bitcoin"))
        self.assertEqual(len(codecs.encode("\x00" * 16, "base58-monero")), 22)
        # invalid characters and blocks are skipped when errors are not handled strictly
        self.assertEqual(codecs.decode("jpXCZedGfVQ!5Q", "base58-monero", "ignore"), "\xff" * 9)
        self.assertEqual(codecs.decode("jpXCZedGfVQ1", "base58-monero", "ignore"), "\xff" * 8)
        self.assertEqual(codecs.decode("jpXCZedGfVR5Q", "base58-monero", "ignore"), "\xff")  # overflowing block skipped
        # the CLI tool
        import os, subprocess
        src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
        env = {**os.environ, 'PYTHONPATH': src + os.pathsep + os.environ.get('PYTHONPATH', "")}
        args = lambda *a: "".join(", %r" % x for x in a)
        cmd = lambda *a: [sys.executable, "-c", "import sys ; from codext.base.base58monero import main58xmr ; "
                                                "sys.argv = ['base58-monero'%s] ; sys.exit(main58xmr())" % args(*a)]
        r = subprocess.run(cmd(), input=b"\xff" * 9, capture_output=True, env=env)
        self.assertEqual(r.stdout.strip(), b"jpXCZedGfVQ5Q")
        r = subprocess.run(cmd("-d"), input=b"jpXCZedGfVQ5Q", capture_output=True, env=env)
        self.assertEqual(r.stdout, b"\xff" * 9)
    
    def test_codec_base62(self):
        for b62, enc in zip(["CsoB4HQ5gmgMyCenF7E", "M2yLERaFqwqW8MoxPHO"], ["base62", "base62-inv"]):
            self.assertEqual(codecs.encode(STR, enc), b62)
            self.assertEqual(codecs.encode(b(STR), enc), b(b62))
            self.assertEqual(codecs.decode(b62, enc), STR)
            self.assertEqual(codecs.decode(b(b62), enc), b(STR))
    
    def test_codec_base64(self):
        for b64, enc in zip(["dGhpcyBpcyBhIHRlc3Q=", "T6XfSo1fSo1X87HbStG="], ["base64", "base64-inv"]):
            self.assertEqual(codecs.encode(STR, enc), b64)
            self.assertEqual(codecs.encode(b(STR), enc), b(b64))
            self.assertEqual(codecs.decode(b64, enc), STR)
            self.assertEqual(codecs.decode(b(b64), enc), b(STR))
        # longer sentence: must be decoded and guessed
        STR3 = "Hey! This is an example of base64 encoding."
        B64 = "SGV5ISBUaGlzIGlzIGFuIGV4YW1wbGUgb2YgYmFzZTY0IGVuY29kaW5nLg=="
        self.assertEqual(codecs.decode(B64, "base64"), STR3)
        self.assertEqual(codecs.decode(b(B64), "base64"), b(STR3))
        self.assertEqual(codext.guess(B64), {('base64', ): STR3})

    def test_codec_modhex(self):
        # YubiKey's alphabet for the hexadecimal digits, the case and delimiters being ignored when decoding
        self.assertEqual(codecs.encode(STR, "modhex"), codecs.encode(STR, "base16").lower().translate(
                         str.maketrans("0123456789abcdef", "cbdefghijklnrtuv")))
        self.assertEqual(codecs.decode(codecs.encode(STR, "modhex").upper(), "modhex"), STR)
        # invalid characters and an incomplete byte are dropped when errors are not handled strictly
        self.assertEqual(codecs.decode("cl?bfb", "modhex", "ignore"), "\n\x14")
    
    def test_codec_base91(self):
        for b91, enc in zip([",X,<:WRT%yxth90oZB", ",N,<:MHJ%onjXzqeP1", "Jx&[jv4S3Wg>,71@Jk", "yJy^\\IDFsdc?Tof:L#"],
                            ["base91", "base91-inv", "base91-alt", "base91-alt-inv"]):
            self.assertEqual(codecs.encode(STR, enc), b91)
            self.assertEqual(codecs.encode(b(STR), enc), b(b91))
            self.assertEqual(codecs.decode(b91, enc), STR)
            self.assertEqual(codecs.decode(b(b91), enc), b(STR))
        self.assertIsNotNone(codecs.encode("\x00\x00", "base91"))
        self.assertIsNotNone(codecs.decode("abc", "base91"))
        self.assertIsNotNone(codecs.decode("AD", "base91"))
        self.assertRaises(ValueError, codecs.decode, "\xff", "base91")
        self.assertRaises(ValueError, codecs.decode, "a\xff", "base91")
        self.assertIsNotNone(codecs.encode("\x00\x00", "base91-alt"))
    
    def test_codec_base92(self):
        # the actual Base92 takes the name, while the generic base remains available
        self.assertEqual(codecs.lookup("base92").parameters['name'], "base92")
        self.assertEqual(codecs.lookup("base92-generic").parameters['name'], "base")
        self.assertNotEqual(codecs.encode(STR, "base92"), codecs.encode(STR, "base92-generic"))
        # invalid characters, pairs and single characters are skipped when errors are not handled strictly
        self.assertEqual(codecs.decode('Fc_$aOTd"KnsM*k', "base92", "ignore"), "hello world")
        self.assertEqual(codecs.decode("F", "base92", "ignore"), "")
        self.assertEqual(codecs.decode("}}Fc_$aOTdKnsM*k", "base92", "ignore"), "hello world")
        # the CLI tool
        import os, subprocess
        src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
        env = {**os.environ, 'PYTHONPATH': src + os.pathsep + os.environ.get('PYTHONPATH', "")}
        args = lambda *a: "".join(", %r" % x for x in a)
        cmd = lambda *a: [sys.executable, "-c", "import sys ; from codext.base.base92 import main92 ; "
                                                "sys.argv = ['base92'%s] ; sys.exit(main92())" % args(*a)]
        r = subprocess.run(cmd(), input=b"hello world", capture_output=True, env=env)
        self.assertEqual(r.stdout.strip(), b"Fc_$aOTdKnsM*k")
        r = subprocess.run(cmd("-d"), input=b"Fc_$aOTdKnsM*k", capture_output=True, env=env)
        self.assertEqual(r.stdout, b"hello world")
    
    def test_codec_base100(self):
        B100 = "\U0001f46b\U0001f45f\U0001f460\U0001f46a\U0001f417\U0001f460\U0001f46a\U0001f417\U0001f458\U0001f417" \
               "\U0001f46b\U0001f45c\U0001f46a\U0001f46b"
        self.assertEqual(codecs.encode(STR, "base100"), B100)
        self.assertEqual(codecs.encode(b(STR), "base100"), b(B100))
        self.assertEqual(codecs.decode(B100, "base100"), STR)
        self.assertEqual(codecs.decode(b(B100), "base100"), b(STR))
        self.assertRaises(ValueError, codecs.decode, b(B100)[1:], "base100")
        self.assertIsNotNone(codecs.decode(b(B100) + b"\n", "base100", "ignore"))
    
    def test_codec_base69(self):
        # a bad chunk (value of a group above 127, or incomplete chunk) is handled as a whole, other chunks being kept
        enc = codecs.encode("ABCDEFGHIJKLMN", "base69")
        bad = enc[:16] + "6C" + enc[18:]  # first group of the second chunk
        self.assertRaises(ValueError, codecs.decode, bad, "base69")
        self.assertEqual(codecs.decode(bad, "base69", "ignore"), "ABCDEFG")
        self.assertEqual(codecs.decode(enc + "AA", "base69", "ignore"), "ABCDEFGHIJKLMN")
        # non-Base69 characters are dropped
        self.assertEqual(codecs.decode(enc[:5] + "!" + enc[5:], "base69", "ignore"), "ABCDEFGHIJKLMN")
    
    def test_codec_base128_latin1(self):
        # a bad chunk is handled as a whole, other chunks being kept ; non-Base128 characters are dropped
        enc = codecs.encode("ABCDEFGHIJ", "base128-latin1")
        self.assertEqual(codecs.decode(enc[:11] + "ÿ" + enc[12:], "base128-latin1", "ignore"), "ABCDEFG")
        self.assertEqual(codecs.decode(enc[:6] + "\n" + enc[6:], "base128-latin1"), "ABCDEFGHIJ")
        self.assertEqual(codecs.decode(enc[:3] + "!" + enc[3:], "base128-latin1", "ignore"), "ABCDEFGHIJ")
        # the last character must be a length from 0 to 6, and give the length of the last chunk
        self.assertEqual(codecs.decode(enc[:-1] + "7", "base128-latin1", "ignore"), "")
        self.assertEqual(codecs.decode("1", "base128-latin1", "ignore"), "")
        self.assertRaises(ValueError, codecs.decode, enc[:-1] + "2", "base128-latin1")
        # the existing base128 codec (ASCII charset) is not affected
        self.assertEqual(codecs.encode("Hello World!", "base128"), "\t\x06+1Xo\x10\x15mw\x131H!")
    
    def test_codec_base131072(self):
        # a wrong character is dropped, and a padding mismatch is only reported with strict errors handling
        enc = codecs.encode("Hello", "base131072")
        self.assertEqual(codecs.decode(enc[:2] + "\x00" + enc[2:], "base131072", "ignore"), "Hello")
        # without its padding character, "Hello" (5 bytes, 3 groups of 17 bits) decodes to 7 bytes
        self.assertEqual(codecs.decode(enc[:-1], "base131072", "ignore"), "Hello\x00\x00")
        self.assertRaises(ValueError, codecs.decode, enc[:-1], "base131072")
        # the space belongs to the repertoire (value 0), unlike tabs and newlines which are ignored
        self.assertEqual(codecs.decode(" ", "base131072", "ignore"), "\x00\x00\x00")
        self.assertEqual(codecs.decode(enc[:2] + "\r\n" + enc[2:], "base131072"), "Hello")
    
    def test_codec_base45(self):
        # RFC 9285 test vectors
        for s, b45 in [("AB", "BB8"), ("Hello!!", "%69 VD92EX0"), ("base-45", "UJCLQE7W581")]:
            self.assertEqual(codecs.encode(s, "base45"), b45)
            self.assertEqual(codecs.encode(b(s), "base45"), b(b45))
            self.assertEqual(codecs.decode(b45, "base45"), s)
            self.assertEqual(codecs.decode(b(b45), "base45"), b(s))
        # a trailing non-ASCII byte must not be dropped (byte length, not str length, drives encoding)
        self.assertEqual(codecs.encode(b"\xcf\xb1\x1b", "base45"), b"OBQR0")
        self.assertEqual(codecs.decode(b"OBQR0", "base45"), b"\xcf\xb1\x1b")
        for data in [b"\xff\xfe", b"hello", b"\x00", b"\x80\x81\x82\x83\x84"]:
            self.assertEqual(codecs.decode(codecs.encode(data, "base45"), "base45"), data)
        # the ranking heuristic puts base45 first, also for a single byte (whose expansion factor is 2 instead of 1.5)
        for s in ["test", "The quick brown fox jumps over the lazy dog"]:
            self.assertTrue(codext.rank(codecs.encode(s, "base45"), limit=1)[0][1].startswith("base45"))
        self.assertTrue(any(n.startswith("base45") for _, n in codext.rank(codecs.encode("a", "base45"), limit=50)))

    def test_codec_base_generic(self):
        for n in range(2, 255):
            bn = "base{}_generic".format(n)
            self.assertEqual(codecs.decode(codecs.encode(STR, bn), bn), STR)
        self.assertRaises(LookupError, codecs.decode, "test", "base0-generic")
        self.assertRaises(LookupError, codecs.decode, "test", "base1-generic")
        self.assertRaises(LookupError, codecs.decode, "test", "base256-generic")
        # empty inputs, a known vector, integers and large inputs (converted by splitting with powers of the base)
        self.assertEqual(codecs.encode("", "base58-generic"), "")
        self.assertEqual(codecs.encode("Hello World!", "base58"), "2NEpo7TZRRrLZSi2U")
        from codext.base._base import base_decode, base_encode
        cs = _generate_charset(58)
        for i in [0, 57, 58, 58 ** 200 - 1, 58 ** 200]:
            self.assertEqual(base_decode(base_encode(i, cs), cs), i2s(i) if i else "")
        data = "\x00\x00" + "".join(chr(x % 256) for x in range(20000))
        for n in [3, 58, 200]:
            bn = f"base{n}-generic"
            self.assertEqual(codecs.decode(codecs.encode(data, bn), bn), data)
    
    def test_codec_base1024(self):
        bad = codecs.encode("Hello!", "ecoji-v1") + "\U0001f170\u23f0\U0001f170\U0001f170"
        # the decoding stops at the first error, keeping what was decoded so far
        self.assertEqual(codecs.decode(bad, "ecoji", "ignore"), "Hello!")
        self.assertEqual(codecs.decode(bad, "ecoji", "replace"), "Hello!?")
        self.assertEqual(codecs.decode(bad, "ecoji", "leave"), "Hello!\U0001f170\u23f0\U0001f170\U0001f170")
        # non-Ecoji characters are dropped
        bad = codecs.encode("Hello!", "ecoji").replace("\u2615", "!\u2615")
        self.assertEqual(codecs.decode(bad, "ecoji", "ignore"), "Hello!")
    
    def test_base_decoding_partial_output(self):
        import subprocess
        # as GNU's base64 and base32, the output decoded up to an error is given (with the exception), base32 giving no
        #  output for a group of 8 characters cut by the end of the input, and big-integer bases giving none at all
        for s, enc, out in [("SGVsbG8gV29ybGQ$IQ==", "base64", "Hello World"),
                            ("SGVsbG8gV29ybGQh$", "base64", "Hello World!"), ("SGVsbG8=$$$$", "base64", "Hello"),
                            ("SGVsbG8", "base64", "Hello"), ("S$GVs", "base64", ""), ("JBSWY3D$", "base32", "Hell"),
                            ("JBSWY3DPEB$", "base32", "Hello"), ("JBSWY3D", "base32", ""),
                            ("JBSWY3DPEBLW6$4TM", "base32", "Hello Wo"), ("2NEpo7TZ0RRrLZSi2U", "base58", "")]:
            with self.assertRaises(ValueError) as cm:
                codecs.decode(s, enc)
            self.assertEqual(getattr(cm.exception, "output", ""), out)
        # the CLI writes this output to stdout and the error to stderr
        src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
        env = {**os.environ, 'PYTHONPATH': src + os.pathsep + os.environ.get('PYTHONPATH', "")}
        cmd = [sys.executable, "-c", "import sys ; from codext.base.baseN import main64 ; "
               "sys.argv = ['base64', '-d'] ; sys.exit(main64())"]
        r = subprocess.run(cmd, input=b"SGVsbG8gV29ybGQ$IQ==", capture_output=True, env=env)
        self.assertEqual((r.stdout, r.stderr.strip(), r.returncode), (b"Hello World", b"base64: invalid input", 1))
    
    def test_base_main(self):
        tmp = sys.argv[:]
        tfile = "test-base-main.txt"
        with open(tfile, 'w') as f:
            f.write("This is a long test string for the sake of causing line wrapping based on default parameters.")
        for swap_arg in [[], ["-s"]]:
            sys.argv = [tmp[0], tfile] + swap_arg
            for m in main32, main64url:
                self.assertEqual(m(), 0)
            sys.argv = [tmp[0], tfile, "-d"] + swap_arg
            self.assertEqual(main2(), 1)
        os.remove(tfile)
        sys.argv[:] = tmp

