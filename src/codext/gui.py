# -*- coding: UTF-8 -*-
"""Graphical tool - guess the encodings of a text dropped into a window.

This optional tool opens a window where a text (or a file) can be dropped, pasted or opened, to be guessed with the
 guess mode (as with "codext guess"). The candidate chains of codecs are listed with a preview of their outputs, which
 can be copied or saved. The codec of each layer can also be set, either to be guessed or fixed ; with every layer
 fixed, the text can be encoded or decoded with this chain of codecs. The codecs of the first layer not set can be ranked
 as guessing tries them, and the key of a cipher set without its key (e.g. "vigenere") can be cracked. The search, the
 ranking and the cracking run in a separate process, bounded by a timeout and that can be cancelled, so that the window
 remains responsive. The settings (stop function, pattern, layers, timeout, codecs, theme, window size) are remembered
 between sessions, in ~/.codext-gui.json. The window follows the light or dark mode of the system, unless a theme is
 chosen.

It relies on Tkinter (part of the standard library, but packaged separately on some systems, e.g. "python3-tk" on
 Debian/Ubuntu) and, for drag-and-drop, on tkinterdnd2 (installed with "pip install codext[gui]") ; without the latter,
 the text can still be pasted or opened.
"""
import json
import multiprocessing
import os
import sys
from time import perf_counter

from .__common__ import *
from .__info__ import __version__
from .crack import crack, crackable
from .guess import guess, rank, stopfunc


__all__ = ["apply_layers", "crack_layer", "crack_target", "filter_codecs", "parse_layers", "rank_layer", "run_guess"]

SETTINGS_FILE = os.path.expanduser("~/.codext-gui.json")
# the default stop function of guessing (outside the window) is the strict one, as the "text" one also accepts an
#  intermediate encoding that happens to be printable with a low entropy (e.g. Base64), stopping the search too early
STOP_FUNCTIONS = ["text_strict", "text", "printables", "flag", "regex"]
STOP_DESCRIPTIONS = {
    'text_strict': "looks like a natural language text",
    'text':        "printable with a low entropy",
    'printables':  "only printable characters",
    'flag':        "contains \"flag\" (also in leetspeak)",
    'regex':       "matches the pattern",
}
# suggested patterns for the regex stop function (the recent patterns being listed before them)
PATTERN_PRESETS = [r"[Ff][Ll][Aa][Gg]\{[^}]*\}", r"[A-Za-z0-9_]+\{[^}]*\}", r"https?://\S+",
                   r"[\w.+-]+@[\w-]+\.[\w.-]+"]
# window defaults: a single layer of encoding searched for the given regular expression
DEFAULT_SETTINGS = {'stop': "regex", 'pattern': "", 'icase': False, 'depth': 1, 'timeout': 30, 'recent': [],
                    'theme': "system", 'find_all': False, 'categories': [], 'codecs': "", 'layers': [],
                    'geometry': "1000x760"}
# value of a layer whose codec is to be guessed (among the selected codecs)
GUESS_LAYER = "(guess)"
# number of layers per row in the window
LAYERS_PER_ROW = 5
# themes of the window: following the light or dark mode of the system, or forced
THEMES = ["system", "light", "dark"]
# colors of the light theme (close to the defaults of the "clam" theme) and of the dark theme
PALETTES = {
    'light': {'bg': "#dcdad5", 'fg': "#000000", 'field': "#ffffff", 'button': "#dcdad5", 'active': "#eeebe7",
              'border': "#9e9a91", 'trough': "#bab5ab", 'select': "#4a6984", 'selfg': "#ffffff", 'disabled': "#999999",
              'hint': "#555555", 'tip_bg': "#ffffe0", 'tip_fg': "#000000", 'drop': "#e6f0fb", 'focus': "#4a90d9",
              'frame': "#bbbbbb"},
    'dark':  {'bg': "#2b2b2b", 'fg': "#e0e0e0", 'field': "#1e1e1e", 'button': "#3c3f41", 'active': "#4a4d50",
              'border': "#555555", 'trough': "#333333", 'select': "#3d6a99", 'selfg': "#ffffff", 'disabled': "#777777",
              'hint': "#9a9a9a", 'tip_bg': "#3c3f41", 'tip_fg': "#e0e0e0", 'drop': "#23384f", 'focus': "#4a90d9",
              'frame': "#555555"},
}
# period of the check of the mode of the system (in milliseconds), so that the window follows its changes
SYSTEM_THEME_CHECK = 5000
MAX_RECENT = 10
# only the beginning of a large input is analyzed for its summary
ANALYZE_MAX = 65536


def dropped_items(data, splitlist):
    """ Get the content of the dropped data: the content of the dropped files (as bytes, concatenated), or the dropped
         text itself if it is not a list of existing files.

    :param data:      data of the drop event (a Tcl list of paths for files, the text itself for a text)
    :param splitlist: function splitting a Tcl list (e.g. a widget's tk.splitlist)
    """
    try:
        paths = [p[7:] if p.startswith("file://") else p for p in splitlist(data)]
    except Exception:
        paths = []
    if len(paths) > 0 and all(os.path.isfile(p) for p in paths):
        content = b""
        for p in paths:
            with open(p, 'rb') as f:
                content += f.read()
        return content
    return data


def stop_function(name="text_strict", pattern=None, icase=False):
    """ Get the stop function of the guess mode with the given name, the regex one being built from the pattern
         (case-insensitive if icase). """
    if name == "regex":
        if not pattern:
            raise ValueError("A pattern is required for the regex stop function (enter one in the Pattern field)")
        pattern = ("(?i)" if icase else "") + pattern
        re.compile(pattern)
        return stopfunc.regex(pattern)
    try:
        return getattr(stopfunc, name)
    except AttributeError:
        raise ValueError(f"Unknown stop function '{name}'")


def effective_stop(name, pattern):
    """ Get the stop function to be used and a note for the user: without a pattern, the regex stop function falls back
         to the strict text one, rather than failing (e.g. when a text is dropped before entering a pattern). """
    if name == "regex" and not (pattern or "").strip():
        return "text_strict", "no pattern, searched for a text"
    return name, None


def run_guess(text, stop="text_strict", pattern=None, max_depth=5, timeout=None, include=None, exclude=None,
              icase=False, raw=False, find_all=False, layers=None):
    """ Guess the encodings of the given text (str or bytes), with the trailing newlines stripped as by "codext guess".
         The search stops at the first output that satisfies the stop function, unless find_all (then searching until
         the maximum depth or the timeout, as with "codext guess --do-not-stop"). The layers (see parse_layers) fix the
         codecs of some layers, the others being guessed.

    :return: list of (chain of encodings, output) tuples, in the order they were found, the output being a str unless
              raw (then as returned by the codecs, str or bytes)
    """
    if isinstance(text, bytes):
        text = text.rstrip(b"\r\n")
    else:
        text = text.rstrip("\r\n")
    if len(text) == 0:
        return []
    r = guess(text, stop_function(stop, pattern, icase), max_depth=max_depth, include=include, exclude=exclude,
              timeout=timeout, stop=not find_all, layers=layers)
    return [(tuple(enc), out if raw else ensure_str(out)) for enc, out in r.items() if len(enc) > 0]


def filter_codecs(text, names=None):
    """ Get the choices of the list of a layer for the text typed in its field: GUESS_LAYER, then the codec names (all
         of them if none given) starting with the text (case-insensitive, e.g. "c"), the name equal to it first, then,
         from 3 characters or several words, the other names holding every word of it (e.g. "fence" or "rot prog") ; a
         name typed with its parameters (e.g. "rot-13") is searched without them, and all the names are given when the
         text is empty, GUESS_LAYER or matches no name. """
    names = list_encodings() if names is None else list(names)
    text = (text or "").strip().lower()
    if text in ("", GUESS_LAYER):
        return [GUESS_LAYER] + names
    for t in (text, re.split(r"[-_ ]?\d", text)[0].strip()):
        if t == "":
            continue
        words = t.split()
        first = sorted([n for n in names if n.lower().startswith(t)], key=lambda n: n.lower() != t)
        others = [n for n in names if n not in first and all(w in n.lower() for w in words)] \
                 if len(t) >= 3 or len(words) > 1 else []
        if first or others:
            return [GUESS_LAYER] + first + others
    return [GUESS_LAYER] + names


def parse_layers(values):
    """ Get the layers to be given to the guess mode from the values of the layers in the window (in decoding order):
         None for a layer to be guessed (empty or GUESS_LAYER), else its encoding name, checked to exist. """
    layers = []
    for i, v in enumerate(values, 1):
        v = (v or "").strip()
        if v in ("", GUESS_LAYER):
            layers.append(None)
            continue
        try:
            lookup(v, False)
        except LookupError:
            raise ValueError(f"Unknown encoding '{v}' in layer {i}")
        layers.append(v)
    return layers


