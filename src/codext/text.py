# -*- coding: UTF-8 -*-
"""Text rating functions - how much a string looks like a natural language text.

This module holds the entropy and the "textness" rating used by the guess feature (``guess``, ``rank`` and the
 ``text_strict`` stop function) to score the decoded outputs. It only depends on ``utils``.
"""
import re
import unicodedata
from collections import Counter
from math import log

from .utils import b, ensure_str, PRINTABLES


__all__ = ["entropy", "TEXTNESS_THRESHOLD", "TEXTNESS_WEIGHT"]

# scoring of the decoded outputs: textness above which an output is considered as a text, and weight of its bonus
TEXTNESS_THRESHOLD, TEXTNESS_WEIGHT = .5, 4
# most common bigrams of English texts (a large part being common to other Latin-script languages)
BIGRAMS = frozenset("th he in er an re on at en nd ti es or te of ed is it al ar st to nt ng se ha as ou io le ve co "
                    "me de hi ri ro ic ne ea ra ce li ch ll be ma si om ur ca el ta la ns di fo ho pe ec pr no ct us "
                    "ac ot il tr ly nc et ut ss so rs un lo wa ge ie wh ee wi em ad ol rt po we na ul ni ts mo ow pa "
                    "im mi ai sh".split())
# most common function words of Latin-script languages (English, French, German, Spanish, Italian, Dutch, Portuguese
#  and Latin, as lorem ipsum is a common test text) ; unlike the bigrams, reversed, they reveal a reversed text
STOPWORDS = frozenset("the and of to in is it that for on with as was are be by at or this from an not but have you "
                      "le la les de des du et un une est en que qui dans pour pas sur au il elle "
                      "der die das und ist ein eine zu den mit von nicht sich auf dem des im "
                      "el los las del se por con una para es al lo como su "
                      "il di che non per con sono della una gli le "
                      "het een van dat en op te zijn voor met niet "
                      "os da do em um uma com para por no na "
                      "et in ut ad non est sed cum ex qui quis sit nec aut".split())
# the words that remain function words in a reversed text are left out (palindromes, e.g. "non", and pairs, e.g. "on"
#  and "no")
STOPWORDS = frozenset(w for w in STOPWORDS if w[::-1] not in STOPWORDS)
# a clean word of a text: letters (with an eventual apostrophe, e.g. "don't") or a number (e.g. "1,234.56" or "50%")
# a change from a lowercase to an uppercase letter in a word starting with a lowercase letter (e.g. "gsThe")
CASE_CHANGE = re.compile(r"(?<![A-Za-z])[a-z]+[A-Z]")
TOKEN = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?|[$€£]?\d[\d.,:/]*%?")
# scripts of the letters (cache) and scripts whose words are not separated by spaces
# number of letters below which a text is short, its trigrams then weighing on its textness, their maximum weight and
#  the trigram rate (see _trigram_rate) from which they do not weigh anymore
SHORT_TEXT, TRIGRAMS_WEIGHT, TRIGRAMS_TEXT = 64, .7, .5
# a flag as in CTF challenges: a prefix of letters or digits (e.g. "flag", "CTF" or "picoCTF") and its content between
#  curly braces, as a whole string, its textness being at least FLAG_TEXTNESS, and the leetspeak digits and symbols that
#  stand for letters in its words (e.g. "z1gzag_f3nce")
FLAG, FLAG_TEXTNESS = re.compile(r"([A-Za-z0-9]{2,12})\{([^\s{}]{3,})\}"), .6
LEET = str.maketrans("013457@$!", "oieastasi")
FLAG_WORD = re.compile(r"[a-z]+|[A-Z]+|[A-Z]?[a-z]+(?:[A-Z][a-z]+)*")
# usual prefixes of flags, whose substitutions (shifts as with ROT13, Atbash) reveal a flag that is still encoded (e.g.
#  "synt{...}"), hence not a flag
FLAG_PREFIXES = ("flag", "ctf", "htb", "thm", "picoctf", "ductf")
_shift = lambda w, k: "".join(chr((ord(c) - 97 + k) % 26 + 97) for c in w)
FLAG_SUBSTITUTED = frozenset([_shift(p, k) for p in FLAG_PREFIXES for k in range(1, 26)] +
                             ["".join(chr(219 - ord(c)) for c in p) for p in FLAG_PREFIXES]) - set(FLAG_PREFIXES)
