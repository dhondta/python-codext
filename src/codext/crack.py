# -*- coding: UTF-8 -*-
"""Crack feature - recover the key of a keyed cipher from its ciphertext only.

The guess feature cannot follow a keyed cipher whose key is not one of the few tried by default (e.g. "vigenere-key").
 This feature recovers likely keys of a given cipher by cryptanalysis, as FeatherDuster does
 (https://github.com/nccgroup/featherduster), then decodes the input with each of them and ranks the outputs by how much
 they look like a natural language text. The key recovery is defined by each cipher, as the crack function given to
 add or add_map (see the ciphers category), e.g.:

- polyalphabetic substitutions (vigenere, beaufort, gronsfeld): for each key length, each key letter is the shift of
   the corresponding letters (taken every key length letters) that distributes them the most as in a text
- repeating-key XOR (vernam): the most likely key sizes are the ones whose successive blocks are the closest in terms of
   Hamming distance, then each key byte is the one that makes the corresponding characters look the most as a text
- columnar transposition (columnar): all the orders of the columns are tried (brute force) up to a number of columns,
   keeping the outputs whose letters form the most common trigrams
- affine cipher (affine): for usual alphabets, every pair of parameters is rated by the letter frequencies of its output

A codec without a crack function has the encodings it lists for the guess feature tried (e.g. "railfence-1" to
 "railfence-10"). These statistical attacks need enough ciphertext, e.g. a few tens of letters per key letter for a
 polyalphabetic substitution. It only depends on the registry and ``text`` (it is not used by the guess feature).
"""
from time import perf_counter

from .__common__ import *
from .text import FLAG_PREFIXES, _flag_text, _letter_frequency, _textness, _trigram_rate


__all__ = ["crack", "crackable"]


def _score(text):
    """ Rate in [0, 1] how much an output looks like a text (see _score_raw), a flag being also rated from its words
         (see text._flag_text) and favoured when it has a usual prefix (e.g. "flag" or "CTF"). """
    text = ensure_str(text)
    # a flag is rated from its words (e.g. "demo affine cracked" for "demo{affine_crack3d}"), as its leetspeak and its
    #  few words make it look less like a text than the output of a wrong key that happens to hold common trigrams
    if (t := _flag_text(text)) is not None:
        score = max(_score(t), _score_raw(text))
        # a usual prefix (e.g. "flag" or "CTF") is unlikely to come from a wrong key, while the words of a short flag
        #  can be rated as high as possible (e.g. "etU{CH1N_1N_4_C3NC}"), hence the other flags are rated slightly lower
        return (1. + score) / 2 if t.split()[0] in FLAG_PREFIXES else .95 * score
    return _score_raw(text)


def _score_raw(text):
    """ Rate in [0, 1] how much an output looks like a text: the geometric mean of its textness and of the rate of its
         trigrams (so that an output whose words are not words, e.g. "OHdp{JaafwH_vuJvr3O}", is rated low whatever its
         trigrams), or only the latter for a text without separators of words (spaces, or underscores, hyphens and
         braces as in a flag), as the textness relies on its words, weighted by the fit of its letter frequencies
         (distinguishing the substitutions that are not shifts of its letters). """
    score = _trigram_rate(text)
    if any(c.isspace() or c in "_-{}" for c in text.strip()):
        score = (score * _textness(text)) ** .5
    # a text starts with a capital letter rather than with the end of a word (e.g. "t was a bright cold day... him.I",
    #  from a rotation of the columns of a transposition)
    letters = [c for c in text if c.isalpha()]
    if letters and letters[0].islower() and any(c.isupper() for c in letters):
        score *= .97
    return score * _letter_frequency(text)


def _codec_name(cipher):
    """ Get the name of the codec of the given cipher (e.g. "vigenere" for "vigenere-cipher" or "vigenère"). """
    try:
        ci = lookup(cipher, False)
    except LookupError:
        raise LookupError(f"Unknown cipher '{cipher}'")
    return ci.parameters.get('name', ci.name), ci


def crackable():
    """ List the names of the codecs that define a crack function (see the crack argument of add and add_map). """
    names = set()
    for e in list_encodings():
        try:
            ci = lookup(e, False)
        except LookupError:
            continue
        if ci.parameters.get('crack') is not None:
            names.add(ci.parameters.get('name', e))
    return sorted(names)


def crack(text, cipher, limit=10, max_key_length=None, timeout=None):
    """ Recover the most likely keys of the given cipher for the given ciphertext.

    :param text:           ciphertext (str or bytes)
    :param cipher:         name of a cipher whose codec defines a crack function (see crackable, e.g. "vigenere",
                            "vernam", "columnar" or "affine"), or of any codec whose encodings listed for the guess
                            feature are tried (e.g. "railfence" or "rot")
    :param limit:          maximum number of results (all of them if None or negative)
    :param max_key_length: maximum length of the key (20 letters for a polyalphabetic substitution, 32 characters for
                            repeating-key XOR and 7 columns for a columnar transposition by default)
    :param timeout:        maximum duration of the key search (in seconds), then using the keys found so far
    :return:               list of (score, encoding, output) tuples, sorted by decreasing score (how much the output
                            looks like a text, from 0 to 1)
    """
    name, ci = _codec_name(cipher)
    deadline = None if timeout is None else perf_counter() + timeout
    if (f := ci.parameters.get('crack')) is not None:
        encodings = f(text, max_key_length, deadline)
    elif len(guesses := ci.parameters.get('guess') or []) > 0:
        encodings = iter(guesses)
    else:
        raise ValueError(f"Cannot crack '{cipher}': no key recovery for it (supported: {', '.join(crackable())}) and "
                         "no encoding to be tried")
    results, outputs = [], set()
    for encoding in encodings:
        # the characters that the cipher does not handle may have been left as is while encoding (e.g. the braces of a
        #  flag for affine over letters), hence they are also left as is when the strict decoding fails
        try:
            out = decode(text, encoding)
        except Exception:
            try:
                out = decode(text, encoding, "leave")
            except Exception:
                continue
        if (key := ensure_str(out)) in outputs:
            continue
        outputs.add(key)
        results.append((_score(out), encoding, out))
        if deadline and perf_counter() > deadline:
            break
    # among the outputs with a same score, e.g. a same text in another case (from a wrong key of a cipher over
    #  lowercase and uppercase letters), the ones with the shortest encodings, then with the fewest uppercase letters,
    #  come first
    results.sort(key=lambda x: (-x[0], len(x[1]), sum(c.isupper() for c in ensure_str(x[2]))))
    return results if limit is None or limit < 0 else results[:limit]


def report(results, width=80):
    """ Format the results of crack for the terminal: the score and the encoding, followed by the output (truncated to
         the given width if there are several results). """
    lines = []
    for score, encoding, out in results:
        out = ensure_str(out).replace("\n", "\\n")
        if len(results) > 1 and len(out) > width - 4:
            out = out[:width - 7] + "..."
        lines += [f"[+] {score:.5f}: {encoding}", f"    {out}"]
    return "\n".join(lines) or "Could not crack :-("


codecs.crack = crack
codecs.crack_report = report
