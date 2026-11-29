#!/usr/bin/env python
# -*- coding: UTF-8 -*-
"""Codecs added assets' tests.

"""
import codext
import json
import random
import sys
from codext.__common__ import *
from functools import reduce
from string import printable
from codext.__common__ import CODECS_OVERWRITTEN, PERS_MACROS, PERS_MACROS_FILE
from unittest import TestCase


def dummy_encode(input, errors="strict"):
    return input, len(input)


def dummy_decode(input, errors="strict"):
    return input, len(input)


def dummy_errored_decode(useless):
    raise AttributeError
    def decode(input, errors="strict"):
        return input, len(input)
    return decode


def getregentry(encoding):
    if encoding == "dummy3":
        return codecs.CodecInfo(name="dummy3", encode=dummy_encode, decode=dummy_decode)


class TestCommon(TestCase):
    def setUp(self):
        codext.reset()
    
    def test_add_codec(self):
        self.assertRaises(ValueError, codext.add, "test")
        self.assertRaises(ValueError, codext.add, "test", "BAD")
        self.assertRaises(ValueError, codext.add, "test", lambda: None, "BAD")
        self.assertIsNotNone(codext.add("dummy", dummy_encode, dummy_decode))
        self.assertEqual(codext.encode("test", "dummy"), "test")
        ci = codext.lookup("dummy")
        for k in ["add_to_codecs", "category", "examples", "name", "pattern", "text"]:
            self.assertIn(k, ci.parameters.keys())
        self.assertIsNotNone(codext.add("dummy_errored", None, dummy_errored_decode, r"dummy_errored(\d+)$"))
        self.assertRaises(AttributeError, codext.lookup, "dummy_errored1")

    def test_add_map_codec(self):
        ENCMAP = [{'a': "A", 'b': "B", 'c': "C"}, {'d': "D", 'e': "E", 'f': "F"}, {'g': "G", 'h': "H", 'i': "I"}]
        self.assertIsNotNone(codext.add_map("dummy2", ENCMAP, pattern=r"^dummy2(?:[-_]?(\d))?$"))
        self.assertRaises(ValueError, codext.add_map, "dummy2", "BAD_ENCMAP")
        self.assertEqual(codext.encode("abc", "dummy2"), "ABC")
        self.assertEqual(codext.encode("abc", "dummy2-1"), "ABC")
        self.assertEqual(codext.encode("def", "dummy2-2"), "DEF")
        self.assertEqual(codext.encode("ghi", "dummy2-3"), "GHI")
        self.assertRaises(LookupError, codext.encode, "test", "dummy2-4")
        ENCMAP = {'': {'a': "A", 'b': "B"}, r'bad': {'a': "B", 'b': "A"}}
        self.assertIsNotNone(codext.add_map("dummy3", ENCMAP, pattern=r"^dummy3([-_]inverted)?$"))
        self.assertRaises(LookupError, codext.encode, "test", "dummy3_inverted")
        self.assertRaises(ValueError, codext.add_map, "dummy2", ENCMAP, ignore_case="BAD")
        self.assertRaises(ValueError, codext.add_map, "dummy2", ENCMAP, intype="BAD")
        self.assertRaises(ValueError, codext.add_map, "dummy2", ENCMAP, outype="BAD")
        ci = codext.lookup("dummy2")
        for k in ["category", "encmap", "ignore_case", "intype", "no_error", "outype", "repl_char", "sep", "text"]:
            self.assertIn(k, ci.parameters.keys())
    
    def test_list_codecs(self):
        self.assertTrue(len(codext.list()) > 0)
        self.assertTrue(len(codext.list("other")) > 0)
        self.assertTrue(len(codext.list("native")) > 0)
        self.assertTrue(len(codext.list("non-native")) > 0)
        self.assertTrue(len(codext.list("native", "non-native", "cipher", "base")) > 0)
        self.assertTrue(len(codext.list("native", "language", "cipher")) > 0)
        self.assertTrue(len(codext.list("~cipher")) > 0)
        self.assertIn("rot", codext.list("cipher"))
        self.assertIn("zong22", codext.list("obfuscation"))
        self.assertNotIn("zong22", codext.list("cipher"))
        # the deprecated "crypto" category gives the codecs of the categories it was split into, with a warning
        with self.assertWarns(DeprecationWarning):
            self.assertEqual(set(codext.list("crypto")), set(codext.list("cipher", "obfuscation")))
        with self.assertWarns(DeprecationWarning):
            self.assertEqual(set(codext.list("~crypto")), set(codext.list("~cipher", "~obfuscation")))
        self.assertEqual(set(codext.list("~native")), set(codext.list("non-native")))
        self.assertEqual(set(codext.list()), set(codext.list("native") + codext.list("non-native")))
        self.assertRaises(ValueError, codext.list, "BAD_CATEGORY")
        self.assertTrue(codext.is_native("base64_codec"))
        self.assertFalse(codext.is_native("base64"))
    
    def test_remove_codec(self):
        self.assertIsNotNone(codext.add("dummy", dummy_encode, dummy_decode))
        self.assertEqual(codext.encode("test", "dummy"), "test")
        self.assertIsNone(codext.remove("dummy"))
        self.assertRaises(LookupError, codext.encode, "test", "dummy")
        # special case, when adding a new codec also to the native codecs registry, then it won't be possible to remove
        #  it afterwards
        self.assertIsNotNone(codecs.add("dummy2", dummy_encode, dummy_decode))
        self.assertEqual(codecs.encode("test", "dummy2"), "test")
        self.assertIsNone(codecs.remove("dummy2"))
        self.assertEqual(codecs.encode("test", "dummy2"), "test")
        self.assertIsNone(codecs.register(getregentry))
        self.assertEqual(codecs.encode("test", "dummy3"), "test")
        self.assertIsNone(codecs.remove("dummy3"))
        self.assertEqual(codecs.encode("test", "dummy3"), "test")
    
    def test_clear_codecs(self):
        self.assertIsNotNone(codecs.encode("test", "morse"))
        self.assertIsNone(codecs.clear())
        self.assertRaises(LookupError, codecs.encode, "test", "morse")
    
    def test_reset_codecs(self):
        self.assertIsNone(codext.reset())
        self.assertIsNotNone(codext.encode("test", "morse"))
        self.assertRaises(LookupError, codext.encode, "test", "dummy")
        self.assertTrue(len(CODECS_OVERWRITTEN) > 0)
        self.assertIsNotNone(str(CODECS_OVERWRITTEN[0]))
    
    def test_search_codecs(self):
        self.assertIsNotNone(codext.search("morse"))
        self.assertIsNotNone(codext.search("geohash"))
        self.assertIsNotNone(codext.examples("morse"))
        self.assertIsNotNone(codext.examples("cp"))
        self.assertIsNotNone(list(codext.generate_strings_from_regex(r"[ab]{1,3}")))
        self.assertIsNotNone(list(codext.generate_strings_from_regex(r"(?<=ab)cd")))
        self.assertIsNotNone(list(codext.generate_strings_from_regex(r"(?<=-)\w+")))
        self.assertIsNotNone(list(codext.generate_strings_from_regex(r"([^\s])\1")))
        self.assertIsNotNone(list(codext.generate_strings_from_regex(r"[^\\]")))
        self.assertIsNotNone(list(codext.generate_strings_from_regex(r"[^a]")))
    
    def test_encode_multiple_rounds(self):
        s = "test"
        for i in range(3):
            s = codext.encode(s, "morse")
        self.assertEqual(s, codext.encode("test", "morse[3]"))
        self.assertIsNotNone(codext.encode("test", "base64[10]"))
    
    def test_guess_decode(self):
        self.assertIsNone(codext.stopfunc._reload_lang())
        self.assertIsNotNone(codext.stopfunc._validate("flag"))
        _l = lambda d: list(d.items())[0][1] if len(d) > 0 else None
        codext.add("test_codec", lambda x, e="strict": (x + "=", len(x)), lambda x, e="strict": (x[:-1], len(x)-1),
                   "^test(?:_codec)?$", padding_char="=", no_error=True, bonus_func=lambda *a: True, penalty=-.5)
        self.assertIn("test-codec", codext.list_encodings("test"))
        self.assertEqual(codext.decode("TEST=", "test"), "TEST")
        self.assertEqual(list(codext.guess("TEST=", codext.stopfunc.text, include="test", max_depth=2,
                                           scoring_heuristic=False).items())[0][1], "TEST")
        self.assertEqual(list(codext.guess("TEST=", codext.stopfunc.text, include=["test", "base"],
                                           max_depth=2).items())[0][1], "TEST")
        STR = "This is a test"
        self.assertEqual(STR, _l(codext.guess("VGhpcyBpcyBhIHRlc3Q=", "a test", max_depth=1)))
        self.assertEqual(STR, _l(codext.guess("CJG3Ix8bVcSRMLOqwDUg28aDsT7", "a test", found=["base62"])))
        self.assertEqual(STR, _l(codext.guess("VGhpcyBpcyBhIHRlc3Q=", "a test", 0, 1, "base", scoring_heuristic=True,
                                              exclude=["base100"])))
        self.assertEqual(STR, _l(codext.guess("VGhpcyBpcyBhIHRlc3Q=", "a test", 0, 1, ["base", "cipher"])))
        with self.assertWarns(DeprecationWarning):
            self.assertEqual(STR, _l(codext.guess("VGhpcyBpcyBhIHRlc3Q=", "a test", 0, 1, ["base", "crypto"])))
        self.assertEqual(len(codext.guess("NOT THE ENCODED TEST STRING", "a test", max_depth=1, exclude=None)), 0)
        self.assertIn("F1@9", _l(codext.guess("VGVzdCBGMUA5ICE=", codext.stopfunc.flag, max_depth=1, stop=False,
                                              show=True)))
        self.assertEqual(len(codext.guess("VGhpcyBpcyBhIHRlc3Q=", " a test", max_depth=1, include="base",
                                          exclude=("base64", "base64-url"))), 0)
        self.assertEqual(len(codext.guess("VGhpcyBpcyBhIHRlc3Q=", " a test", max_depth=1, include="base",
                                          scoring_heuristic=True, exclude=("base64", "base64-url", "atbash"))), 0)
        self.assertRaises(ValueError, codext.guess, STR, max_depth=0)
        self.assertRaises(ValueError, codext.guess, STR, exclude=42)
        for c in ["base", "language", "native", "stegano"]:
            e = codext.list(c)
            random.shuffle(e)
            for ename in e[:10]:
                for encoding in codext.lookup(ename).parameters.get('guess', [ename])[:10]:
                    try:
                        enc = codext.encode(STR, encoding)
                    except (NotImplementedError, ValueError):
                        continue
                    except TypeError:
                        enc = codext.encode(b(STR), encoding)
                    if codext.decode(enc, encoding) == STR:
                        continue
                    for found_encodings, found_dec in codext.guess(enc, "a test", 0, 1, [c],
                                                                   scoring_heuristic=True, debug=True).items():
                        self.assertEqual(ensure_str(STR).lower(), ensure_str(found_dec).lower())
                        if c != "base":
                            # do not check for base as the guessed encoding name can be different, e.g.:
                            #  actual:  base2
                            #  guessed: base2-generic
                            if "-icase" in encoding:
                                self.assertEqual(encoding.lower(), found_encodings[0].lower())
                            else:
                                self.assertEqual(encoding, found_encodings[0])
        txt = "".join(chr(i) for i in range(256))
        b64 = codext.encode(txt, "base64")
        self.assertEqual(txt, _l(codext.guess(b64, "0123456789", max_depth=1, scoring_heuristic=True, include="base")))
        self.assertRaises(ValueError, codext.stopfunc._reload_lang, "DOES_NOT_EXIST")
    
    def test_guess_codec_variants(self):
        STR = "This is a test"
        _g = lambda enc, **kw: codext.guess(codext.encode(STR, enc), "a test", max_depth=1, **kw)
        # a codec name, given directly or through its category, selects all its encodings to be guessed, even when it is
        #  one of them (e.g. "base45" => ["base45", "base45-inv"])
        for enc, inc in [("base45-inv", "base"), ("base45-inv", "base45"), ("whitespace-inv", "stegano"),
                         ("whitespace-inv", "whitespace")]:
            self.assertIn((enc, ), _g(enc, include=inc))
        # both Ook! decoders accept both forms, hence either can be found first
        for inc in ["esoteric", "ook"]:
            self.assertIn(STR, _g("ook-short", include=inc).values())
        # while an encoding name only selects itself
        self.assertEqual(list(_g("base45-inv", include="base45-inv")), [("base45-inv", )])
        self.assertEqual(len(_g("base45-inv", include="base45", exclude="base45-inv")), 0)
        self.assertEqual(len(_g("base45-inv", include="base", exclude="base45")), 0)
        # including an encoding name that is not tried by default (e.g. a key of the user's choice) selects it, instead
        #  of the encodings tried by default for its codec (e.g. "vigenere-key", "vigenere-password", ...)
        STR, ENC = "Some sample plaintext.", "Jour toiglm cmoeetmku."
        self.assertEqual(codecs.decode(ENC, "vigenere-rainbow"), STR)
        self.assertEqual(codecs.encode(STR, "vigenere-rainbow"), ENC)
        self.assertNotIn(STR, codext.guess(ENC).values())
        for inc in ["vigenere-rainbow", ["vigenere-rainbow", "base64", "rot"]]:
            self.assertEqual(codext.guess(ENC, include=inc), {("vigenere-rainbow", ): STR})
        self.assertEqual(codext.guess(codext.encode(ENC, "base64"), min_depth=1, max_depth=2,
                                      include=["vigenere-rainbow", "base64"]), {("base64", "vigenere-rainbow"): STR})
        self.assertNotIn(STR, codext.guess(ENC, include="vigenere").values())
        self.assertEqual(len(codext.guess(ENC, include="vigenere-rainbow", exclude="vigenere-rainbow")), 0)
        # same for a keyed transposition, whose codec has no encoding tried by default (here with a numeric key, giving
        #  the order of the columns)
        STR, ENC = "ourfriendgoodoldsampletext", "rglpxoiodltueosefdomerndat"
        self.assertEqual(codecs.decode(ENC, "columnar-23541"), STR)
        self.assertEqual(codecs.encode(STR, "columnar-23541"), ENC)
        self.assertEqual(codext.guess(ENC, include="columnar-23541"), {("columnar-23541", ): STR})
        self.assertEqual(len(codext.guess(ENC, include="columnar")), 0)

    def test_moved_helpers(self):
        import codext.__common__ as common
        from codext import regex, text, utils
        # the helpers moved out of __common__ are still available from it (e.g. for the codecs importing them from
        #  there), as the very same objects
        for mod, names in [(utils, utils.__all__ + ["_human_keys", "_input", "_set_exc", "_stripl"]),
                           (text, text.__all__ + ["_textness"]),
                           (regex, regex.__all__)]:
            for n in names:
                self.assertIs(getattr(common, n), getattr(mod, n), n)
        self.assertTrue(set(common.__all__) <= set(dir(common)))
        self.assertEqual(sorted(["base10", "base2", "base100"], key=utils._human_keys), ["base2", "base10", "base100"])
        self.assertIn(regex.generate_string_from_regex(r"base(?:64|32)"), ["base64", "base32"])
    
    def test_rank_textness(self):
        from codext.text import _textness
        # a text rates high, while scrambled letters, digits shifted to letters and encoded data rate low
        self.assertGreater(_textness("Hello world, this is a test"), .9)
        self.assertGreater(_textness("flag{this_is_the_secret_flag}"), .5)
        for s in ["Uryyb jbeyq, guvf vf n grfg", "oonorsosrosrosu", "SGVsbG8gd29ybGQ=", "\x1dy\xca\xf2", ".... . .-..",
                  "a"]:
            self.assertLess(_textness(s), .5)
        # the right decoding is ranked first, before transformations that never fail (e.g. keyboard shifts) ; morse
        #  decodes to lowercase
        STR = "Hello world, this is a test"
        for enc in ["base32", "base45-inv", "morse", "octal", "rot-13", "vigenere-key"]:
            self.assertEqual(codext.rank(codext.encode(STR, enc), limit=1)[0][0][1].lower(), STR.lower())
        self.assertEqual(list(codext.guess(codext.encode(STR, "rot-13"), max_depth=1).values()), [STR])
        # texts in other scripts are rated from language-independent features, except for the outputs of substitutions
        for s in ["Привет мир, это небольшая проверка", "Γεια σου κόσμε, αυτό είναι μια δοκιμή", "你好世界，这是一个简单的测试"]:
            self.assertGreater(_textness(s), .9)
            self.assertEqual(_textness(s, False), 0.)
            self.assertEqual(codext.rank(codext.encode(s, "base32"), limit=1)[0][1], "base32")
        self.assertLess(_textness("\u0434\u0434\u0434\u0434\u0434\u0434\u0434\u0434"), .5)
    
    def test_guess_bounds(self):
        STR = "This is a test"
        ENC = codext.encode(codext.encode(STR, "base64"), "rot13")
        # the search is bounded by a timeout, a number of expanded nodes or a beam, returning what was found so far
        inc = ["base64", "rot-13"]
        self.assertEqual(codext.guess(ENC, "a test", max_depth=2, include=inc), {("rot-13", "base64"): STR})
        self.assertEqual(codext.guess(ENC, "a test", max_depth=2, include=inc, max_nodes=1, debug=True), {})
        self.assertEqual(codext.guess(ENC, "a test", max_depth=3, timeout=1e-9), {})
        # rot-13 is ranked after the base64 variants, hence out of a beam of 1
        self.assertEqual(codext.guess(ENC, "a test", max_depth=2, include=inc, beam=1), {})
        self.assertIn(STR, codext.guess(codext.encode(STR, "base64"), "a test", max_depth=1, beam=1).values())
        for kw in ["timeout", "max_nodes", "beam"]:
            self.assertRaises(ValueError, codext.guess, ENC, **{kw: 0})
        # the strict text stop function rejects encoded-looking strings, which the text one accepts
        for s in ["VGhpcyBpcyBhIHRlc3Q=", "fAtjzNGMsdq"]:
            self.assertTrue(codext.stopfunc.text(s))
            self.assertFalse(codext.stopfunc.text_strict(s))
        self.assertTrue(codext.stopfunc.text_strict(STR))
        self.assertEqual(list(codext.guess(ENC, codext.stopfunc.text_strict, max_depth=2, include=inc).values()), [STR])

    def test_rank_textness_features(self):
        from codext.text import _textness
        # function words distinguish a text from a reversed text, which holds the same bigrams
        STR = "occaecat cupidatat non proident, sunt in culpa qui officia"
        self.assertGreater(_textness(STR), _textness(STR[::-1]) + .2)
        self.assertGreater(_textness("The cat sat on the mat and it was not happy at all"), .9)
        # a single long run of letters (e.g. digits shifted to letters) or tokens that are not words (e.g. a keyboard
        #  shift of an encoded string) is not a text, while words, numbers and identifiers are
        for s in ["dkjeeeeehedeedmdgfedieefeeieekedmdgfedde", "qe_<?zd<?zd_r_i+?0eed9fele_+rel8a:jurea+f:i8?wu\\",
                  "bCdR_[>R_[>dEDah_\"ec^!;c`CdhEC` <:o\\EC<h;:a _it,", "E!2A2BE`5b5R5 E4UrEPUd1F"]:
            self.assertLess(_textness(s), .5)
        for s in ["I paid $1,234.56 on 2024-01-02 for 3 items.", "Don't panic: it's only 42% done.", "The NASA mission",
                  "flag{this_is_a_secret_flag}"]:
            self.assertGreater(_textness(s), .5)
        # the reversed text is ranked among the first decodings (it was ranked far behind keyboard shifts) ; NB: on this
        #  Latin text, some transpositions of its letters (e.g. route, railfence) look as much like a text as itself
        self.assertIn(STR, [out for (_, out), _ in codext.rank(STR[::-1], limit=5)])
        # a change from a lowercase to an uppercase letter in a word (e.g. from a rotation of a text, as given by the
        #  wrong variant of a rail fence) does not form a common bigram (here "st" in "gsThe") and gives a penalty
        STR, ENC = "The quick brown fox jumped over the lazy dogs", "Tqkofjevtl sh uc rw o updoe h aydgeibnxm rezo"
        wrong = codecs.decode(ENC, "railfence-3-up")
        self.assertEqual(wrong, STR[-2:] + STR[:-2])
        self.assertGreater(_textness(STR), _textness(wrong) + .05)
        self.assertEqual(codecs.decode(ENC, "railfence-3"), STR)
        self.assertEqual(codecs.encode(STR, "railfence-3"), ENC)
        self.assertEqual(codext.guess(ENC), {("railfence-3", ): STR})
        # names with a change of case after an uppercase first letter (e.g. "JavaScript") are not concerned
        self.assertGreater(_textness("I wrote this tool in JavaScript for the web"), .8)

    def test_rank_short_texts(self):
        from codext.text import _textness
        # the bigrams of a few words can be matched by a wrong substitution (e.g. a shift of the Atbash of a text), while
        #  its trigrams are rare ; a single word is also checked for being clean, and the braces of a flag split words
        self.assertGreater(_textness("Hello World"), _textness("Ileeb Tbyem") + .3)
        self.assertLess(_textness("Ileeb Tbyem"), .5)
        self.assertLess(_textness("OU@NA@]C@RIeHReL@RXG"), .5)
        for s in ["flag{atbash_is_easy}", "The quick brown fox jumps over the lazy dog", "Bonjour le monde"]:
            self.assertGreater(_textness(s), .5)
        # hence the Atbash of these is guessed at the first layer, without restricting the codecs
        for s in ["Hello World", "flag{atbash_is_easy}", "The quick brown fox jumps over the lazy dog, said the flag."]:
            enc = codext.encode(s, "atbash")
            self.assertEqual(codext.guess(enc, codext.stopfunc.text_strict, max_depth=1), {("atbash", ): s})

    def test_rank_flags(self):
        from codext.text import _flag, _textness
        # a flag, whose words are few and often in leetspeak, is rated as a text from its shape
        for s in ["demo{z1gzag_f3nce}", "CTF{th1s_1s_4_t3st}", "picoCTF{b4s364_1s_n0t_3ncrypt10n}", "flag{x_y}"]:
            self.assertTrue(_flag(s))
            self.assertGreaterEqual(_textness(s), .6)
        # not as a whole string, a hash between braces, a one-letter prefix or a substituted usual prefix
        # (nor with inconsistently cased words, as from a wrong key over lowercase and uppercase letters)
        for s in ["r{outheovp_3r}e1vc", "e}demo{z1gzag_f3nc", "ab{c4f8e9d1b2}", "x{abc}", "synt{ngonfu_vf_rnfl}",
                  "OHdp{JaafwH_vuJvr3O}", "Yjtp{RUUbej_nwRnX3Y}",
                  "PGS{gu1f_1f_4_g3fg}", "flag{5f4dcc3b5aa765d61d8327deb882cf99}", "not a flag"]:
            self.assertFalse(_flag(s))
        # hence a rail fence of a flag is guessed without restricting the codecs, with the text and flag checks
        enc = "d{zfeeozga_3c}m1gn"
        for f in [codext.stopfunc.text_strict, codext.stopfunc.flag]:
            self.assertEqual(codext.guess(enc, f, max_depth=1), {("railfence-3", ): "demo{z1gzag_f3nce}"})
        # while a ROT13 of a flag is not taken for a flag before being decoded
        enc = codext.encode(codext.encode("flag{atbash_is_easy}", "rot-13"), "base64")
        self.assertEqual(codext.guess(enc, codext.stopfunc.text_strict, max_depth=2),
                         {("base64", "rot-13"): "flag{atbash_is_easy}"})
        self.assertEqual(codext.guess(""), {})

    def test_rank_reversible(self):
        cases = lambda s: [e for _, e in codext.rank(s) if e in ["capitalize", "lowercase", "title", "uppercase"]]
        # a mixed-case input cannot come from uppercase or lowercase, hence these are not ranked (unlike swapcase)
        self.assertEqual(cases("HeLLo WorLD"), [])
        self.assertIn("swapcase", [e for _, e in codext.rank("HeLLo WorLD")])
        # while they are for an input that they can produce
        self.assertEqual(cases("HELLO WORLD"), ["uppercase"])
        self.assertEqual(cases("hello world"), ["lowercase"])
        self.assertEqual(sorted(cases("Hello World")), ["title"])
        self.assertEqual(sorted(cases("Hello world")), ["capitalize"])
    
    def test_rank_letter_frequency(self):
        from codext.text import _letter_frequency, _textness
        # a short text whose wrong shift holds more common bigrams than itself (but rarer trigrams, hence a slightly
        #  lower textness), and a wrong substitution whose output holds as many bigrams: the letter frequency, relative to the
        #  shifts of the output and of the input, tells the text from them, and the right shift is guessed
        STR, ENC = "Sample text for a Caesar Cipher.", "Dlxawp epie qzc l Nlpdlc Ntaspc."
        wrong1, wrong2 = codext.decode(ENC, "rot-15"), codext.decode(ENC, "alternative-rot-11")
        self.assertGreater(_textness(wrong1), _textness(STR) - .05)
        self.assertLessEqual(_textness(wrong2), _textness(STR))
        self.assertEqual(_letter_frequency(STR, ENC), 1.)
        self.assertLess(_letter_frequency(wrong1, ENC), .7)
        self.assertLess(_letter_frequency(wrong2, ENC), 1.)
        self.assertEqual(codecs.decode(ENC, "caesar-11"), STR)
        self.assertEqual(codecs.decode(ENC, "rot-11"), STR)
        self.assertEqual(codext.guess(ENC), {("rot-11", ): STR})
        # a text with uncommon letters is not penalised, as it is still the best-distributed of its shifts, while a
        #  string without Latin letters is not distinguished
        self.assertEqual(_letter_frequency("The quick brown fox jumps over the lazy dog"), 1.)
        self.assertEqual(_letter_frequency("1234 !?"), 1.)
        self.assertEqual(_letter_frequency("привет"), 1.)

    def test_rank_padding_and_quanta(self):
        import sys
        g = sys.modules['codext.guess']
        # the padding is not counted in the characteristics of the input
        t = g._Text("VGhpcyBpcyBhIHRlc3Q=", "=")
        self.assertTrue(t.padding)
        self.assertEqual((t.len, t.len_raw, t.text[-1]), (19, 20, "Q"))
        self.assertEqual(g._Text("====", "=").len, 4)
        # the bases whose N is a power of 2 declare their quantum, giving a bonus to whole quanta and a penalty to
        #  misaligned padded data
        for e, n in [("base2", 8), ("base16", 2), ("base32", 8), ("base64", 4)]:
            self.assertEqual(codext.lookup(e).parameters['scoring']['len_multiple'], n)
        sc = codext.lookup("base64").parameters['scoring']
        _s = lambda: codext.rank("VGhpcyBpcyBhIHRlc3Q=", include="base64")[0][0][0]
        with_quanta = _s()
        sc.pop('len_multiple')
        try:
            self.assertAlmostEqual(with_quanta - _s(), .1)
        finally:
            sc['len_multiple'] = 4
        # rank accepts a single item to be included and returns every result by default
        _r = lambda s, inc: [e for _, e in codext.rank(s, include=inc)]
        self.assertEqual(_r("VGhpcyBpcyBhIHRlc3Q=", "base64"), ["base64", "base64-url", "base64-inv"])
        self.assertEqual(_r("ITucplOcplOuVUEyp3D=", ["base64", "rot-13"])[-1], "rot-13")

    def test_rank_input(self):
        codext.remove("test_codec")
        self.assertRaises(LookupError, codext.encode, "TEST", "test")
        codext.add("test_codec", lambda x, e="strict": (x + "=", len(x)), lambda x, e="strict": (x[:-1], len(x)-1),
                   "^test(?:_codec)?$", padding_char="=", no_error=True, penalty=1.)
        STR = "This is a test string !"
        ENC = codext.encode(STR, "base64")
        self.assertTrue(len(codext.rank(ENC)) > 20)
        self.assertEqual(len(codext.rank(ENC, limit=20)), 20)
        self.assertIn(codext.rank(ENC, exclude=["rot"])[0][1], ["base64", "base64-url", "base64-inv"])
        self.assertEqual(codext.rank(ENC, include="base")[0][0][1], STR)
        self.assertEqual(codext.rank(ENC, include=["base"])[0][0][1], STR)
        self.assertIsNotNone(codext.rank(ENC, include=["base"], exclude=["does_not_exist"])[0][0][1], STR)
        self.assertIsNotNone(codext.rank("TEST=", include=["test", "base"])[0][0][1], "TEST")
    
    def test_strength_chains(self):
        # trivially reversible single codec: low score, grade F, no blind layer, ranked first
        r = codext.strength(["base64"])
        self.assertEqual(set(r), {"chain", "reversible", "length", "score", "grade", "blind_layers", "worst_rank",
                                  "disguised", "correct_ranks", "notes"})
        self.assertTrue(r["reversible"])
        self.assertEqual(r["grade"], "F")
        self.assertEqual(r["worst_rank"], 1)
        self.assertEqual(r["blind_layers"], 0)
        self.assertTrue(0 <= r["score"] <= 100)
        # a lossy chain (hash) cannot be recovered -> maximal score
        r = codext.strength("md5")
        self.assertFalse(r["reversible"])
        self.assertEqual((r["score"], r["grade"]), (100, "A"))
        self.assertIn("lossy", r["notes"][0])
        # an output that still looks like text is flagged as disguised
        r = codext.strength(["rot-13"])
        self.assertTrue(r["disguised"])
        self.assertTrue(any("looks like" in n for n in r["notes"]))
        # multi-codec chain, explicit sample, include/exclude scoping
        self.assertEqual(codext.strength(["base64", "base64"])["length"], 2)
        self.assertTrue(codext.strength(["base64"], sample="hello")["reversible"])
        self.assertIsNotNone(codext.strength(["base64"], exclude=["rot"])["score"])
        # a reversible codec the guesser cannot follow (guess disabled) is a "blind" layer
        codext.add("blind_codec", lambda x, e="strict": (x[::-1], len(x)),
                   lambda x, e="strict": (x[::-1], len(x)), "^blind$", guess=None)
        r = codext.strength(["blind"])
        self.assertEqual(r["blind_layers"], 1)
        self.assertIsNone(r["worst_rank"])
        self.assertTrue(any("cannot follow" in n for n in r["notes"]))
        codext.remove("blind_codec")
        # report is a human-readable string ; invalid inputs raise
        self.assertIn("strength:", codext.codecs.strength_report(["base64"]))
        # no sample can be encoded through the chain -> ValueError
        codext.add("fail_codec", lambda x, e="strict": (x / 0, 0), lambda x, e="strict": (x, len(x)), "^fail$")
        self.assertRaises(ValueError, codext.strength, ["fail"])
        codext.remove("fail_codec")
        self.assertRaises(ValueError, codext.strength, [])
        self.assertRaises(LookupError, codext.strength, ["does_not_exist_xyz"])

    def test_analyze(self):
        from codext.analyze import report
        txt = "It was a bright cold day in April, and the clocks were striking thirteen. Winston Smith, his chin " \
              "nuzzled into his breast in an effort to escape the vile wind, slipped quickly through the glass doors " \
              "of Victory Mansions, though not quickly enough to prevent a swirl of gritty dust from entering along " \
              "with him."
        r = codext.analyze(txt)
        self.assertEqual(r['alphabet'], "printable characters")
        self.assertEqual(r['letter_shift'][0], 0)
        self.assertIsNone(r['key_length'])
        self.assertIn("natural language text", r['hints'][0])
        # letters of a text: transposed, shifted, substituted or enciphered with a polyalphabetic substitution
        self.assertIn("transposition", codext.analyze(codext.encode(txt, "columnar-23541"))['hints'][0])
        r = codext.analyze(codext.encode(txt, "rot-3"))
        self.assertEqual(r['letter_shift'][0], 3)
        self.assertIn("Caesar cipher (decoded with rot-3)", r['hints'][0])
        self.assertIn("monoalphabetic", codext.analyze(codext.encode(txt, "atbash"))['hints'][0])
        r = codext.analyze(codext.encode(txt, "vigenere-rainbow"))
        self.assertEqual(r['key_length'], 7)
        self.assertIn("7 letters long", r['hints'][0])
        # alphabets of encodings, hashes, file signatures, random data and repeated blocks
        self.assertEqual(codext.analyze(codext.encode(txt, "base32"))['alphabet'], "Base32")
        self.assertEqual(codext.analyze("0110 1001")['alphabet'], "binary digits")
        r = codext.analyze("5d41402abc4b2a76b9719d911017c592")
        self.assertEqual((r['alphabet'], r['hashes']), ("hexadecimal", "MD4, MD5, NTLM"))
        self.assertEqual(codext.analyze(codext.encode(txt, "gzip"))['signature'], "gzip")
        rng = random.Random(0)
        rnd = bytes(rng.randrange(256) for _ in range(1024))
        r = codext.analyze(rnd)
        self.assertTrue(7.5 < r['entropy'] <= 8. and r['compression_ratio'] > 1.)
        self.assertTrue(3. < r['monte_carlo_pi'] < 3.3)
        self.assertIn("looks random", r['hints'][0])
        self.assertEqual(codext.analyze(rnd[:16] * 4)['repeated_blocks'], {8: 6, 16: 3})
        self.assertEqual(codext.analyze("")['hints'], ["The input is empty"])
        self.assertIn("index of coincidence", report(txt))
        self.assertIn("[*] It looks like a natural language text.", codext.codecs.analyze_report(codext.analyze(txt)))
    
    def test_crack(self):
        from codext.crack import report
        txt = "It was a bright cold day in April, and the clocks were striking thirteen. Winston Smith, his chin " \
              "nuzzled into his breast in an effort to escape the vile wind, slipped quickly through the glass doors " \
              "of Victory Mansions, though not quickly enough to prevent a swirl of gritty dust from entering along " \
              "with him."
        for cipher, enc in [("vigenere", "vigenere-rainbow"), ("vigenère", "vigenere-key"),
                            ("beaufort", "beaufort-lemon"), ("gronsfeld", "gronsfeld-31415"), ("vernam", "vernam-S3cr3t!"),
                            ("columnar", "columnar-6152743"), ("railfence", "railfence-3"), ("xor", "xor-42")]:
            r = codext.crack(codext.encode(txt, enc), cipher)
            self.assertEqual(r[0][1:], (enc, txt))
            self.assertTrue(0. <= r[-1][0] <= r[0][0] <= 1.)
        # short ciphertexts of transpositions and substitutions
        self.assertEqual(codext.crack("rglpxoiodltueosefdomerndat", "columnar")[0][1:],
                         ("columnar-23541", "ourfriendgoodoldsampletext"))
        self.assertEqual(codext.crack("SpTtmexale", "skip")[0][1:], ("skip-3", "SampleText"))
        self.assertEqual(codext.crack("Dlxawp epie qzc l Nlpdlc Ntaspc.", "caesar")[0][1],"rot-11")
        self.assertEqual(codext.crack("Tqkofjevtl sh uc rw o updoe h aydgeibnxm rezo", "railfence")[0][1],
                         "railfence-3")
        # parameters: limit, key length and timeout
        ct = codext.encode(txt, "vigenere-rainbow")
        self.assertEqual(len(codext.crack(ct, "vigenere", 2)), 2)
        self.assertTrue(len(codext.crack(ct, "vigenere", -1)) > 2)
        self.assertNotEqual(codext.crack(ct, "vigenere", max_key_length=5)[0][1], "vigenere-rainbow")
        self.assertIsNotNone(codext.crack(codext.encode(txt, "columnar-6152743"), "columnar", timeout=0.))
        # report and errors
        self.assertIn("[+] ", report(codext.crack(ct, "vigenere", 2)))
        self.assertIn("vigenere-rainbow", codext.codecs.crack_report(codext.crack(ct, "vigenere", 1)))
        self.assertEqual(report([]), "Could not crack :-(")
        self.assertRaises(LookupError, codext.crack, ct, "does_not_exist")
        codext.add("unguessable_codec", lambda x, e="strict": (x, len(x)), lambda x, e="strict": (x, len(x)),
                   "^unguessable$", guess=None)
        self.assertRaises(ValueError, codext.crack, ct, "unguessable")
        codext.remove("unguessable_codec")
    
    def test_crack_function(self):
        txt = "It was a bright cold day in April and the clocks were striking thirteen"
        # the affine cipher recovers its alphabet and its parameters
        for enc, t in [("affine-?l?u?s-5,8", txt), ("affine-?l-7,3", txt.lower()), ("affine-?u-3,1", txt.upper()),
                       ("affine-?l?u-11,30", txt)]:
            self.assertEqual(codext.crack(codext.encode(t, enc), "affine")[0][1:], (enc, t))
        # the codecs with a crack function
        for c in ["affine", "beaufort", "columnar", "gronsfeld", "vernam", "vigenere"]:
            self.assertIn(c, codext.crackable())
        # a crack function given to add, yielding the encodings to be tried, is used by crack
        calls = []
        def crack(text, max_key_length=None, deadline=None):
            calls.append((text, max_key_length, deadline is None))
            yield from ["rot-1", "rot-2", "rot-3"]
        codext.add("my_cipher", lambda x, e="strict": (x, len(x)), lambda x, e="strict": (x, len(x)), "^my-cipher$",
                   crack=crack)
        self.assertEqual(codext.crack("Wkh vhfuhw phvvdjh", "my-cipher", max_key_length=4)[0][1:],
                         ("rot-3", "The secret message"))
        self.assertEqual(calls, [("Wkh vhfuhw phvvdjh", 4, True)])
        self.assertIn("my_cipher", codext.crackable())
        codext.remove("my_cipher")
        self.assertRaises(ValueError, codext.add, "bad_cipher", lambda x, e="strict": (x, len(x)), crack="not callable")
        # a flag whose braces, underscores and digits were left as is by affine over letters (errors="leave")
        for f, enc in [("flag{atbash_is_easy}", "affine-?l-3,7"), ("HTB{W3LC0ME_T0_TH3_J0URN3Y}", "affine-?u-5,2"),
                       ("CTF{th1s_1s_4_t3st}", "affine-?l?u?s-5,8")]:
            self.assertEqual(codext.crack(codext.encode(f, enc, "leave"), "affine")[0][1:], (enc, f))
        # a flag with an unusual prefix is among the first results, and first with a pattern in the window
        from codext.gui import crack_layer
        ct = "xcqa{ihhwvc_spisg3x}"
        self.assertIn(("affine-?l-5,8", "demo{affine_crack3d}"), [r[1:] for r in codext.crack(ct, "affine", 5)])
        self.assertEqual(crack_layer(ct, ["affine"], 3, pattern="^demo")[2][0][1], "affine-?l-5,8")
    
    def test_compose_chains(self):
        from codext.compose import report
        self.assertEqual([q['name'] for q in codext.compose.questions],
                         ["input", "alphabet", "expansion", "layers", "disguise", "key"])
        msg = "Hello, World! This is a message that was not among the samples."
        _rt = lambda chain, s: self.assertEqual(reduce(lambda x, e: codext.decode(x, e), chain[::-1],
                                                       reduce(lambda x, e: codext.encode(x, e), chain, s)), s)
        # default answers (except for the number of layers, for the sake of speed): a reversible chain
        r = codext.compose({'layers': "2"}, seed=1, candidates=2)
        self.assertEqual(set(r), {"chain", "answers", "score", "grade", "strength", "notes", "expansion"})
        self.assertEqual(r['answers'], {'input': "text", 'alphabet': "printable", 'expansion': "5", 'layers': "2",
                                        'disguise': "no", 'key': ""})
        self.assertEqual(len(r['chain']), 2)
        self.assertTrue(r['strength']['reversible'])
        self.assertTrue(0 <= r['score'] <= 100)
        self.assertLessEqual(r['expansion'], 5)
        self.assertTrue(set(reduce(lambda x, e: codext.encode(x, e), r['chain'], msg)) <= set(printable))
        for s in [msg, msg.encode()]:
            _rt(r['chain'], s)
        self.assertIn("decode with: codext decode " + " ".join(r['chain'][::-1]), report(r))
        # restricted output alphabet, expansion and number of layers
        r = codext.compose({'alphabet': "letters", 'expansion': "2", 'layers': "2"}, seed=2, candidates=3)
        self.assertEqual(len(r['chain']), 2)
        self.assertTrue(reduce(lambda x, e: codext.encode(x, e), r['chain'], msg).isalpha())
        self.assertLessEqual(r['expansion'], 2)
        # a secret key adds a keyed layer that the guesser cannot follow
        r = codext.compose({'key': "mysecret", 'layers': "2"}, seed=3, candidates=3)
        # the same seed gives the same chain
        self.assertEqual(r['chain'], codext.compose({'key': "mysecret", 'layers': "2"}, seed=3, candidates=3)['chain'])
        i = next(i for i, e in enumerate(r['chain']) if e.endswith("-mysecret"))
        self.assertIsNone(r['strength']['correct_ranks'][i])
        self.assertTrue(any("secret" in n for n in r['notes']))
        _rt(r['chain'], msg)
        # binary input, restricted codecs
        r = codext.compose({'input': "binary", 'layers': "2"}, seed=4, candidates=3)
        _rt(r['chain'], bytes(range(256)))
        r = codext.compose({'layers': "2"}, include="base", exclude="base64", seed=5, candidates=3)
        self.assertTrue(all(codext.lookup(e).parameters['category'] == "base" for e in r['chain']))
        self.assertNotIn("base64", [codext.lookup(e).parameters['name'] for e in r['chain']])
        # bad answers and impossible constraints
        for answers in [{'alphabet': "emoji"}, {'unknown': "x"}, {'key': "abc"}, {'key': "s3cret"}]:
            self.assertRaises(ValueError, codext.compose, answers)
        self.assertRaises(ValueError, codext.compose, candidates=0)
        self.assertRaises(ValueError, codext.compose, {'alphabet': "alphanumeric", 'layers': "2"}, include="rot",
                          tries=1)
        # the composed chain can be saved as a macro (here, from the command line)
        import os, subprocess, tempfile
        src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
        with tempfile.TemporaryDirectory() as home:
            env = {**os.environ, 'PYTHONPATH': src + os.pathsep + os.environ.get('PYTHONPATH', ""), 'HOME': home}
            cli = lambda inp, *args: subprocess.run([sys.executable, "-m", "codext"] + list(args), input=inp, env=env,
                                                    capture_output=True, check=True).stdout
            out = cli(b"", "compose", "-n", "-l", "2", "-a", "alphanumeric", "-s", "6", "-m", "composed")
            self.assertIn(b"saved as macro 'composed'", out)
            self.assertEqual(cli(cli(msg.encode(), "encode", "composed"), "decode", "composed"), msg.encode())
            r = subprocess.run([sys.executable, "-m", "codext", "compose", "-n", "-k", "abc"], input=b"", env=env,
                               capture_output=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn(b"at least 4 letters", r.stderr)
    
    def test_handle_macros(self):
        MACRO = "test-macro-f2ca1bb6c7e907d06dafe4687e579fce76b37e4e93b7605022da52e6ccc26fd2"
        STR = "this is a test"
        ENC = "H4sIAMrbkmEC/0txzyhIrnQC4QxPj6CcZONAWwAMIDOIFAAAAA=="
        codext.remove(MACRO)
        l = codext.list_macros()
        self.assertTrue(len(l) > 0)
        cm = codext.lookup("example-macro")
        self.assertIsNotNone(cm)
        self.assertRaises(LookupError, codext.lookup, "example-macro", False)
        self.assertRaises(ValueError, codext.add_macro, "example-macro", "base64")
        self.assertRaises(ValueError, codext.add_macro, "base64", "base91")
        self.assertIsNotNone(repr(cm))
        self.assertTrue(hasattr(cm, "parameters"))
        self.assertRaises(LookupError, codext.lookup, MACRO)
        self.assertIsNone(codext.add_macro(MACRO, "base64", "gzip", "base64"))
        self.assertIn(MACRO, codext.list_macros())
        self.assertIsNotNone(codext.encode(STR, MACRO))
        self.assertEqual(codext.decode(ENC, MACRO), STR)
        # insert a bad entry for the list of encodings in the JSON file
        PERS_MACROS[MACRO] = "not a list or tuple..."
        with open(PERS_MACROS_FILE, 'w') as f:
            json.dump(PERS_MACROS, f)
        codext.reset()
        self.assertRaises(ValueError, codext.lookup, MACRO)
        self.assertIsNone(codext.remove(MACRO))
        self.assertRaises(LookupError, codext.lookup, MACRO)
        self.assertNotIn(MACRO, codext.list_macros())
        self.assertIsNone(codext.remove("THIS-MACRO-DOES-NOT-EXIST"))
        self.assertIsNone(codext.remove("VALID-MACRO"))
        self.assertIsNone(codext.add_macro("VALID-MACRO", "gzip", "base64"))
        self.assertIsNone(codext.remove("VALID-MACRO"))
        self.assertIsNone(codext.add_macro("VALID-MACRO", "lzma", "base64"))
        self.assertIsNone(codext.remove("VALID-MACRO"))
        self.assertRaises(ValueError, codext.add_macro, "SHALL-FAIL", "base26", "sms", "letter-indices")
        # the chain is checked with the examples that its first encoding accepts (rle rejects digits, which some
        #  examples of its codec hold for rle-bytes ; aztec rejects too long inputs, held by its examples)
        for first in ["rle", "aztec", "baudot", "base122"]:
            self.assertIsNone(codext.add_macro("VALID-MACRO", first, "base64"))
            self.assertIsNone(codext.remove("VALID-MACRO"))
    
    def test_main_show(self):
        import os, subprocess
        src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
        env = {**os.environ, 'PYTHONPATH': src + os.pathsep + os.environ.get('PYTHONPATH', "")}
        cli = lambda *args: subprocess.run([sys.executable, "-m", "codext", "show"] + list(args), input=b"", env=env,
                                           capture_output=True)
        # a codec is described by the docstring of its module, an encoding by the one of its codec
        r = cli("rle")
        self.assertEqual(r.returncode, 0)
        self.assertIn(b"codec    : rle (compression)", r.stdout)
        self.assertIn(b"Run-Length Encoding Codec", r.stdout)
        r = cli("base64-url")
        self.assertIn(b"encoding : base64-url", r.stdout)
        self.assertIn(b"module   : codext.base.baseN", r.stdout)
        # a native codec is described by its module from the encodings package, a macro by its chain
        self.assertIn(b"module   : encodings.cp500", cli("cp500").stdout)
        r = cli("rot-13", "example-macro")
        self.assertIn(b"-" * 80, r.stdout)
        self.assertIn("chain    : gzip · base62".encode(), r.stdout)
        # unknown names are reported with similar ones, while the known ones are still shown
        r = cli("vigener", "rle")
        self.assertEqual(r.returncode, 1)
        self.assertIn(b"unknown encoding: vigener (similar: vigenere)", r.stderr)
        self.assertIn(b"Run-Length Encoding Codec", r.stdout)
        # the codecs made by the base factory are documented by the module that declares them
        self.assertEqual(codext.lookup("base32").parameters['module'], "codext.base.baseN")
    
    def test_main_binary_output(self):
        import os, subprocess
        src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
        env = {**os.environ, 'PYTHONPATH': src + os.pathsep + os.environ.get('PYTHONPATH', "")}
        cli = lambda inp, *args: subprocess.run([sys.executable, "-m", "codext"] + list(args), input=inp, env=env,
                                                capture_output=True, check=True).stdout
        # binary output (not valid UTF-8) is written as is, not re-encoded as UTF-8 (the gzip header holding the time,
        #  at bytes 4 to 7)
        skip = lambda codec, data: data[:4] + data[8:] if codec == "gzip" else data
        for codec in ["gzip", "piet"]:
            out = cli(b"test", "encode", codec)
            self.assertEqual(skip(codec, out), skip(codec, codext.encode(b"test", codec)))
            self.assertEqual(cli(out, "decode", codec), b"test")
        # text output is unchanged, including latin-1 text, printed as UTF-8
        self.assertEqual(cli(b"test", "encode", "base64"), b"dGVzdA==")
        self.assertEqual(cli("caf\u00e9".encode(), "encode", "reverse"), "\u00e9fac".encode())
        self.assertEqual(cli(b"test", "encode", "base100"), codext.encode(b"test", "base100"))
    
    def test_main_errors(self):
        import os, subprocess
        src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
        env = {**os.environ, 'PYTHONPATH': src + os.pathsep + os.environ.get('PYTHONPATH', "")}
        cli = lambda inp, *args: subprocess.run([sys.executable, "-m", "codext"] + list(args), input=inp, env=env,
                                                capture_output=True)
        # an error is reported without a traceback, with a non-zero exit code
        r = cli(b"test", "guess", "d{zfeeozga_3c}m1gn")
        self.assertEqual((r.returncode, r.stderr.strip()), (1, b"codext: unknown encoding: d{zfeeozga_3c}m1gn"))
        # an empty input cannot be guessed
        r = cli(b"", "guess")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, b"Could not decode :-("))
        # a rail fence of a flag is guessed with the default stop function
        r = cli(b"d{zfeeozga_3c}m1gn", "guess")
        self.assertEqual(r.stdout.splitlines(), [b"Codecs: railfence-3", b"demo{z1gzag_f3nce}"])
    
    def test_main_analyze_crack(self):
        import os, subprocess, tempfile
        src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
        env = {**os.environ, 'PYTHONPATH': src + os.pathsep + os.environ.get('PYTHONPATH', "")}
        cli = lambda inp, *args: subprocess.run([sys.executable, "-m", "codext"] + list(args), input=inp, env=env,
                                                capture_output=True, check=True).stdout
        self.assertIn(b"alphabet             : hexadecimal", cli(b"5d41402abc4b2a76b9719d911017c592", "analyze"))
        out = cli(b"rglpxoiodltueosefdomerndat", "crack", "columnar", "-l", "1")
        self.assertEqual(out.splitlines(), [b"[+] 0.86667: columnar-23541", b"    ourfriendgoodoldsampletext"])
        with tempfile.TemporaryDirectory() as tmp:
            fn = os.path.join(tmp, "out.txt")
            self.assertIn(b"skip-3", cli(b"SpTtmexale", "-o", fn, "crack", "skip"))
            with open(fn) as f:
                self.assertEqual(f.read(), "SampleText")
    
    def test_guess_layers(self):
        from codext.guess import stopfunc
        STR = "This is a secret message, keep it safe."
        enc = codext.encode(codext.encode(codext.encode(STR, "rot-13"), "base64"), "hex")
        # fixed layers are decoded whatever their scores, the others being guessed, possibly among their own lists
        for layers in [["hex"], [None, "base64"], ["hex", None, "rot-13"], ["hex", ["base"], None]]:
            r = codext.guess(enc, stopfunc.text_strict, max_depth=3, layers=layers, timeout=30)
            self.assertIn(STR, r.values())
            for k in r.keys():
                for i, l in enumerate(layers):
                    if isinstance(l, str):
                        self.assertEqual(k[i], l)
        # a fixed layer that cannot decode its input gives nothing
        self.assertEqual(codext.guess(enc, stopfunc.text_strict, max_depth=2, layers=[None, "morse"]), {})
        # the solutions are only searched once every fixed layer is decoded, the next layers being optional
        b64 = codext.encode(STR, "base64")
        self.assertEqual(codext.guess(b64, stopfunc.text_strict, layers=["base64", None]), {("base64", ): STR})
        self.assertEqual(codext.guess(b64, stopfunc.text_strict, max_depth=1, layers=["base64"]), {("base64", ): STR})
        r = codext.guess(codext.encode(b64, "rot-13"), stopfunc.text_strict, max_depth=1, layers=[None, "base64"])
        self.assertEqual(r, {("rot-13", "base64"): STR})
        self.assertRaises(LookupError, codext.guess, enc, layers=["does-not-exist"])
        self.assertRaises(ValueError, codext.guess, enc, layers=[1])

    def test_gui_layers(self):
        from codext.gui import apply_layers, load_settings, parse_layers, run_guess, save_settings, GUESS_LAYER
        self.assertEqual(parse_layers([GUESS_LAYER, " base64 ", "", "rot-13"]), [None, "base64", None, "rot-13"])
        self.assertRaises(ValueError, parse_layers, ["base64", "does-not-exist"])
        # encoding applies the layers in reverse order, so that decoding with the same layers gives the text back
        chain, out = apply_layers("Hello World", ["base64", "rot-13"], True)
        self.assertEqual(chain, ("rot-13", "base64"))
        self.assertEqual(out, codext.encode(codext.encode("Hello World", "rot-13"), "base64"))
        self.assertEqual(apply_layers(out + "\n", ["base64", "rot-13"]), (("base64", "rot-13"), "Hello World"))
        self.assertEqual(apply_layers(b"68656c6c6f", ["hex"])[1], b"hello")
        self.assertRaises(ValueError, apply_layers, "Hello", [None, "base64"])
        self.assertRaises(ValueError, apply_layers, "Hello", [])
        self.assertRaises(ValueError, apply_layers, "not hex", ["hex"])
        # characters not handled by the codec are left as is, and reported
        left = []
        self.assertEqual(apply_layers("xcqa{ihhwvc_spisg3x}", ["affine-?l-5,8"], left=left)[1], "demo{affine_crack3d}")
        self.assertEqual(left, ["affine-?l-5,8"])
        self.assertEqual(apply_layers("demo{affine_crack3d}", ["affine-?l-5,8"], True)[1], "xcqa{ihhwvc_spisg3x}")
        # guessing with some layers fixed
        enc = apply_layers("This is a secret message, keep it safe.", ["hex", "base64", "rot-13"], True)[1]
        r = run_guess(enc, max_depth=3, layers=["hex", None, "rot-13"], timeout=30)
        self.assertEqual(r[0], (("hex", "base64", "rot-13"), "This is a secret message, keep it safe."))
        # the layers are saved, as strings
        import os, tempfile
        tmp = os.path.join(tempfile.mkdtemp(), "settings.json")
        save_settings({'layers': ["hex", "", 3]}, tmp)
        self.assertEqual(load_settings(tmp)['layers'], ["hex", "", ""])

    def test_gui_filter_codecs(self):
        from codext.gui import filter_codecs, GUESS_LAYER
        names = ["braille", "progressive-rot", "railfence", "rot", "rotate", "xor"]
        # the names starting with the typed text (case-insensitive), the name equal to it first, then, from 3
        #  characters or several words, the names holding every word of it
        self.assertEqual(filter_codecs("r", names), [GUESS_LAYER, "railfence", "rot", "rotate"])
        self.assertEqual(filter_codecs("Ro", names), [GUESS_LAYER, "rot", "rotate"])
        self.assertEqual(filter_codecs("rail", names), [GUESS_LAYER, "railfence", "braille"])
        self.assertEqual(filter_codecs("fence", names), [GUESS_LAYER, "railfence"])
        self.assertEqual(filter_codecs("ROT prog", names), [GUESS_LAYER, "progressive-rot"])
        self.assertEqual(filter_codecs("rot", names), [GUESS_LAYER, "rot", "rotate", "progressive-rot"])
        self.assertTrue(all(n.startswith("c") for n in filter_codecs("c")[1:]))
        # a name typed with its parameters is searched without them
        self.assertEqual(filter_codecs("xor-42", names), [GUESS_LAYER, "xor"])
        # all the names otherwise
        for t in ["", GUESS_LAYER, "zzz", None]:
            self.assertEqual(filter_codecs(t, names), [GUESS_LAYER] + names)
        self.assertIn("railfence", filter_codecs("fence"))
    
    def test_gui_rank_layer(self):
        from codext.gui import codec_selection, rank_layer
        enc = codext.encode(codext.encode("Hello World, this is a test", "rot-13"), "base64")
        # the first layer not set is ranked, once the input is decoded with the layers set before it
        k, chain, r = rank_layer(enc, [None])
        self.assertEqual((k, chain, r[0][1:]), (0, (), ("base64", codext.encode("Hello World, this is a test",
                                                                                 "rot-13"))))
        # among the codecs selected in the window (e.g. by a pattern of their names)
        include = codec_selection(None, "^(rot|atbash)$")[0]
        k, chain, r = rank_layer(enc + "\n", ["base64", None, "hex"], include=include)
        self.assertEqual((k, chain, r[0][1:]), (1, ("base64", ), ("rot-13", "Hello World, this is a test")))
        self.assertTrue(all(r[i][0] >= r[i+1][0] for i in range(len(r) - 1)))
        self.assertTrue(all(e.startswith("rot-") or e == "atbash" for _, e, _ in r))
        # with every layer set, the next one is ranked
        k, chain, r = rank_layer(enc, ["base64"], limit=3)
        self.assertEqual((k, chain, len(r), r[0][1]), (1, ("base64", ), 3, "rot-13"))
        self.assertEqual(rank_layer(b"", [None]), (0, (), []))
        self.assertRaises(ValueError, rank_layer, enc, ["base32", None])
    
    def test_gui_crack_layer(self):
        from codext.gui import crack_layer, crack_target
        txt = "It was a bright cold day in April and the clocks were striking thirteen"
        enc = codext.encode(codext.encode(txt, "affine-?l?u?s-5,8"), "base64")
        # the first layer set to a cipher without its key is cracked, once decoded with the layers before it
        self.assertEqual(crack_target(["base64", "affine"]), (1, "affine"))
        self.assertEqual(crack_target([None, "vigenere-key", "railfence"]), (2, "railfence"))
        k, chain, r = crack_layer(enc + "\n", ["base64", "affine", None], limit=3)
        self.assertEqual((k, chain, len(r), r[0][1:]), (1, ("base64", ), 3, ("affine-?l?u?s-5,8", txt)))
        self.assertTrue(r[0][0] >= r[1][0] >= r[2][0])
        # a codec that is not a cipher (e.g. base64) or a cipher with its key is not cracked
        for layers in [["base64"], ["base64", "vigenere-key"], [None], []]:
            self.assertRaises(ValueError, crack_target, layers)
        self.assertRaises(ValueError, crack_layer, enc, [None, "affine"])
        self.assertEqual(crack_layer("", ["affine"]), (0, (), []))
    
    def test_gui_helpers(self):
        import os, tempfile
        from codext.gui import dropped_items, run_guess, stop_function
        # dropped text is kept as is, while dropped files (as a Tcl list, possibly as URIs) give their content
        split = lambda s: s.split()
        self.assertEqual(dropped_items("SGVsbG8=", split), "SGVsbG8=")
        self.assertEqual(dropped_items("{unbalanced", lambda s: 1 / 0), "{unbalanced")
        with tempfile.TemporaryDirectory() as tmp:
            f1, f2 = os.path.join(tmp, "a.txt"), os.path.join(tmp, "b.txt")
            for fn, c in [(f1, b"SGVs"), (f2, b"bG8=")]:
                with open(fn, 'wb') as f:
                    f.write(c)
            self.assertEqual(dropped_items(f"{f1} file://{f2}", split), b"SGVsbG8=")
            self.assertEqual(dropped_items(f"{f1} {tmp}/missing", split), f"{f1} {tmp}/missing")
        # stop functions, the regex one requiring a valid pattern
        self.assertIs(stop_function(), codext.stopfunc.text_strict)
        self.assertTrue(stop_function("regex", r"^Hel")("Hello"))
        self.assertRaises(ValueError, stop_function, "regex")
        self.assertRaises(re.error, stop_function, "regex", "(")
        self.assertRaises(ValueError, stop_function, "does_not_exist")
        # guessing, from str or bytes, with the trailing newlines stripped
        enc = codext.encode(codext.encode("Hey! This is a secret message.", "base64"), "base32")
        self.assertEqual(run_guess(enc + "\n"), [(("base32", "base64"), "Hey! This is a secret message.")])
        self.assertEqual(run_guess(b(enc), timeout=10), [(("base32", "base64"), "Hey! This is a secret message.")])
        self.assertEqual(run_guess("SGVsbG8gV29ybGQh", "regex", "World", max_depth=1)[0][1], "Hello World!")
        self.assertEqual(run_guess("\r\n"), [])
        # raw outputs, case-insensitive pattern and fallback to a text search without a pattern
        self.assertEqual(run_guess(b"SGVsbG8gV29ybGQh", "regex", "world", max_depth=1, icase=True, raw=True)[0][1],
                         b"Hello World!")
        self.assertFalse(stop_function("regex", "world")("Hello World!"))
        self.assertTrue(stop_function("regex", "world", True)("Hello World!"))
        # all the matches rather than the first one
        self.assertEqual(run_guess("SGVsbG8gV29ybGQh", "regex", "Hello", max_depth=1, find_all=True),
                         [(("base64", ), "Hello World!"), (("base64-url", ), "Hello World!")])
        from codext.gui import add_recent, describe_input, effective_stop, load_settings, save_settings, \
                               DEFAULT_SETTINGS, MAX_RECENT
        self.assertEqual(effective_stop("regex", " "), ("text_strict", "no pattern, searched for a text"))
        self.assertEqual(effective_stop("regex", "flag"), ("regex", None))
        self.assertEqual(effective_stop("text", ""), ("text", None))
        # one-line summary of the input
        self.assertEqual(describe_input(""), "")
        self.assertEqual(describe_input("5d41402abc4b2a76b9719d911017c592"),
                         "32 characters - hexadecimal alphabet - It has the length of a hash digest (MD4, MD5, NTLM)")
        self.assertTrue(describe_input(b"\x00" * 10).startswith("10 bytes"))
        # recent patterns and settings, invalid or missing ones falling back to the defaults
        self.assertEqual(add_recent(["a", "b"], "b"), ["b", "a"])
        self.assertEqual(add_recent(["a"], ""), ["a"])
        self.assertEqual(len(add_recent([str(i) for i in range(MAX_RECENT)], "x")), MAX_RECENT)
        with tempfile.TemporaryDirectory() as tmp:
            fn = os.path.join(tmp, "settings.json")
            self.assertEqual(load_settings(fn), DEFAULT_SETTINGS)
            save_settings({**DEFAULT_SETTINGS, 'stop': "flag", 'depth': 99, 'timeout': "bad", 'other': 1}, fn)
            s = load_settings(fn)
            self.assertEqual((s['stop'], s['depth'], s['timeout']), ("flag", 10, DEFAULT_SETTINGS['timeout']))
            self.assertNotIn('other', s)
            save_settings({**DEFAULT_SETTINGS, 'stop': "unknown"}, fn)
            self.assertEqual(load_settings(fn)['stop'], DEFAULT_SETTINGS['stop'])
            with open(fn, 'w') as f:
                f.write("[1, 2]")
            self.assertEqual(load_settings(fn), DEFAULT_SETTINGS)
            save_settings(DEFAULT_SETTINGS, os.path.join(tmp, "missing", "settings.json"))
            save_settings({**DEFAULT_SETTINGS, 'theme': "pink"}, fn)
            self.assertEqual(load_settings(fn)['theme'], "system")
            save_settings({**DEFAULT_SETTINGS, 'categories': ["web", "unknown", 1], 'codecs': "^url"}, fn)
            self.assertEqual((load_settings(fn)['categories'], load_settings(fn)['codecs']), (["web"], "^url"))
        # mode of the system: macOS setting, GTK_THEME, GNOME color scheme or GTK theme, then KDE color scheme
        from codext.gui import resolve_theme, system_theme
        def run(outputs):
            def _run(cmd):
                r = outputs.get(cmd[-1], "")
                if isinstance(r, Exception):
                    raise r
                return r
            return _run
        none = os.path.join(tempfile.gettempdir(), "does-not-exist", "kdeglobals")
        self.assertEqual(system_theme(run({'AppleInterfaceStyle': "Dark"}), "darwin"), "dark")
        self.assertEqual(system_theme(run({}), "darwin"), "light")
        self.assertEqual(system_theme(run({'AppleInterfaceStyle': OSError()}), "darwin"), "light")
        self.assertEqual(system_theme(run({}), "linux", {'GTK_THEME': "Adwaita:dark"}, none), "dark")
        self.assertEqual(system_theme(run({'color-scheme': "'prefer-dark'"}), "linux", {}, none), "dark")
        self.assertEqual(system_theme(run({'color-scheme': "'prefer-light'", 'gtk-theme': "'Yaru-dark'"}), "linux",
                                      {}, none), "light")
        self.assertEqual(system_theme(run({'color-scheme': "'default'", 'gtk-theme': "'Yaru-dark'"}), "linux", {},
                                      none), "dark")
        self.assertEqual(system_theme(run({'color-scheme': FileNotFoundError()}), "linux", {}, none), "light")
        with tempfile.TemporaryDirectory() as tmp:
            kde = os.path.join(tmp, "kdeglobals")
            with open(kde, 'w') as f:
                f.write("[General]\nColorScheme=BreezeDark\n")
            self.assertEqual(system_theme(run({'color-scheme': FileNotFoundError()}), "linux", {}, kde), "dark")
        self.assertEqual(resolve_theme("system", lambda: "dark"), "dark")
        self.assertEqual(resolve_theme("light", lambda: "dark"), "light")
        self.assertEqual(resolve_theme("unknown", lambda: "dark"), "light")
        # selection of the codecs by categories and by a pattern of their names
        from codext.gui import codec_selection, select_codecs
        self.assertEqual(codec_selection(), (None, len(codext.list_encodings())))
        self.assertEqual(codec_selection(["web", "common"]),
                         (["web", "common"], len(codext.list_encodings("web", "common"))))
        self.assertEqual(codec_selection(["web"], ".*"), (["web"], len(codext.list_encodings("web"))))
        self.assertEqual(select_codecs(["web"], "^url$"), ["url"])
        self.assertEqual(codec_selection(["web"], "^url$"), (["url", "url-double"], 1))
        # a pattern selects the encodings of the matching codecs only (e.g. not those of "base32768" for "^base32$")
        inc, n = codec_selection(None, "^base32$")
        self.assertEqual(n, 1)
        self.assertIn("base32-hex", inc)
        self.assertNotIn("base32768", inc)
        self.assertRaises(ValueError, codec_selection, ["web"], "^base")
        self.assertRaises(re.error, codec_selection, None, "(")
        enc = codext.encode(codext.encode("Hey! This is a secret message.", "url"), "base64")
        self.assertEqual(run_guess(enc, "regex", "secret message", max_depth=2,
                                   include=codec_selection(None, "^(url|base64)$")[0]),
                         [(("base64", "url"), "Hey! This is a secret message.")])
        self.assertEqual(run_guess(enc, "regex", "secret message", max_depth=2, include=["web", "common"]), [])