SCRIPTS, SCRIPTS_WITHOUT_SPACES = {}, {"CJK", "HIRAGANA", "KATAKANA", "THAI", "LAO", "KHMER", "MYANMAR", "TIBETAN"}

# most common trigrams of English texts (letters only, ignoring spaces and punctuation, hence also across words), by
#  level L of frequency (about 10^(-L/2)), computed on the English documentation and licenses of a Linux system ; the
#  other trigrams are rarer than 10^-4
TRIGRAMS = {
    4: "ion the",
    5: "and are ate ati but cen clu com con cop cpp deb eco ect ens ent ers eso ess est eth fil for fth ght her his "
       "ibs ice igh ile inc ing int ist ith les lib lic lud mpl ncl nse oft ons ont opy pli ppl pro pyr ran rig sin "
       "sio sof str ter tes thi tho tio tri twa ude ver war yri",
    6: "abi abl ack act age ail ain ali all alp ame amp ans ant any app ari arr art ary asi ass ata atf ath aut bco "
       "bel bia bil ble bli boo can cat cco ces cha cla cli cod cor cti dat dby ded der det dif din dis dit doc dth "
       "dto dul ean ear eas ebi ebo eci eda edb ede edi edo edt edw eex efo ein eis eli ema eme enc ene eof eor epr "
       "equ era erc ere eri erm ert erv esa esc ese eta ete eto etr eus eve exa exp ext fre fro ftw gen gin gpl gra "
       "han har hat hea hec hed hef hel hes het hou hpp hth htt ial ian ibu ica icl ide ied ies ifi ili ime imi imp "
       "ina ind ine ins ire isc isi isl isp iss ite iti its ity ive lar lat lco lfi lie lin lis lit llo low mai man "
       "mat men mer met mis mit mod nal nan nce nco nda nde ndi ndo ndt ner nin nof nor not nso nst nta nte nth nti "
       "ntr nts ode odi odu oll ome omm omp ona ond one onf oni ono oos ope ora ore org ori ork orm oro orp ors ort "
       "ose ost oth oti oun our out ove ovi pac par pat pec per pla ple por pos pre pti pub ral rap rat rce rco rea "
       "rec red ree ref rel ren rep res ret rib rin rit rma rmi rms rom rot rov rpo rra rse rsi rth rti san sco sde "
       "sea sec sed see sel seo ser ses set sha sli sma son sor sou spe spr src sre sse ssi sso sta stc ste sth sti "
       "sto sts tab tai tal tan tat tco ted tem ten tex tha tht tic tin tli tno tof tor tot tps tra tre tst tte tth "
       "ttp tyo ubl udi ule ume und urc use ute uti uto ven vid web win wit wor yof you ype yth",
    7: "abe abo acc ace ach aco ada add ade adi aim ake ala alc ald ale alg alo als alt ama ami ana anb anc ane ang "
       "ani ann ano anu apa aph api apt ara arc ard arg ark arp ars asa ase ash asp ast atc ato att atu aty aus ava "
       "ave bab bas bef ber beu bin bje bov bra bsa bsc bsd bsf bsg bsh bsl bsm bsp bss bst bui bus byt cal cas cce "
       "cea cec cei ceo cep cet cew che chi cia cif cis cka cke cma col cov cpl cre cri cte cto cts ctt cul cum cur "
       "dam dan dap dar das dco ddi dea dec def dei del dem den deo des dev dex dfi dfr dic dir dli dma dmo dom don "
       "dor dow dpa dre dso duc dun dve dwa dwi eab eac ead eal eam eap eat eau ebc ebs ebu eby eca ece ech ecp ecu "
       "edf edh edm edp eds edu eed een ees eet efa efe efi efr efu ega ege egi egl egn egp ehp eht eim eit ela ele "
       "elg ell elo elp emo emp ems ena end eng eni eno eom epa epe epl epo ept epu erd erf erg erh erl ern ero erp "
       "err erw esb esd esg esh esi esl esn esp esr esu esw eti ets ett etw eun evi ewe ewi ewo exc exe eyo fac fan "
       "fco fer ffe fic fie fig fin fit fli fme fol fon fou fsu ful fun fus fyo gbu gco gem geo ger ges get gis git "
       "gli gma gnu gor gre gst gth gwi hal has hav hco hee heg hei hem hen heo hep heu hew hic hin hol hom hon hor "
       "how hre hso hsr hta htc hte htm htn hts hub iab iat ibi ibr ich ici ico ict icu ien ify igi ign ila ilc ild "
       "ill ils ilt ima inf ini ink inn inp inu ipt iri isa isd ise isf ish isn isw ita itn itt itu itw iva jec jso "
       "kag ker kin kit kli lab lai lan las lau lbe lcp lda lde lea lec led lef lei lel lem len ler let lex lgo lgp "
       "lia lig lim lla llb llc lle lli llt lly loc log lon lor los lpu lso lsp lte lth lti lug mac mag mak map mar "
       "may mbe mco mea med mes mic min mjs mli mme mmo mon mor mpa mpi mpo msa mso mst mth mul mus nac nam nar nat "
       "nbe nbu nca ncp nct ndc ndl ndr nds nec ned nei nel nen nes net nfi nfo nfr nga ngb ngc ngd nge ngf ngi ngl "
       "ngo ngs ngt ngw nic nis nit nli nma nne nno nod noe non npm npr nre nsa nsc nsi nsp nsu nsy ntc nto ntt nty "
       "nug nul num nus nve nwi nyl nyo nyp nyw oad obj oca oce ock oco ocu oen oev ofa ofc off ofi ofm ofs ogr oin "
       "old olo ols oma omi oml omo omt onc ong onh onl onm onn onp onv onw ool opi opr opt orb orc ord orf orh orl "
       "orr orw ory oss ota ote otl oto ouc oul oum ous owe owi own ows pan pco pen pet pie pil pir plf plo plu pon "
       "ppc ppe ppo pps pri psg pso psr pte pur put pyo pyt que qui rac ram rar rca rcc rch rcp rde rdi rdp reb reg "
       "rei rem reo req rer rew rfo rge rgl rhp ria ric rie rim rip ris riv rks rli rmo rne roc rod rof rog ron rop "
       "ror rou rpr rpu rre rsa rsh rso rst rte rto rty run rus rve rvi rwi ryf ryi ryo sac sal sam sar sas sau sba "
       "sbe sca sch scl scp scr sdi sdo seb sef seg sei sem sen sep seq sev sex sfi sfo sfr sfu sge sgi she sho shp "
       "sht sib sim sis sit slo smp sno soc spa spi spl spo spu srs ssa ssf ssp ssr sst ssu stb std stf stg stl stm "
       "stp stt sty sub suc sun sup svg swi syn syo sys tac tap tar tas tbe tch tcp tde tdo tea tec teg tei tel tet "
       "tfi tfo thm thp thr ths thu tia tie til tim tis tit tiv tma tml tne toa toc tod tom ton too top tou tpr tro "
       "tru try tsa tsc tse tsh tsi tso tsp tsu tto tun tur tut twi two tya typ tyw ual ubc ubs uca uch uct uen uge "
       "ugi uil uir ula uld ult uma unc uni unt upp ups ure urp usi usr ust uta uth utn utw val vec ved vel vic vis "
       "whe whi wil wis wri www xam xce xpa xpr xte xto yan yco ydi yfo yin yor yst yto ywa",
    8: "aba adv agi agr ags ait alf alm alu amc ams ank anp anr aor arb arl asb asc asm aso ats aud aul avi ayb ayn "
       "ayo bac bal bar bea bec bed bee bei ben bit bki bkl bor bse bsi bsr bta bug bun bya byg cab car cau ced cef "
       "ceh cem cer chc chd chm cho chp chr cht cid cin cir cit cks cle cmo cou cpa cro csr css cta cth ctl ctr ctu "
       "cut dac dal dav dbi dbu dcl dcp dde ddo dep dfo dge dha dhp dia dio div dle dno doe dof dot dpr dri dro dsp "
       "dst dte dus dvi dwo eba ebe ebk eck ecl edc edd edr edv eem eer eev ego egr eho eif eiv eja elc els ely emb "
       "emi emu enp enu eon eop erb eru ery esf esm esv esy etc etu ety eva ewa ewh ewx exi fai fau ffi flo fra fri "
       "fte fyi gac gal gan gar gat gba gcc gdi gdo ged gei gex gfr gle gne gno goo gsh gso gte gtk gto gui heh hli "
       "hma hoe hop hos hro htb htf hti htj hto ibe ibl ibt icc icd ick ics ida iel ier iew ifa iff ift ige igt ike "
       "inb inl ino inv inw ior ipp ipr itl ito ivi iza ize jam jav kar kel ken kes ket key kno lac law lay lbu ldi "
       "ldm lds lee leg lev liz lln llr lls lma lno loa lob lop lpl lpr lre lri lsc lse lst ltd lto lue lus lve lwi "
       "lya lyt mad mal mas mec mem meo mfi mma mmu mot mou mov mpu msw nab nad nap nas nch nci ndb ndd ndf ndm ndn "
       "ndp ndu nee neg new nex ngm ngn ngp ngr ngu nif nix nly nob nom now npa npe nsf nsh nsm nss ntl ntm ntp nua "
       "nyc nyd nye nyk nyt oan obe obt oci ocp ocs odo oes ofl ofo ofu ogi oid oje ola ole oli omb onb onr ook orn "
       "oru osi oso otb ots oua oup owh pag pas pea pes phi pho phs pin pll plt ply pmj pol ppr ppt pst psw pta pto "
       "ptr pym qbk qua rad rag rai ras ray rba rbu rci reh rev rex rey rfa rfi rgb rgp rio rka rki rko rme rna rni "
       "rno rob roi roj rol ros rpe rri rro rru rsb rsc rsu rta rtp rtr rts ryn ryt sab sag sap sat sbu sda sdc sew "
       "sey sgr shi sic sid sig siv sla slf sme smo smu sol som ssc ssl stn stq stu sul sur swa swe swh sww tag tao "
       "tax tbo tca tcl tda tdi tep tev tfr tfu tge tif tip tle tly tme tmo tmp tob toe tog toi tos tow tpa tpe tpu "
       "tsd tsm tsr tss tsw tti ttr tup tus twe txt tyf tyl tyt ubj uce ues uff uli ull upl ura uri urn uro urr usa "
       "ush utl utm utp uts utt vai var vat ves vet vie was way wev who wid xcl xer yal ybe yex yfi ygr yit yki yla "
       "yle yli yma yme ymo ync yno ynp ynt ypu yre yte ywh ywi zat",
}
TRIGRAMS = {g: -level / 2 for level, s in TRIGRAMS.items() for g in s.split()}
# mean log10 frequency of the trigrams of an English text and of random letters (the floor being the one of a rare one)
TRIGRAM_TEXT, TRIGRAM_RANDOM, TRIGRAM_FLOOR = -3.8, -5.3, -5.5