def apply_layers(text, layers, encode=False, left=None):
    """ Decode the given text (str or bytes) with the codecs of the given layers, in their order (decoding order), or
         encode it with them in the reverse order, so that decoding the result with the same layers gives the text back.
         Every layer must be fixed (see parse_layers). As for guessing, the trailing newlines of a text to be decoded
         are stripped. When a codec fails on characters it does not handle (e.g. the braces of a flag for a cipher on
         letters), they are left as is (errors="leave", for the codecs supporting it), as codext.crack does.

    :param left: list to which the encodings that left characters as is are appended, if given
    :return: (chain of encodings, in the order they were applied, output)
    """
    if len(layers) == 0 or any(l is None for l in layers):
        raise ValueError("Set the codec of every layer to encode or decode")
    if not encode:
        text = text.rstrip(b"\r\n" if isinstance(text, bytes) else "\r\n")
    chain, apply = list(reversed(layers)) if encode else list(layers), codecs.encode if encode else codecs.decode
    for e in chain:
        try:
            text = apply(text, e)
        except Exception as ex:
            try:
                text = apply(text, e, "leave")
            except Exception:
                raise ValueError(f"{['Decoding', 'Encoding'][encode]} with '{e}' failed: {ex}")
            if left is not None:
                left.append(e)
    return tuple(chain), text


def rank_layer(text, layers=None, include=None, exclude=None, limit=None, raw=False):
    """ Rank the codecs of the first layer that is not set (see parse_layers), or of the layer following them if all
         of them are set, for the text (str or bytes) once decoded with the layers set before it, as the guess mode
         ranks the codecs to be tried (see codext.rank), among the included ones (see codec_selection).

    :return: (index of the ranked layer, from 0, chain of the codecs decoded before it, list of (score, encoding,
              output) tuples from the best score, the outputs being str unless raw)
    """
    layers = list(layers or [])
    k = next((i for i, l in enumerate(layers) if l is None), len(layers))
    if k > 0:
        chain, text = apply_layers(text, layers[:k])
    else:
        chain, text = (), text.rstrip(b"\r\n" if isinstance(text, bytes) else "\r\n")
    if len(text) == 0:
        return k, chain, []
    r = rank(text, include=include, exclude=exclude, limit=-1 if limit is None else limit)
    return k, chain, [(score, enc, out if raw else ensure_str(out)) for (score, out), enc in r]


def crack_target(layers):
    """ Get the index (from 0) of the layer to be cracked and the name of its cipher: the first layer set to the bare
         name of a cipher that can be cracked (e.g. "vigenere" or "affine", without key), that is, defining a crack
         function or listing several encodings for the guess mode (e.g. "railfence" or "rot"). """
    for i, v in enumerate(layers or []):
        if not v:
            continue
        try:
            ci = lookup(v, False)
        except LookupError:
            continue
        name = ci.parameters.get('name', ci.name)
        if v == name and (ci.parameters.get('crack') is not None or ci.parameters.get('category') == "cipher" and
                          len(ci.parameters.get('guess') or []) > 1):
            return i, name
    raise ValueError("Set a layer to a cipher to crack, without its key (e.g. " + ", ".join(crackable()) + ")")


def crack_layer(text, layers=None, limit=None, max_key_length=None, timeout=None, raw=False, pattern=None):
    """ Crack the cipher of the layer given by crack_target, for the text (str or bytes) once decoded with the layers
         set before it (see codext.crack), the outputs matching the given pattern (a regular expression, e.g. the
         prefix of a flag) coming first, as the statistics cannot tell the right key on a short ciphertext.

    :return: (index of the cracked layer, from 0, chain of the codecs decoded before it, list of (score, encoding,
              output) tuples from the best score, the outputs being str unless raw)
    """
    layers = list(layers or [])
    k, name = crack_target(layers)
    if any(l is None for l in layers[:k]):
        raise ValueError(f"Set the codecs of the layers before layer {k + 1} to crack it")
    if k > 0:
        chain, text = apply_layers(text, layers[:k])
    else:
        chain, text = (), text.rstrip(b"\r\n" if isinstance(text, bytes) else "\r\n")
    if len(text) == 0:
        return k, chain, []
    r = crack(text, name, -1 if pattern else limit if limit is not None else -1, max_key_length, timeout)
    if pattern:
        rx = re.compile(pattern)
        r = sorted(r, key=lambda x: rx.search(ensure_str(x[2])) is None)
        r = r if limit is None or limit < 0 else r[:limit]
    return k, chain, [(score, enc, out if raw else ensure_str(out)) for score, enc, out in r]


def select_codecs(categories=None, pattern=None):
    """ Get the names of the codecs of the given categories (all if none) whose names match the given pattern (a regular
         expression searched in the names, all if none). """
    names = list_encodings(*categories) if categories else list_encodings()
    pattern = (pattern or "").strip()
    if pattern:
        rx = re.compile(pattern)
        names = [n for n in names if rx.search(n)]
    return names


def codec_selection(categories=None, pattern=None):
    """ Get the inclusion list for guessing from the selected categories and the pattern of codec names (see
         select_codecs), with the number of selected codecs. Without a pattern, this is the list of categories (None
         for all of them) ; with a pattern, this is the list of the encodings that the selected codecs try while
         guessing, as a codec name given to the guess mode would also select the codecs whose names contain it (e.g.
         "base32" would also select "base32768"). """
    categories = list(categories or [])
    names = select_codecs(categories)
    selected = select_codecs(categories, pattern)
    if len(selected) == 0:
        raise ValueError("No codec matches the selected categories and codec names")
    if len(selected) == len(names):
        return categories or None, len(selected)
    encodings = []
    for name in selected:
        try:
            encodings.extend(lookup(name, False).parameters.get('guess') or [])
        except (LookupError, AttributeError):
            pass
    if len(encodings) == 0:
        raise ValueError("None of the selected codecs is tried while guessing")
    return list(dict.fromkeys(encodings)), len(selected)


def describe_input(data):
    """ Summarize the given input in one line: its length, its alphabet and the main hint of its analysis. """
    from .analyze import analyze
    if len(data) == 0:
        return ""
    r = analyze(data[:ANALYZE_MAX])
    unit = "byte" if isinstance(data, bytes) else "character"
    parts = [f"{len(data)} {unit}{['', 's'][len(data) > 1]}"]
    hint = r['hints'][0] if r['hints'] else None
    # the hint about the alphabet already names it
    if r['alphabet'] and not (hint or "").startswith("It only holds"):
        parts.append(f"{r['alphabet']} alphabet")
    if hint:
        parts.append(hint)
    return " - ".join(parts)


def load_settings(path=SETTINGS_FILE):
    """ Load the settings of the window, falling back to the defaults for the missing or invalid ones. """
    s = dict(DEFAULT_SETTINGS)
    try:
        with open(path) as f:
            loaded = json.load(f)
    except (OSError, ValueError):
        return s
    if not isinstance(loaded, dict):
        return s
    for k, v in loaded.items():
        if k in s and type(v) is type(s[k]):
            s[k] = v
    s['depth'], s['timeout'] = max(1, min(10, s['depth'])), max(1, min(3600, s['timeout']))
    s['recent'] = [p for p in s['recent'] if isinstance(p, str)][:MAX_RECENT]
    s['categories'] = [c for c in s['categories'] if c in list_categories()]
    s['layers'] = [l if isinstance(l, str) else "" for l in s['layers']][:10]
    if s['stop'] not in STOP_FUNCTIONS and not s['stop'].startswith("lang_"):
        s['stop'] = DEFAULT_SETTINGS['stop']
    if s['theme'] not in THEMES:
        s['theme'] = DEFAULT_SETTINGS['theme']
    return s


def save_settings(settings, path=SETTINGS_FILE):
    """ Save the settings of the window, ignoring a failure (e.g. a read-only home directory). """
    try:
        with open(path, 'w') as f:
            json.dump(settings, f, indent=2)
    except OSError:
        pass


def add_recent(recent, pattern):
    """ Put the given pattern first in the list of recent patterns. """
    if not pattern:
        return recent
    return ([pattern] + [p for p in recent if p != pattern])[:MAX_RECENT]


def _run(cmd):  # pragma: no cover
    """ Run a command and get its output, for reading a setting of the system. """
    import subprocess
    return subprocess.run(cmd, capture_output=True, text=True, timeout=2).stdout.strip()