def entropy(s):
    """ Shannon entropy of the given string or bytes, counting the characters in a single pass. """
    n, l = Counter(s), len(s)
    return -sum([p * log(p, 2) for p in [n[c] / l for c in set(s)]])


def _script(c):
    """ Get the script of a letter (e.g. "LATIN", "CYRILLIC" or "CJK"), from its Unicode name. """
    try:
        return SCRIPTS[c]
    except KeyError:
        SCRIPTS[c] = r = unicodedata.name(c, "?").split()[0]
        return r


def _clean_token(w):
    """ Check whether a token (once stripped of its trailing punctuation and its surrounding quotes or brackets) is a
         word or a number. """
    w = w.strip("\"'()[]{}").rstrip(".,;:!?").strip("\"'()[]{}")
    return TOKEN.fullmatch(w) is not None and (w[0].isdigit() or w[0] in "$€£" or w.islower() or w.isupper() or
                                               w.istitle())


def _flag(s):
    """ Check whether the given string has the shape of a flag (e.g. "abc{flag}"): a prefix holding at least two
         letters, then braces around words (separated by underscores, hyphens or dots) that are mostly made of letters
         once their leetspeak characters are replaced, consistently cased, or of digits ; this rejects e.g. a hash between braces or a
         usual prefix that is still substituted (e.g. "synt{...}", the ROT13 of a flag), while the content is not
         rated as a text, as the few letters of a flag cannot be told apart from a shift of them. """
    m = FLAG.fullmatch(ensure_str(b(s)).strip())
    if m is None or sum(c.isalpha() for c in m.group(1)) < 2 or m.group(1).lower() in FLAG_SUBSTITUTED:
        return False
    tokens = [w for w in re.split(r"[_\-.]+", m.group(2)) if w]
    # the words are consistently cased (lowercase, uppercase, capitalized or camel case, their leetspeak characters
    #  apart), unlike e.g. the output of a wrong substitution over lowercase and uppercase letters ("REEnas_oCRor3A")
    words = [w for w in tokens if w.translate(LEET).isalpha() and FLAG_WORD.fullmatch("".join(filter(str.isalpha, w)))]
    return len(words) > 0 and sum(map(len, words + [w for w in tokens if w.isdigit()])) / sum(map(len, tokens)) >= .7


def _flag_text(s):
    """ Get the content of a flag (see _flag) as a text to be rated, e.g. "demo affine cracked" for
         "demo{affine_crack3d}": its prefix and its words separated by spaces, in lowercase and with their leetspeak
         characters replaced (None if the given string is not a flag). """
    if not _flag(s):
        return None
    m = FLAG.fullmatch(ensure_str(b(s)).strip())
    return " ".join([m.group(1)] + [w for w in re.split(r"[_\-.]+", m.group(2)) if w]).translate(LEET).lower()


def _textness(s, any_script=True):
    """ Rate in [0, 1] how much the given string looks like a natural language text.
    
    For a text mostly made of Latin letters, this is mainly the rate of common bigrams among the pairs of successive
     letters (around 70% for English texts, against around 15% for random letters), weighted by the rates of printable
     characters and of letters and spaces (a text is mostly made of them, at least 60%), by the number of distinct
     letters (a text uses many letters, unlike e.g. digits shifted to letters), by the length of its words and by its
     reversed function words (stopwords) ; this distinguishes a text from a substitution of its letters (e.g. ROT13)
     and from a rearrangement of them (e.g. a reversed text). A flag (see _flag) is rated at least FLAG_TEXTNESS.
    For a text in another script (e.g. Cyrillic, Greek or CJK), this only relies on language-independent features: the
     rate of letters of the dominant script among the letters, the rate of letters, spaces and punctuation, the number
     of distinct letters and the length of the words (for the scripts that separate words with spaces) ; as these
     features cannot distinguish a text from a substitution of its characters, this can be disabled
     (any_script=False), then rating 0. """
    # a decoded output may hold the UTF-8 bytes of a text as Latin-1 characters
    s = ensure_str(b(s))
    if (n := len(s)) < 2:
        return 0.
    letters = [c for c in s if c.isalpha()]
    if len(letters) == 0:
        return 0.
    scripts = Counter(map(_script, letters))
    script, count = scripts.most_common(1)[0]
    if script != "LATIN":
        if not any_script:
            return 0.
        printables = sum(c.isprintable() or c.isspace() for c in s) / n
        rate = sum(c.isalpha() or c.isspace() or unicodedata.category(c)[0] == "P" for c in s) / n
        distinct = min(1., len(set(letters)) / min(10., len(letters) / 2))
        r = printables * (count / len(letters)) ** 2 * rate * distinct
        if script not in SCRIPTS_WITHOUT_SPACES:
            # the mean length of the words is around 5 letters
            words = s.split()
            r *= 1. if 2 <= len(letters) / len(words) <= 12 else .3
        return r
    t = s.lower()
    pairs = [t[i:i+2] for i in range(n - 1) if t[i].isalpha() and t[i+1].isalpha()]
    if len(pairs) == 0:
        return 0.
    # a lowercase letter followed by an uppercase one in a word starting with a lowercase letter (e.g. "sT" in "gsThe",
    #  from a rotation of a text, unlike "JavaScript") does not form a bigram of a text, hence it is not counted as a
    #  common bigram, while it still counts as a pair
    changes = [m.end() - 2 for m in CASE_CHANGE.finditer(s)]
    bigrams = sum(map(BIGRAMS.__contains__, pairs)) - sum(t[i:i+2] in BIGRAMS for i in changes)
    bigrams = min(1., bigrams / len(pairs) / .7)
    printables, rate = sum(map(PRINTABLES.__contains__, s)) / n, sum(c.isalpha() or c == " " for c in s) / n
    # a text holds at least 10 distinct letters (or half of its letters if shorter), unlike e.g. digits shifted to
    #  letters
    distinct = set(c for c in t if c.isalpha())
    expected = min(10., len(letters) / 2)
    r = printables * bigrams * min(1., rate / .6) * min(1., len(distinct) / expected)
    # the words of a text (separated by spaces, or by underscores or hyphens as in identifiers or flags) are around 5
    #  letters long, unlike e.g. digits shifted to letters or a keyboard shift of an encoded string
    tokens = [w for w in re.split(r"[\s_\-{}]+", t) if w]
    if len(letters) >= 16 and len(letters) / len(tokens) > 12:
        r *= .3
    # most of these words (weighted by their lengths, as short tokens are trivially words) are made of letters only, in
    #  lowercase, capitalized or uppercase (or are numbers), once stripped of their punctuation, unlike the tokens of
    #  e.g. an encoded string that happens to contain separators ; this also holds for a single word (e.g. unlike
    #  "OU@NA@]C@RIeHReL@RXG"), the braces of a flag separating words (e.g. "flag{this_is_a_flag}")
    tokens = [w for w in s.split() for w in re.split(r"[_\-{}]+", w) if w]
    if len(tokens) > 0:
        clean = sum(len(w) for w in tokens if _clean_token(w)) / sum(map(len, tokens))
        r *= min(1., clean / .7)
    # the bigrams of a few words can be matched by another substitution of their letters (e.g. "Ileeb Tbyem", a shift of
    #  "Svool Dliow", itself the Atbash of "Hello World"), while their trigrams are more telling ; as these are the ones
    #  of English texts, they only weigh on short texts (whose bigrams are less significant the fewer they are), and only
    #  when they are rare (as other languages share many of them, e.g. "Bonjour le monde" rates around .6, and a text
    #  can use rare words, e.g. "The quick brown fox jumps over the lazy dog" rates around .55, while "Ileeb Tbyem"
    #  rates around .25)
    if 4 <= len(letters) < SHORT_TEXT:
        r *= 1. - TRIGRAMS_WEIGHT * (1. - len(letters) / SHORT_TEXT) * max(0., 1. - _trigram_rate(t) / TRIGRAMS_TEXT)
    # such a change of case in a word is rare in a text (only in some names, e.g. "iPhone"), while it reveals a
    #  rearrangement of a text that moved its first letter after its last ones (e.g. "gsThe quick ... lazy do")
    if len(changes) > 0:
        r *= max(.5, 1. - .1 * len(changes))
    # a reversed text holds reversed function words (e.g. "eht" or "dna") rather than function words, while a text
    #  without any of them (e.g. a short one) is not penalised
    words = re.findall(r"[^\W\d_]+", t)
    sw, rsw = sum(w in STOPWORDS for w in words), sum(w[::-1] in STOPWORDS for w in words)
    if rsw > sw:
        r *= .6 + .4 * sw / rsw
    # a flag has few words, often in leetspeak, hence a low rating while it is the expected output
    return max(r, FLAG_TEXTNESS) if _flag(s) else r