def system_theme(run=_run, platform=None, env=None, kdeglobals=None):
    """ Get the mode of the system ("dark" or "light", the latter by default if it cannot be determined):
    - Windows: the "AppsUseLightTheme" value of the registry
    - macOS:   the "AppleInterfaceStyle" global setting ("Dark" in dark mode)
    - others:  the GTK_THEME environment variable (e.g. "Adwaita:dark"), the color scheme of GNOME ("prefer-dark") or,
                when not set, its GTK theme (e.g. "Yaru-dark"), then the color scheme of KDE (e.g. "BreezeDark")
    
    :param run:        function running a command and returning its output
    :param platform:   platform (sys.platform by default)
    :param env:        environment variables (os.environ by default)
    :param kdeglobals: path to the settings of KDE (~/.config/kdeglobals by default)
    """
    platform, env = platform or sys.platform, os.environ if env is None else env
    try:
        if platform == "win32":  # pragma: no cover
            import winreg
            key = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
                return "light" if winreg.QueryValueEx(k, "AppsUseLightTheme")[0] else "dark"
        if platform == "darwin":
            return "dark" if run(["defaults", "read", "-g", "AppleInterfaceStyle"]).lower() == "dark" else "light"
    except Exception:
        return "light"
    if ":dark" in env.get("GTK_THEME", "").lower():
        return "dark"
    try:
        scheme = run(["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"]).strip("'")
        if scheme in ("prefer-dark", "prefer-light"):
            return scheme[7:]
        if "dark" in run(["gsettings", "get", "org.gnome.desktop.interface", "gtk-theme"]).lower():
            return "dark"
    except Exception:
        pass
    try:
        with open(kdeglobals or os.path.expanduser("~/.config/kdeglobals")) as f:
            for line in f:
                if line.startswith("ColorScheme=") and "dark" in line.lower():
                    return "dark"
    except OSError:
        pass
    return "light"


def resolve_theme(theme, system=system_theme):
    """ Get the theme to be applied ("dark" or "light") for the chosen one (system, light or dark). """
    return system() if theme == "system" else theme if theme in PALETTES else "light"


def _search(queue, text, kwargs):  # pragma: no cover
    """ Run the search in a separate process, so that it can be cancelled, putting its result into the queue. """
    t0 = perf_counter()
    try:
        queue.put(("ok", run_guess(text, raw=True, **kwargs), perf_counter() - t0))
    except Exception as e:
        queue.put(("error", f"{e.__class__.__name__}: {e}" if str(e) == "" else str(e), perf_counter() - t0))


def _rank(queue, text, kwargs):  # pragma: no cover
    """ Rank the codecs of a layer in a separate process, as for the search (see _search). """
    t0 = perf_counter()
    try:
        queue.put(("rank", rank_layer(text, raw=True, **kwargs), perf_counter() - t0))
    except Exception as e:
        queue.put(("error", f"{e.__class__.__name__}: {e}" if str(e) == "" else str(e), perf_counter() - t0))


def _crack(queue, text, kwargs):  # pragma: no cover
    """ Crack the cipher of a layer in a separate process, as for the search (see _search). """
    t0 = perf_counter()
    try:
        queue.put(("crack", crack_layer(text, raw=True, **kwargs), perf_counter() - t0))
    except Exception as e:
        queue.put(("error", f"{e.__class__.__name__}: {e}" if str(e) == "" else str(e), perf_counter() - t0))


class _Tooltip(object):  # pragma: no cover
    """ A tooltip shown when the mouse stays over a widget, a single one being shown at a time (it is hidden when the
         mouse leaves the widget, on a click or a key press anywhere, or when the focus changes). """
    current = scheduled = None

    def __init__(self, tk, widget, text, colors=None):
        self.tk, self.widget, self.text, self.tip, self.job = tk, widget, text, None, None
        self.colors = colors or (lambda: ("#ffffe0", "#000000"))
        widget.bind("<Enter>", self.schedule, add="+")
        for seq in ("<Leave>", "<ButtonPress>", "<KeyPress>", "<FocusIn>", "<FocusOut>", "<Destroy>"):
            widget.bind(seq, self.hide, add="+")

    @classmethod
    def hide_current(cls, event=None):
        for t in (cls.current, cls.scheduled):
            if t is not None:
                t.hide()

    def pointer_over(self):
        try:
            w = self.widget.winfo_containing(*self.widget.winfo_pointerxy())
        except (KeyError, self.tk.TclError):
            return False
        return w is not None and (w == self.widget or str(w).startswith(str(self.widget) + "."))

    def schedule(self, event=None):
        _Tooltip.hide_current()
        self.job = self.widget.after(600, self.show)
        _Tooltip.scheduled = self

    def show(self):
        self.job = None
        if _Tooltip.scheduled is self:
            _Tooltip.scheduled = None
        # the pointer may have left the widget without a Leave event (e.g. while the list of a combobox was open)
        if not self.pointer_over():
            return
        _Tooltip.hide_current()
        x, y = self.widget.winfo_rootx() + 10, self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.tip = tw = self.tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        bg, fg = self.colors()
        self.tk.Label(tw, text=self.text, justify="left", background=bg, foreground=fg, relief="solid",
                      borderwidth=1, padx=6, pady=3, wraplength=400).pack()
        _Tooltip.current = self

    def hide(self, event=None):
        if self.job:
            self.widget.after_cancel(self.job)
            self.job = None
        if _Tooltip.scheduled is self:
            _Tooltip.scheduled = None
        if self.tip:
            try:
                self.tip.destroy()
            except self.tk.TclError:
                pass
            self.tip = None
        if _Tooltip.current is self:
            _Tooltip.current = None


class _CodecSearch(object):  # pragma: no cover
    """ The list of the codecs matching the text typed in the field of a layer (see filter_codecs), shown below it while
         typing, without taking the focus: Up and Down select a codec, Enter or a click picks it, Escape closes it. """
    IGNORED = {"Up", "Down", "Return", "KP_Enter", "Escape", "Tab", "ISO_Left_Tab", "Left", "Right", "Home", "End",
               "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R", "Prior", "Next"}

    def __init__(self, tk, entry, var, names, colors, complete=None):
        self.tk, self.entry, self.var, self.names, self.colors, self.complete = tk, entry, var, names, colors, complete
        self.top = self.lb = None
        entry.bind("<KeyRelease>", self.on_key, add="+")
        entry.bind("<Down>", lambda e: self.move(1))
        entry.bind("<Up>", lambda e: self.move(-1))
        entry.bind("<Return>", self.on_return)
        entry.bind("<KP_Enter>", self.on_return)
        entry.bind("<Escape>", lambda e: self.hide() if self.visible() else None)
        entry.bind("<FocusOut>", lambda e: entry.after(150, self.check_focus), add="+")
        entry.bind("<Destroy>", lambda e: self.hide(), add="+")

    def visible(self):
        return self.top is not None

    def matches(self):
        text = self.var.get().strip()
        m = filter_codecs(text, self.names)[1:]
        # nothing to search, or no codec found (all of them listed)
        return [] if text in ("", GUESS_LAYER) or len(m) == len(self.names) or m == [text] else m

    def on_key(self, event):
        if event.keysym in self.IGNORED:
            return
        m = self.matches()
        self.show(m) if len(m) > 0 else self.hide()

    def show(self, matches):
        tk, e = self.tk, self.entry
        if self.top is None:
            self.top = tw = tk.Toplevel(e)
            tw.wm_overrideredirect(True)
            self.lb = lb = tk.Listbox(tw, activestyle="none", exportselection=False, takefocus=0, relief="solid",
                                      borderwidth=1, highlightthickness=0)
            lb.pack(fill="both", expand=True)
            # a click picks the codec before the listbox could take the focus
            lb.bind("<ButtonPress-1>", self.on_click)
        bg, fg, sbg, sfg = self.colors()
        self.lb.configure(background=bg, foreground=fg, selectbackground=sbg, selectforeground=sfg,
                          height=min(12, len(matches)), width=max(e.cget("width"), max(map(len, matches)) + 1))
        self.lb.delete(0, "end")
        self.lb.insert("end", *matches)
        self.top.wm_geometry(f"+{e.winfo_rootx()}+{e.winfo_rooty() + e.winfo_height()}")
        self.top.lift()

    def hide(self):
        if self.top is not None:
            try:
                self.top.destroy()
            except self.tk.TclError:
                pass
            self.top = self.lb = None

    def check_focus(self):
        try:
            if self.entry.focus_get() != self.entry:
                self.hide()
        except (KeyError, self.tk.TclError):
            self.hide()

    def move(self, step):
        if not self.visible():
            return None
        lb, sel = self.lb, self.lb.curselection()
        i = max(0, min(lb.size() - 1, (sel[0] + step) if sel else (0 if step > 0 else lb.size() - 1)))
        lb.selection_clear(0, "end")
        lb.selection_set(i)
        lb.see(i)
        return "break"

    def pick(self, name):
        self.var.set(name)
        self.hide()
        self.entry.focus_set()
        self.entry.icursor("end")
        self.entry.selection_clear()

    def on_click(self, event):
        self.pick(self.lb.get(self.lb.nearest(event.y)))
        return "break"

    def on_return(self, event=None):
        if self.visible() and self.lb.curselection():
            self.pick(self.lb.get(self.lb.curselection()[0]))
        else:
            self.hide()
            if self.complete:
                self.complete()
        return "break"