# frequencies of the letters "a" to "z" in English texts (in %) ; other Latin-script languages share most of the frequent
#  letters (e.g. lorem ipsum, French, German or Spanish)
LETTER_FREQUENCIES = [8.2, 1.5, 2.8, 4.3, 12.7, 2.2, 2., 6.1, 7., .15, .8, 4., 2.4, 6.7, 7.5, 1.9, .1, 6., 6.3, 9.1, 2.8, 1.,
                      2.4, .15, 2., .07]


def _letter_frequencies(s, normalize=True):
    """ Get the number of Latin letters of the given string and their mean frequencies (in English texts) for its 26
         shifts (the first one being the string itself), or None if it has no Latin letter. The letters with diacritics
         count as their base letters (e.g. "\u00e9" as "e") unless normalize is False. """
    counts, s = [0] * 26, ensure_str(b(s)).lower()
    for c in (unicodedata.normalize("NFKD", s) if normalize else s):
        if "a" <= c <= "z":
            counts[ord(c) - 97] += 1
    if (n := sum(counts)) == 0:
        return
    return n, [sum(c * LETTER_FREQUENCIES[(i + k) % 26] for i, c in enumerate(counts)) / n for k in range(26)]


def _letter_frequency(s, ref=None):
    """ Rate in [0, 1] how much the letters of the given string are distributed as in a text, relatively to the other
         shifts of its letters (as for cracking a Caesar cipher) and to the ones of the reference string if given.
    
    This is the mean frequency (in English texts) of the letters of the string divided by the best one among the 26
     shifts of these letters (and of the letters of the reference string), squared ; a text is rated 1. (or close to
     it), as it is mostly the best-distributed of its shifts, while a shift of a text gets a lower rate. Unlike the
     bigrams of the textness, this distinguishes a text from the other shifts of its letters, even for a short text
     whose letters happen to form common bigrams once shifted ; and, unlike the mean frequency itself, this does not
     penalise a text with uncommon letters (e.g. "The quick brown fox jumps over the lazy dog"). With the input of a
     decoding as the reference, this also lowers the rate of an output that is not a shift of the input and whose
     letters are distributed worse than the best shift of the input (e.g. the output of a wrong substitution when the
     input is a Caesar cipher) ; the reference only counts its ASCII letters and is only considered when it holds at
     least as many letters as the string, as the shifts of a few letters (e.g. of binary data) can get a better mean
     frequency than a text by chance. A string without Latin letters is rated 1. (not distinguished).
    
    The string and the reference can also be given as their letter frequencies (see _letter_frequencies), e.g. for
     computing these of an input only once. """
    f = s if isinstance(s, tuple) or s is None else _letter_frequencies(s)
    if f is None:
        return 1.
    if ref is not None and not isinstance(ref, tuple):
        ref = _letter_frequencies(ref, False)
    (n, f), best = f, max(f[1])
    if ref is not None and ref[0] >= n:
        best = max(best, max(ref[1]))
    return (f[0] / best) ** 2


def _trigrams(letters):
    """ Mean log10 frequency of the trigrams of the given lowercase letters (in English texts). """
    if (n := len(letters) - 2) <= 0:
        return TRIGRAM_RANDOM
    return sum(TRIGRAMS.get(letters[i:i+3], TRIGRAM_FLOOR) for i in range(n)) / n


def _trigram_rate(text):
    """ Rate in [0, 1] how much the trigrams of the letters of the given text are frequent in English texts (1. for a
         text, 0. for random letters) ; unlike the textness, this does not rely on spaces, hence it distinguishes a text
         without spaces from a rearrangement of its letters (e.g. "ourfriendgoodoldsampletext"). """
    letters = "".join(c for c in ensure_str(text).lower() if "a" <= c <= "z")
    return min(1., max(0., (_trigrams(letters) - TRIGRAM_RANDOM) / (TRIGRAM_TEXT - TRIGRAM_RANDOM)))