class _App(object):  # pragma: no cover
    """ The window of the graphical tool. """
    def __init__(self, tk, ttk, scrolledtext, dnd=None, settings_file=SETTINGS_FILE):
        from tkinter import filedialog, font
        self.tk, self.ttk, self.filedialog, self.settings_file = tk, ttk, filedialog, settings_file
        self.settings = load_settings(settings_file)
        self.root = dnd[0].Tk() if dnd else tk.Tk()
        self.root.title(f"CodExt {__version__}")
        self.root.geometry(self.settings['geometry'])
        self.root.minsize(760, 520)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        # a click or a key press anywhere hides the tooltip shown, as when another control is selected
        for seq in ("<ButtonPress>", "<KeyPress>"):
            self.root.bind_all(seq, _Tooltip.hide_current, add="+")
        # the lists of the codecs matching the text of a layer stay below its field, hence they are closed when the
        #  window is moved or resized
        self.searches = []
        self.root.bind("<Configure>", lambda e: e.widget is self.root and [s.hide() for s in self.searches],
                       add="+")
        self.results, self.process, self.queue, self.data, self.t0, self.info_job = [], None, None, None, 0., None
        self.task, self.rank_win = "Guessing", None
        self.style, self.current_theme, self.palette = ttk.Style(self.root), None, PALETTES['light']
        self.native_theme, self.comboboxes = self.style.theme_use(), []
        self.rowheight = int(font.nametofont("TkDefaultFont").metrics("linespace") * 1.4)
        self.theme = tk.StringVar(value=self.settings['theme'])
        mono = font.nametofont("TkFixedFont").copy()
        mono.configure(size=max(11, abs(mono.cget("size"))))
        frm = ttk.Frame(self.root, padding=10)
        frm.pack(fill="both", expand=True)
        # layout: the input and the output side by side, above the search parameters and the results, in panes that
        #  can be resized
        main = ttk.PanedWindow(frm, orient="vertical")
        io = ttk.PanedWindow(main, orient="horizontal")
        left = ttk.Frame(io, padding=(0, 0, 4, 0))
        lower = ttk.Frame(main)
        # header: how to use the window and its theme
        head = ttk.Frame(frm)
        head.pack(fill="x", pady=(0, 6))
        hint = "Drop a text or a file in the input area, paste a text or open a file, then Guess (Ctrl+Enter)" if dnd \
               else "Paste a text in the input area or open a file, then Guess (Ctrl+Enter) ; install codext[gui] for " \
                    "drag-and-drop"
        ttk.Label(head, text=hint).pack(side="left")
        cb = ttk.Combobox(head, values=[t.capitalize() for t in THEMES], width=7, state="readonly")
        cb.set(self.theme.get().capitalize())
        cb.pack(side="right", padx=(4, 0))
        cb.bind("<<ComboboxSelected>>", lambda e: self.theme.set(e.widget.get().lower()) or self.apply_theme())
        self.comboboxes.append(cb)
        self.tooltip(cb, "Theme of the window: following the light or dark mode of the system, or forced")
        ttk.Label(head, text="Theme:").pack(side="right")
        # input area, accepting dropped texts and files
        bar = ttk.Frame(left)
        bar.pack(fill="x")
        ttk.Label(bar, text="Input").pack(side="left")
        b = ttk.Button(bar, text="Open file...", command=self.open_file)
        b.pack(side="right")
        self.tooltip(b, "Load the content of a file to be guessed (Ctrl+O)")
        self.input = scrolledtext.ScrolledText(left, height=12, wrap="char", undo=True, font=mono, relief="flat",
                                               borderwidth=1, highlightthickness=2)
        self.input.pack(fill="both", expand=True, pady=(4, 2))
        if dnd:
            self.input.drop_target_register(dnd[1].DND_FILES, dnd[1].DND_TEXT)
            self.input.dnd_bind("<<DropEnter>>", lambda e: self.highlight(True) or e.action)
            self.input.dnd_bind("<<DropLeave>>", lambda e: self.highlight(False) or e.action)
            self.input.dnd_bind("<<Drop>>", self.on_drop)
        self.input.bind("<<Modified>>", self.on_modified)
        # a line describing the content under each text area, never empty (" " when there is nothing to describe) so
        #  that both text areas always get the same height
        self.info = tk.StringVar(value=" ")
        ttk.Label(left, textvariable=self.info, style="Hint.TLabel").pack(anchor="w")
        io.add(left, weight=1)
        # transfers between the input and the output, with arrows drawn as images (the X11 core fonts may lack the
        #  arrow characters), recolored with the theme
        mid = ttk.Frame(io)
        self.arrows = {d: tk.PhotoImage(width=18, height=13) for d in ("right", "left")}
        box = ttk.Frame(mid)
        box.place(relx=.5, rely=.5, anchor="center")
        b = ttk.Button(box, image=self.arrows['right'], command=self.input_to_output)
        b.pack(pady=(0, 6))
        self.tooltip(b, "Show the input in the output area (as the first result), e.g. to copy or save it")
        b = ttk.Button(box, image=self.arrows["left"], command=self.use_output)
        b.pack()
        self.tooltip(b, "Replace the input with the output, e.g. to guess an encoded text or to decode it further")
        mid.configure(width=44)
        io.add(mid, weight=0)
        right = ttk.Frame(io, padding=(4, 0, 0, 0))
        bar = ttk.Frame(right)
        bar.pack(fill="x")
        ttk.Label(bar, text="Output").pack(side="left")
        self.tooltip(bar.winfo_children()[0], "Output of the result selected in the list below")
        b = ttk.Button(bar, text="Save...", command=self.save)
        b.pack(side="right")
        self.tooltip(b, "Save the output to a file, as is (Ctrl+S)")
        b = ttk.Button(bar, text="Copy", command=self.copy)
        b.pack(side="right", padx=6)
        self.tooltip(b, "Copy the output to the clipboard (Ctrl+Shift+C)")
        self.output = scrolledtext.ScrolledText(right, height=12, wrap="char", state="disabled", font=mono,
                                                relief="flat", borderwidth=1, highlightthickness=1)
        self.output.pack(fill="both", expand=True, pady=(4, 2))
        self.output_info = tk.StringVar(value=" ")
        ttk.Label(right, textvariable=self.output_info, style="Hint.TLabel").pack(anchor="w")
        io.add(right, weight=1)
        main.add(io, weight=3)
        # options
        opts = ttk.LabelFrame(lower, text="Search", padding=(8, 4))
        opts.pack(fill="x", pady=(8, 8))
        row1 = ttk.Frame(opts)
        row1.pack(fill="x")
        ttk.Label(row1, text="Stop when the output").pack(side="left")
        self.stop = tk.StringVar(value=self.settings['stop'])
        names = STOP_FUNCTIONS + sorted(n for n in dir(stopfunc) if n.startswith("lang_"))
        self.stop_cb = ttk.Combobox(row1, values=[self._stop_label(n) for n in names], width=30, state="readonly")
        self.stop_cb.set(self._stop_label(self.stop.get()))
        self.stop_cb.pack(side="left", padx=(4, 10))
        self.stop_cb.bind("<<ComboboxSelected>>", self.on_stop_selected)
        self.tooltip(self.stop_cb, "Condition for an output to be considered as decoded (stop function)")
        ttk.Label(row1, text="Pattern:").pack(side="left")
        self.pattern = tk.StringVar(value=self.settings['pattern'])
        self.pattern_cb = ttk.Combobox(row1, textvariable=self.pattern, width=26,
                                       values=self.settings['recent'] + [p for p in PATTERN_PRESETS if p not in
                                                                         self.settings['recent']])
        self.pattern_cb.pack(side="left", padx=(4, 4))
        self.tooltip(self.pattern_cb, "Regular expression searched in the outputs (e.g. a flag format) ; pick a "
                                      "suggested or recent one from the list.\nWithout a pattern, the search looks "
                                      "for a natural language text.")
        self.icase = tk.BooleanVar(value=self.settings['icase'])
        self.icase_cb = ttk.Checkbutton(row1, text="Ignore case", variable=self.icase)
        self.icase_cb.pack(side="left", padx=(0, 10))
        ttk.Label(row1, text="Timeout:").pack(side="left")
        self.timeout = tk.IntVar(value=self.settings['timeout'])
        sp = ttk.Spinbox(row1, from_=1, to=3600, textvariable=self.timeout, width=5)
        sp.pack(side="left", padx=(4, 2))
        ttk.Label(row1, text="s").pack(side="left")
        self.tooltip(sp, "Maximum duration of the search, then showing the results found so far")
        # codecs to be considered: the selected categories (all by default), then those whose names match the pattern
        row2 = ttk.Frame(opts)
        row2.pack(fill="x", pady=(6, 0))
        ttk.Label(row2, text="Codecs:").pack(side="left")
        self.categories = [c for c in self.settings['categories'] if c in list_categories()]
        self.cat_button = ttk.Button(row2, command=self.choose_categories, width=28)
        self.cat_button.pack(side="left", padx=(4, 10))
        self.tooltip(self.cat_button, "Categories of codecs to be considered while guessing (all by default)")
        ttk.Label(row2, text="Codec names:").pack(side="left")
        self.codecs = tk.StringVar(value=self.settings['codecs'])
        e = ttk.Entry(row2, textvariable=self.codecs, width=26)
        e.pack(side="left", padx=(4, 10))
        self.tooltip(e, "Regular expression on the names of the codecs to be considered (e.g. \"base|rot\" or "
                        "\"^url$\"), within the selected categories ; empty for all")
        self.codecs_info = tk.StringVar()
        ttk.Label(row2, textvariable=self.codecs_info, style="Hint.TLabel").pack(side="left")
        self.find_all = tk.BooleanVar(value=self.settings['find_all'])
        b = ttk.Checkbutton(row2, text="Find all matches", variable=self.find_all)
        b.pack(side="right")
        self.tooltip(b, "Do not stop at the first output that matches: keep searching until all the layers are "
                        "explored or the timeout is reached, listing every match")
        self.codecs.trace_add("write", lambda *a: self.update_codecs())
        self.update_codecs()
        # layers of encoding, in decoding order: their number (search depth) and the codec of each one, to be guessed
        #  among the selected codecs or fixed
        row3 = ttk.Frame(opts)
        row3.pack(fill="x", pady=(6, 2))
        ttk.Label(row3, text="Layers:").pack(side="left", anchor="n", pady=(3, 0))
        self.depth = tk.IntVar(value=self.settings['depth'])
        sp = ttk.Spinbox(row3, from_=1, to=10, textvariable=self.depth, width=3, command=self.build_layers)
        sp.pack(side="left", anchor="n", padx=(4, 10))
        sp.bind("<KeyRelease>", lambda e: self.build_layers())
        self.tooltip(sp, "Number of layers of encoding (search depth) ; more guessed layers take longer")
        self.layers_frm = ttk.Frame(row3)
        self.layers_frm.pack(side="left", fill="x")
        self.layer_vars, self.layer_cbs = [], []
        values = self.settings['layers']
        self.build_layers(values)
        self.on_stop_selected()
        # actions
        acts = ttk.Frame(lower)
        acts.pack(fill="x", pady=(0, 8))
        self.button = ttk.Button(acts, text="Guess", command=self.toggle, width=8)
        self.button.pack(side="left")
        self.tooltip(self.button, "Start the search (Ctrl+Enter) or cancel it (Escape)")
        self.decode_button = b = ttk.Button(acts, text="Decode", command=lambda: self.apply(False), width=8)
        b.pack(side="left", padx=(6, 0))
        self.tooltip(b, "Decode the input with the codecs of the layers, in their order (every layer must be set)")
        self.encode_button = b = ttk.Button(acts, text="Encode", command=lambda: self.apply(True), width=8)
        b.pack(side="left", padx=(6, 0))
        self.tooltip(b, "Encode the input with the codecs of the layers, in their reverse order, so that decoding the "
                        "result with the same layers gives the input back (every layer must be set)")
        b = ttk.Button(acts, text="Rank", command=self.start_ranking, width=8)
        b.pack(side="left", padx=(6, 0))
        self.tooltip(b, "Rank the codecs of the first layer that is not set yet (among the selected codecs), once the "
                        "input is decoded with the layers set before it, as guessing tries them, from the most "
                        "probable one (Ctrl+R)")
        b = ttk.Button(acts, text="Crack", command=self.start_cracking, width=8)
        b.pack(side="left", padx=(6, 0))
        self.tooltip(b, "Recover the key of the cipher of the first layer set to a cipher without its key (e.g. "
                        "\"vigenere\" or \"affine\"), once the input is decoded with the layers set before it, then "
                        "list the most likely keys with their outputs, the ones matching the pattern first (Ctrl+K)")
        b = ttk.Button(acts, text="Clear", command=self.clear, width=8)
        b.pack(side="left", padx=6)
        self.tooltip(b, "Clear the input and the results (Ctrl+L)")
        # the progress bar is packed before the status, so that a long status does not squeeze it
        self.progress = ttk.Progressbar(acts, mode="determinate", length=120)
        self.progress.pack(side="right")
        self.status = tk.StringVar(value="Ready")
        ttk.Label(acts, textvariable=self.status).pack(side="left", padx=10)
        self.update_layers()
        # results: the chains of codecs with a preview of their outputs (the selected one being shown in the output area)
        top = ttk.Frame(lower)
        top.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(top, columns=("codecs", "preview"), show="headings", height=6, selectmode="browse")
        self.tree.heading("codecs", text="Codecs (in decoding order)", anchor="w")
        self.tree.heading("preview", text="Output", anchor="w")
        self.tree.column("codecs", width=260, stretch=False)
        self.tree.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(top, orient="vertical", command=self.tree.yview)
        sb.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.tree.bind("<Double-1>", lambda e: self.copy())
        self.tooltip(self.tree, "Double-click a result to copy its output")
        main.add(lower, weight=2)
        main.pack(fill="both", expand=True)
        # keyboard shortcuts, also bound on the text areas so that their own bindings (e.g. Ctrl+O inserting a line)
        #  do not apply
        for seq, f in [("<Control-Return>", self.start), ("<Escape>", self.cancel), ("<Control-l>", self.clear),
                       ("<Control-r>", self.start_ranking), ("<Control-k>", self.start_cracking),
                       ("<Control-o>", self.open_file), ("<Control-s>", self.save), ("<Control-C>", self.copy)]:
            for w in (self.root, self.input, self.output):
                w.bind(seq, lambda e, f=f: f() or "break")
        # on X11, Tk binds Ctrl+A to the start of the line and pastes without replacing the selection, unlike the other
        #  platforms and most applications ; Ctrl+A selects all and a paste replaces the selection instead
        for w in (self.input, self.output, self.pattern_cb):
            for seq in ("<Control-a>", "<Control-A>", "<<SelectAll>>"):
                w.bind(seq, self.select_all)
        for w in (self.input, self.pattern_cb):
            w.bind("<<Paste>>", self.paste)
        self.comboboxes += [self.stop_cb, self.pattern_cb]
        self.apply_theme()
        self.root.after(SYSTEM_THEME_CHECK, self.watch_system_theme)
        self.input.focus_set()

    def update_codecs(self):
        cats = self.categories
        label = "All categories" if not cats else ", ".join(cats) if len(cats) <= 3 else f"{len(cats)} categories"
        self.cat_button.configure(text=label if len(label) <= 30 else label[:27] + "...")
        try:
            n = len(select_codecs(cats, self.codecs.get()))
            self.codecs_info.set(f"{n} codec{['', 's'][n > 1]} selected" if n else "no codec selected")
        except re.error:
            self.codecs_info.set("invalid regular expression")

    def choose_categories(self):
        """ Choose the categories of codecs in a dialog, with a check box per category. """
        tk, ttk, p = self.tk, self.ttk, self.palette
        dlg = tk.Toplevel(self.root)
        dlg.title("Categories of codecs")
        dlg.configure(background=p['bg'])
        dlg.transient(self.root)
        dlg.resizable(False, False)
        frm = ttk.Frame(dlg, padding=10)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text="Codecs to be considered while guessing (none checked means all):").grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))
        cats = [c for c in list_categories() if len(list_encodings(c)) > 0]
        vars_ = {}
        for i, c in enumerate(cats):
            vars_[c] = v = tk.BooleanVar(value=c in self.categories)
            ttk.Checkbutton(frm, text=f"{c} ({len(list_encodings(c))})", variable=v).grid(
                row=1 + i // 3, column=i % 3, sticky="w", padx=(0, 16), pady=2)
        btns = ttk.Frame(frm)
        btns.grid(row=2 + (len(cats) - 1) // 3, column=0, columnspan=3, sticky="ew", pady=(10, 0))
        ttk.Button(btns, text="All", command=lambda: [v.set(True) for v in vars_.values()]).pack(side="left")
        ttk.Button(btns, text="None", command=lambda: [v.set(False) for v in vars_.values()]).pack(side="left",
                                                                                                    padx=6)

        def _ok(event=None):
            sel = [c for c, v in vars_.items() if v.get()]
            # all the categories checked means no restriction
            self.categories = [] if len(sel) == len(cats) else sel
            self.update_codecs()
            dlg.destroy()

        ttk.Button(btns, text="Cancel", command=dlg.destroy).pack(side="right")
        ttk.Button(btns, text="OK", command=_ok).pack(side="right", padx=6)
        dlg.bind("<Return>", _ok)
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        dlg.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - dlg.winfo_width()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - dlg.winfo_height()) // 3
        dlg.geometry(f"+{max(0, x)}+{max(0, y)}")
        dlg.grab_set()
        return dlg

    def build_layers(self, values=None):
        """ (Re)build the comboboxes of the layers for their number, keeping the codecs already set. """
        try:
            n = max(1, min(10, int(self.depth.get())))
        except (ValueError, self.tk.TclError):
            return
        values = [v.get() for v in self.layer_vars] if values is None else list(values)
        if n == len(self.layer_cbs) and values == [v.get() for v in self.layer_vars]:
            return
        for w in self.layers_frm.winfo_children():
            w.destroy()
        self.comboboxes = [cb for cb in self.comboboxes if cb not in self.layer_cbs]
        for search in self.searches:
            search.hide()
        self.searches = []
        self.layer_vars, self.layer_cbs = [], []
        names = [GUESS_LAYER] + list_encodings()
        for i in range(n):
            v = (values[i] if i < len(values) else "") or GUESS_LAYER
            var = self.tk.StringVar(value=v)
            cell = self.ttk.Frame(self.layers_frm)
            cell.grid(row=i // LAYERS_PER_ROW, column=i % LAYERS_PER_ROW, sticky="w", padx=(0, 8), pady=(0, 4))
            self.ttk.Label(cell, text=f"{i+1}.").pack(side="left")
            cb = self.ttk.Combobox(cell, textvariable=var, values=names, width=14)
            # the codecs matching the typed text are listed below the field while typing, the list of the field
            #  also only showing them when it is opened
            cb.configure(postcommand=lambda cb=cb, var=var: cb.configure(values=filter_codecs(var.get(), names[1:])))
            self.searches.append(_CodecSearch(self.tk, cb, var, names[1:], lambda: (
                self.palette['field'], self.palette['fg'], self.palette['select'], self.palette['selfg']),
                lambda var=var: self.complete_layer(var, names[1:])))
            cb.pack(side="left", padx=(2, 0))
            self.tooltip(cb, f"Codec of layer {i+1} (the first being the outermost one, decoded first): "
                             f"{GUESS_LAYER} to guess it among the selected codecs, or a codec name, either picked "
                             "from the list or typed with its parameters (e.g. \"rot-13\" or \"xor-42\") ; typing "
                             "the start of a name lists the matching codecs below the field (Up/Down and Enter, or a "
                             "click, to pick one), Enter completing the name when a single codec matches")
            var.trace_add("write", lambda *a: self.update_layers())
            self.layer_vars.append(var)
            self.layer_cbs.append(cb)
            for seq in ("<Control-a>", "<Control-A>", "<<SelectAll>>"):
                cb.bind(seq, self.select_all)
        self.comboboxes += self.layer_cbs
        self.update_layers()

    def complete_layer(self, var, names):
        """ Complete the text typed in the field of a layer when it matches a single codec name, unless it is already a
             known encoding (e.g. "xor-42", not to lose its parameters). """
        try:
            parse_layers([var.get()])
            return
        except ValueError:
            pass
        matches = filter_codecs(var.get(), names)[1:]
        if len(matches) == 1:
            var.set(matches[0])

    def layers(self):
        """ Get the layers (see parse_layers), raising a ValueError for an unknown encoding. """
        return parse_layers([v.get() for v in self.layer_vars])

    def update_layers(self):
        """ Enable the encoding and decoding buttons only when every layer is set, telling an unknown encoding. """
        status = getattr(self, "status", None)
        try:
            layers = self.layers()
            # clear the message about an unknown encoding once it is corrected
            if status is not None and status.get().startswith("Unknown encoding"):
                status.set("Ready")
        except ValueError as e:
            if status is not None:
                status.set(str(e))
            layers = [None]
        state = "disabled" if any(l is None for l in layers) else "normal"
        for b in (getattr(self, "encode_button", None), getattr(self, "decode_button", None)):
            if b is not None:
                b.configure(state=state)

    def input_data(self):
        """ Get the input, as the original bytes of a dropped or opened file while its text was not edited. """
        text = self.input.get("1.0", "end-1c")
        return self.data if self.data is not None and ensure_str(self.data) == text else text

    def apply(self, encode=False):
        """ Encode or decode the input with the codecs of the layers, showing the output as the only result. """
        if self.busy():
            return
        data = self.input_data()
        if len(data) == 0:
            self.status.set(f"Nothing to {['decode', 'encode'][encode]}: drop, paste or open something first")
            return
        left = []
        try:
            chain, out = apply_layers(data, self.layers(), encode, left)
        except ValueError as e:
            self.status.set(str(e))
            return
        self.show_results([((f"{['decode', 'encode'][encode]}: {', '.join(chain)}", ), out)])
        self.status.set(f"{['Decoded', 'Encoded'][encode]} with {len(chain)} layer{['', 's'][len(chain) > 1]}" +
                        (f" (unhandled characters left as is by {', '.join(left)})" if left else ""))

    def draw_arrows(self):
        """ Draw the arrows of the transfer buttons with the color of the text of the theme. """
        color = self.palette['fg']
        for d, img in self.arrows.items():
            w, h = img.width(), img.height()
            img.blank()
            m, head = h // 2, 6
            # the shaft, then the head, column by column from its tip
            img.put(color, to=(0, m - 1, w - head + 1, m + 2) if d == "right" else (head - 1, m - 1, w, m + 2))
            for i in range(head + 1):
                x = w - 1 - i if d == "right" else i
                img.put(color, to=(x, max(0, m - i), x + 1, min(h, m + i + 1)))

    def input_to_output(self):
        """ Show the input in the output area, as the first result (replacing a previous one from the input). """
        data = self.input_data()
        if len(data) == 0:
            self.status.set("No input to show in the output area")
            return
        self.show_results([(("(input)", ), data)] + [r for r in self.results if r[0] != ("(input)", )])
        self.status.set("Input shown in the output area")

    def use_output(self):
        """ Replace the input with the output of the selected result. """
        out = self.selected_output()
        if out is None:
            self.status.set("No output to use")
            return
        self.cancel()
        self.set_input(out)
        self.show_results([])
        self.status.set("Output moved to the input")
        self.input.focus_set()

    def select_all(self, event):
        w = event.widget
        if isinstance(w, self.tk.Text):
            w.tag_add("sel", "1.0", "end-1c")
            w.mark_set("insert", "end-1c")
            w.see("insert")
        else:
            w.select_range(0, "end")
            w.icursor("end")
        return "break"

    def paste(self, event):
        w = event.widget
        try:
            text = w.clipboard_get()
        except self.tk.TclError:
            return "break"
        if isinstance(w, self.tk.Text):
            # the replacement is a single step of undo (Tk would separate the deletion from the insertion)
            auto = w.cget("autoseparators")
            w.configure(autoseparators=False)
            w.edit_separator()
            if w.tag_ranges("sel"):
                w.delete("sel.first", "sel.last")
            w.insert("insert", text)
            w.edit_separator()
            w.configure(autoseparators=auto)
            w.see("insert")
        else:
            if w.selection_present():
                w.delete("sel.first", "sel.last")
            w.insert("insert", text)
        return "break"

    def tooltip(self, widget, text):
        return _Tooltip(self.tk, widget, text, lambda: (self.palette['tip_bg'], self.palette['tip_fg']))

    def watch_system_theme(self):
        # while following the system, its changes of mode are applied
        if self.theme.get() == "system":
            self.apply_theme()
        self.root.after(SYSTEM_THEME_CHECK, self.watch_system_theme)

    def apply_theme(self):
        name = resolve_theme(self.theme.get())
        if name == self.current_theme:
            return
        self.current_theme, p = name, PALETTES[name]
        self.palette, style, names = p, self.style, self.style.theme_names()
        self.draw_arrows()
        # the native themes of Windows and macOS cannot be recolored, hence the dark theme relies on the "clam" one,
        #  also used on Linux, where the default theme looks dated
        clam = "clam" in names and (name == "dark" or sys.platform.startswith("linux"))
        style.theme_use("clam" if clam else self.native_theme)
        # the styles are specific to each theme, hence they are (re)configured once the theme is in use
        style.configure("Treeview", rowheight=self.rowheight)
        style.configure("Hint.TLabel", foreground=p['hint'])
        if clam:
            style.configure(".", background=p['bg'], foreground=p['fg'], fieldbackground=p['field'],
                            bordercolor=p['border'], darkcolor=p['bg'], lightcolor=p['bg'], troughcolor=p['trough'],
                            selectbackground=p['select'], selectforeground=p['selfg'], insertcolor=p['fg'],
                            arrowcolor=p['fg'])
            style.map(".", background=[("disabled", p['bg']), ("active", p['active'])],
                      foreground=[("disabled", p['disabled'])])
            style.configure("TButton", background=p['button'], lightcolor=p['button'], darkcolor=p['button'])
            style.map("TButton", background=[("disabled", p['bg']), ("pressed", p['select']),
                                             ("active", p['active'])])
            style.configure("TCheckbutton", indicatorbackground=p['field'], indicatorforeground=p['fg'])
            style.map("TCheckbutton", background=[("active", p['bg'])],
                      indicatorbackground=[("disabled", p['bg']), ("pressed", p['active'])])
            for s in ("TCombobox", "TSpinbox", "TEntry"):
                style.configure(s, fieldbackground=p['field'], foreground=p['fg'], background=p['button'],
                                arrowcolor=p['fg'], insertcolor=p['fg'])
                style.map(s, fieldbackground=[("readonly", p['field']), ("disabled", p['bg'])],
                          foreground=[("disabled", p['disabled'])], background=[("active", p['active'])],
                          selectbackground=[("readonly", p['select'])], selectforeground=[("readonly", p['selfg'])])
            style.configure("Treeview", background=p['field'], fieldbackground=p['field'], foreground=p['fg'])
            style.map("Treeview", background=[("selected", p['select'])], foreground=[("selected", p['selfg'])])
            style.configure("Treeview.Heading", background=p['button'], foreground=p['fg'])
            style.map("Treeview.Heading", background=[("active", p['active'])])
            style.configure("TLabelframe", background=p['bg'], bordercolor=p['border'])
            style.configure("TLabelframe.Label", background=p['bg'], foreground=p['fg'])
            style.configure("Horizontal.TProgressbar", background=p['select'], troughcolor=p['trough'])
            style.configure("Vertical.TScrollbar", background=p['button'], troughcolor=p['trough'], arrowcolor=p['fg'])
            style.map("Vertical.TScrollbar", background=[("active", p['active'])])
        # the lists of the comboboxes are Tk widgets, configured through the options for those to be created and
        #  directly for those already created
        lb_opts = {'background': p['field'], 'foreground': p['fg'], 'selectBackground': p['select'],
                   'selectForeground': p['selfg']}
        for k, v in lb_opts.items():
            self.root.option_add(f"*TCombobox*Listbox.{k}", v)
        for cb in self.comboboxes:
            try:
                lb = f"{self.root.tk.call('ttk::combobox::PopdownWindow', cb)}.f.l"
                self.root.tk.call(lb, "configure", *[x for k, v in lb_opts.items() for x in (f"-{k.lower()}", v)])
            except self.tk.TclError:
                pass
        # the text areas and their scrollbars are Tk widgets too
        self.root.configure(background=p['bg'])
        for t in (self.input, self.output):
            t.configure(background=p['field'], foreground=p['fg'], insertbackground=p['fg'],
                        selectbackground=p['select'], selectforeground=p['selfg'], highlightbackground=p['frame'],
                        highlightcolor=p['focus'])
            try:
                t.frame.configure(background=p['bg'])
                t.vbar.configure(background=p['button'], troughcolor=p['trough'], activebackground=p['active'],
                                 highlightbackground=p['bg'], borderwidth=0)
            except self.tk.TclError:
                pass

    @staticmethod
    def _stop_label(name):
        d = STOP_DESCRIPTIONS.get(name)
        if d is None and name.startswith("lang_"):
            d = f"is in language '{name[5:]}'"
        return f"{d} ({name})"

    def _stop_name(self):
        return re.search(r"\(([^)]+)\)$", self.stop_cb.get()).group(1)

    def busy(self):
        return self.process is not None and self.process.is_alive()

    def highlight(self, on):
        self.input.configure(background=self.palette['drop' if on else 'field'])

    def on_stop_selected(self, event=None):
        self.stop.set(self._stop_name())
        state = "normal" if self.stop.get() == "regex" else "disabled"
        self.pattern_cb.configure(state=state)
        self.icase_cb.configure(state=state)

    def on_modified(self, event=None):
        # the summary of the input is updated shortly after the last change
        if not self.input.edit_modified():
            return
        self.input.edit_modified(False)
        if self.info_job:
            self.root.after_cancel(self.info_job)
        self.info_job = self.root.after(400, self.update_info)

    def update_info(self):
        self.info_job = None
        text = self.input.get("1.0", "end-1c")
        data = self.data if self.data is not None and ensure_str(self.data) == text else text
        try:
            self.info.set(describe_input(data) or " ")
        except Exception:
            self.info.set(" ")

    def set_input(self, data):
        # the content of a dropped or opened file is guessed as is (bytes), while its text form is displayed
        self.input.delete("1.0", "end")
        self.data = data if isinstance(data, bytes) else None
        self.input.insert("1.0", ensure_str(data))
        self.update_info()

    def clear(self):
        self.cancel()
        self.input.delete("1.0", "end")
        self.data = None
        self.info.set(" ")
        self.show_results([])
        self.status.set("Ready")
        self.input.focus_set()

    def selected_output(self):
        sel = self.tree.selection()
        return self.results[int(sel[0])][1] if sel else None

    def copy(self):
        out = self.selected_output()
        if out is not None:
            self.root.clipboard_clear()
            self.root.clipboard_append(ensure_str(out))
            self.status.set("Output copied to the clipboard")

    def save(self):
        out = self.selected_output()
        if out is None:
            self.status.set("No output to save")
            return
        fn = self.filedialog.asksaveasfilename(parent=self.root, title="Save the output")
        if fn:
            with open(fn, 'wb') as f:
                f.write(out if isinstance(out, bytes) else out.encode("utf-8"))
            self.status.set(f"Output saved to {fn}")

    def open_file(self):
        fn = self.filedialog.askopenfilename(parent=self.root, title="Open a file to be guessed")
        if fn:
            with open(fn, 'rb') as f:
                self.set_input(f.read())
            self.start()

    def on_drop(self, event):
        self.highlight(False)
        self.set_input(dropped_items(event.data, self.root.tk.splitlist))
        self.start()
        return event.action

    def on_select(self, event=None):
        out = self.selected_output()
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        if out is not None:
            self.output.insert("1.0", ensure_str(out))
        self.output.configure(state="disabled")
        try:
            self.output_info.set(describe_input(out) if out else " ")
        except Exception:
            self.output_info.set(" ")

    def show_results(self, results):
        self.results = results
        self.tree.delete(*self.tree.get_children())
        for i, (encodings, out) in enumerate(results):
            preview = re.sub(r"\s+", " ", ensure_str(out))[:200]
            self.tree.insert("", "end", iid=str(i), values=(", ".join(encodings), preview))
        if results:
            self.tree.selection_set("0")
        self.on_select()

    def toggle(self):
        self.cancel() if self.busy() else self.start()

    def start(self):
        if self.busy():
            return
        # use the original bytes of a dropped or opened file only while its text was not edited
        text = self.input_data()
        if not text.strip():
            self.status.set("Nothing to guess: drop, paste or open something first")
            return
        try:
            stop, note = effective_stop(self.stop.get(), self.pattern.get())
            kw = {'stop': stop, 'pattern': self.pattern.get().strip(), 'icase': self.icase.get(),
                  'find_all': self.find_all.get(), 'max_depth': int(self.depth.get()),
                  'include': codec_selection(self.categories, self.codecs.get())[0],
                  'timeout': float(self.timeout.get())}
            layers = self.layers()
            # the layers are only given when some are fixed, all of them guessed being the plain search
            kw['layers'] = layers if any(l is not None for l in layers) else None
            stop_function(kw['stop'], kw['pattern'], kw['icase'])
        except re.error as e:
            self.status.set(f"Invalid pattern (of the outputs or of the codec names): {e}")
            return
        except (ValueError, self.tk.TclError) as e:
            self.status.set(f"Error: {e}")
            return
        fixed = sum(l is not None for l in layers)
        if fixed:
            note = f"{fixed} fixed layer{['', 's'][fixed > 1]}" + (f" ; {note}" if note else "")
        if stop == "regex":
            self.settings['recent'] = add_recent(self.settings['recent'], kw['pattern'])
            self.pattern_cb.configure(values=self.settings['recent'] + [p for p in PATTERN_PRESETS if p not in
                                                                        self.settings['recent']])
        self.note, self.limit = note, kw['timeout']
        self.run("Guessing", _search, text, kw)
        self.show_results([])

    def run(self, task, target, text, kw):
        """ Run the search or the ranking in a separate process, so that it can be cancelled. """
        self.task = task
        ctx = multiprocessing.get_context()
        self.queue = ctx.Queue()
        self.process = ctx.Process(target=target, args=(self.queue, text, kw), daemon=True)
        self.process.start()
        self.t0 = perf_counter()
        self.button.configure(text="Cancel")
        self.progress.configure(mode="indeterminate")
        self.progress.start(10)
        self.root.after(100, self.poll)

    def start_ranking(self):
        """ Rank the codecs of the first layer that is not set, in a separate process bounded by the timeout. """
        if self.busy():
            return
        text = self.input_data()
        if not text.strip():
            self.status.set("Nothing to rank: drop, paste or open something first")
            return
        try:
            kw = {'layers': self.layers(), 'include': codec_selection(self.categories, self.codecs.get())[0]}
            self.limit = float(self.timeout.get())
        except re.error as e:
            self.status.set(f"Invalid pattern of the codec names: {e}")
            return
        except (ValueError, self.tk.TclError) as e:
            self.status.set(f"Error: {e}")
            return
        self.note = ""
        self.run("Ranking", _rank, text, kw)

    def start_cracking(self):
        """ Crack the cipher of a layer (see crack_target), in a separate process bounded by the timeout. """
        if self.busy():
            return
        text = self.input_data()
        if not text.strip():
            self.status.set("Nothing to crack: drop, paste or open something first")
            return
        try:
            layers = self.layers()
            crack_target(layers)
            self.limit = float(self.timeout.get())
            # the outputs matching the pattern of the regex stop function (e.g. the prefix of a flag) come first
            pattern = self.pattern.get().strip() if self.stop.get() == "regex" else ""
            pattern = (("(?i)" if self.icase.get() else "") + pattern) if pattern else None
            if pattern:
                re.compile(pattern)
        except re.error as e:
            self.status.set(f"Invalid pattern: {e}")
            return
        except (ValueError, self.tk.TclError) as e:
            self.status.set(f"Error: {e}")
            return
        self.note = ""
        self.run("Cracking", _crack, text, {'layers': layers, 'limit': 50, 'timeout': self.limit, 'pattern': pattern})

    def stop_progress(self):
        # an indeterminate progress bar keeps showing its moving block once stopped, hence it is made determinate
        self.progress.stop()
        self.progress.configure(mode="determinate", value=0)
        self.button.configure(text="Guess")

    def cancel(self):
        if not self.busy():
            return
        self.process.terminate()
        self.process.join(1)
        self.process = None
        self.stop_progress()
        self.status.set(f"Cancelled after {perf_counter() - self.t0:.1f}s")

    def poll(self):
        if self.process is None:
            return
        try:
            kind, r, t = self.queue.get_nowait()
        except Exception:
            elapsed = perf_counter() - self.t0
            # the ranking is not bounded by itself, unlike the search, and the cracking only stops searching keys at
            #  the timeout (then decoding with the keys found), hence it is given some more time
            bound = {'Ranking': self.limit, 'Cracking': self.limit * 1.5 + 5}.get(self.task)
            task = {'Guessing': "search", 'Ranking': "ranking", 'Cracking': "cracking"}[self.task]
            if self.process.is_alive() and not (bound is not None and elapsed > bound):
                self.status.set(f"{self.task}... {elapsed:.0f}s (timeout: {self.limit:.0f}s, Escape to cancel)")
                self.root.after(100, self.poll)
                return
            if self.process.is_alive():
                self.process.terminate()
                kind, r, t = "error", f"the {task} timed out after {elapsed:.0f}s", elapsed
            else:
                kind, r, t = "error", f"the {task} stopped unexpectedly", elapsed
        self.process.join(1)
        self.process = None
        self.stop_progress()
        note = f" ; {self.note}" if self.note else ""
        if kind == "error":
            self.status.set(f"Error: {r}")
        elif kind == "rank":
            k, chain, ranking = r
            self.show_ranking(k, chain, ranking)
            self.status.set(f"{len(ranking)} codec{['', 's'][len(ranking) != 1]} ranked for layer {k + 1} in {t:.1f}s")
        elif kind == "crack":
            k, chain, keys = r
            if len(keys) == 0:
                self.status.set(f"Could not crack layer {k + 1} :-( ({t:.1f}s)")
            else:
                self.show_ranking(k, chain, keys, True)
                self.status.set(f"{len(keys)} key{['', 's'][len(keys) != 1]} found for layer {k + 1} in {t:.1f}s")
        elif len(r) == 0:
            self.status.set(f"Could not decode :-( ({t:.1f}s{note}) ; try more layers or another stop function")
        else:
            self.show_results(r)
            self.status.set(f"{len(r)} result{['', 's'][len(r) > 1]} in {t:.1f}s{note}")

    def show_ranking(self, k, chain, ranking, cracked=False):
        """ Show the ranking of the codecs of layer k (from 0), or the keys found by cracking its cipher, in a window,
             the selected codec (with its key) being set for this layer with a double-click or the "Set as layer"
             button. """
        tk, ttk, p = self.tk, self.ttk, self.palette
        if self.rank_win is not None and self.rank_win.winfo_exists():
            self.rank_win.destroy()
        self.rank_win = win = tk.Toplevel(self.root)
        win.title(f"Keys of the cipher of layer {k + 1}" if cracked else f"Ranking of the codecs of layer {k + 1}")
        win.configure(background=p['bg'])
        win.transient(self.root)
        win.geometry("820x460")
        frm = ttk.Frame(win, padding=10)
        frm.pack(fill="both", expand=True)
        after = f"after decoding with {', '.join(chain)}" if chain else "for the input"
        n = f"{len(ranking)} valid decoding{['', 's'][len(ranking) != 1]}"
        text = f"Most likely keys of the cipher of layer {k + 1} {after}, scored by how much their outputs look like " \
               f"a text ({n}):" if cracked else f"Codecs of layer {k + 1} {after}, from the most probable one, as " \
               f"guessing tries them ({n} among the selected codecs):"
        ttk.Label(frm, text=text, wraplength=780).pack(anchor="w", pady=(0, 6))
        btns = ttk.Frame(frm)
        btns.pack(side="bottom", fill="x", pady=(8, 0))
        pane = ttk.PanedWindow(frm, orient="vertical")
        pane.pack(fill="both", expand=True)
        top = ttk.Frame(pane)
        cols = ("rank", "codec", "score", "bar", "output")
        tree = ttk.Treeview(top, columns=cols, show="headings", selectmode="browse")
        for c, title, w, anchor in [("rank", "#", 40, "e"), ("codec", "Encoding (with its key)" if cracked else "Codec", 190, "w"), ("score", "Score", 70, "e"),
                                    ("bar", "", 130, "w"), ("output", "Output", 380, "w")]:
            tree.heading(c, text=title, anchor=anchor)
            tree.column(c, width=w, anchor=anchor, stretch=c == "output")
        top_score = max([s for s, _, _ in ranking] + [1e-9])
        for i, (score, enc, out) in enumerate(ranking):
            # the score relatively to the best one, as a bar (ASCII, as the X11 core fonts may lack block characters)
            bar = "#" * max(1, round(16 * max(0., score) / top_score))
            tree.insert("", "end", iid=str(i), values=(i + 1, enc, f"{score:.3f}", bar,
                                                       re.sub(r"\s+", " ", ensure_str(out))[:200]))
        tree.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(top, orient="vertical", command=tree.yview)
        sb.pack(side="right", fill="y")
        tree.configure(yscrollcommand=sb.set)
        pane.add(top, weight=3)
        preview = tk.Text(pane, height=5, wrap="char", relief="flat", background=p['field'], foreground=p['fg'],
                          insertbackground=p['fg'], state="disabled")
        pane.add(preview, weight=1)

        def _selected():
            sel = tree.selection()
            return ranking[int(sel[0])] if sel else None

        def _on_select(event=None):
            r = _selected()
            preview.configure(state="normal")
            preview.delete("1.0", "end")
            if r is not None:
                preview.insert("1.0", ensure_str(r[2]))
            preview.configure(state="disabled")

        def _set_layer(event=None):
            r = _selected()
            if r is not None:
                self.set_layer(k, r[1])
                self.status.set(f"Layer {k + 1} set to {r[1]}")

        tree.bind("<<TreeviewSelect>>", _on_select)
        tree.bind("<Double-1>", _set_layer)
        tree.bind("<Return>", _set_layer)
        b = ttk.Button(btns, text=f"Set as layer {k + 1}", command=_set_layer)
        b.pack(side="left")
        self.tooltip(b, f"Set the selected codec as the codec of layer {k + 1} (or double-click it), e.g. to rank the "
                        "codecs of the next layer")
        ttk.Button(btns, text="Close", command=win.destroy).pack(side="right")
        win.bind("<Escape>", lambda e: win.destroy())
        if ranking:
            tree.selection_set("0")
            tree.focus("0")
        tree.focus_set()
        return win

    def set_layer(self, k, encoding):
        """ Set the codec of layer k (from 0), adding layers up to it if needed. """
        values = [v.get() for v in self.layer_vars]
        if k >= len(values):
            values += [GUESS_LAYER] * (k + 1 - len(values))
            self.depth.set(k + 1)
        values[k] = encoding
        self.build_layers(values)

    def close(self):
        if self.busy():
            self.process.terminate()
        try:
            depth, timeout = int(self.depth.get()), int(self.timeout.get())
        except (ValueError, self.tk.TclError):
            depth, timeout = self.settings['depth'], self.settings['timeout']
        self.settings.update(stop=self.stop.get(), pattern=self.pattern.get(), icase=self.icase.get(),
                             find_all=self.find_all.get(), categories=self.categories, codecs=self.codecs.get(),
                             layers=["" if v.get() == GUESS_LAYER else v.get().strip() for v in self.layer_vars],
                             depth=depth, timeout=timeout, theme=self.theme.get(),
                             geometry=self.root.winfo_geometry())
        save_settings(self.settings, self.settings_file)
        self.root.destroy()


def main():  # pragma: no cover
    try:
        import tkinter as tk
        from tkinter import scrolledtext, ttk
    except ImportError:
        print("codext-gui: Tkinter is not available (e.g. install the 'python3-tk' package)", file=sys.stderr)
        return 1
    try:
        import tkinterdnd2
        from tkinterdnd2 import TkinterDnD
        dnd = (TkinterDnD, tkinterdnd2)
    except ImportError:
        dnd = None
    try:
        app = _App(tk, ttk, scrolledtext, dnd)
    except tk.TclError as e:
        print(f"codext-gui: cannot open the window ({e})", file=sys.stderr)
        return 1
    # a text or a file may be given as argument, to be guessed at once
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        if os.path.isfile(arg):
            with open(arg, 'rb') as f:
                app.set_input(f.read())
        else:
            app.set_input(" ".join(sys.argv[1:]))
        app.root.after(100, app.start)
    app.root.mainloop()
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
