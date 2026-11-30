"""Language boundary for the tools (English / 中文 / 日本語).

Inside, the tools work in Chinese: field names, enum values and messages. This module
translates only at the edges, so the measuring code itself never changes with the language:

  in   load()/to_internal()   English field names and enum values -> the internal Chinese ones.
                              Always on, so a cue sheet may use either naming (or mix them).
  out  dump()/to_output()     internal names, values and messages -> the interface language.
       tprint()               the same for what the tools print.

Interface language: env BGM_LANG, else "lang" in the config file, else "en".  en | zh | ja.
With zh nothing is translated at all: output is byte-for-byte what the tools produced before.

The word list lives in i18n_catalog.json (field names, values, message templates). A string
that is not in the catalog is passed through unchanged, in Chinese, rather than guessed at.
check_i18n.py reports what the catalog is missing.
"""
import builtins, json, os, re, sys

_HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG = os.path.join(_HERE, "i18n_catalog.json")
LANGS = ("en", "zh", "ja")
_ALIAS = {"cn": "zh", "zh-cn": "zh", "zh-hans": "zh", "chinese": "zh", "中文": "zh", "jp": "ja", "japanese": "ja", "日文": "ja", "日本語": "ja",
          "english": "en", "英文": "en"}
_CJK = re.compile(r"[぀-ヿ㐀-鿿]")
_lang = None
_cat = None

for _s in (sys.stdout, sys.stderr):        # legacy Windows code pages cannot print CJK or the warning sign
    try:
        if (getattr(_s, "encoding", "") or "").lower().replace("-", "") != "utf8": _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def lang():
    """The interface language: en, zh or ja."""
    global _lang
    if _lang: return _lang
    v = os.environ.get("BGM_LANG")
    if not v:
        try:
            with open(os.path.expanduser(os.environ.get("BGM_DIRECTOR_CONFIG", "~/.config/bgm-director/config.json")), encoding="utf-8") as f:
                d = json.load(f)
            v = d.get("lang") or d.get("语言")
        except Exception:
            v = None
    v = str(v or "en").strip().lower()
    v = _ALIAS.get(v, v).replace("_", "-").split("-")[0]
    _lang = v if v in LANGS else "en"
    return _lang


def set_lang(v=None):
    """Force the language (tests, bgm.py --lang). None re-reads env and config."""
    global _lang
    _lang = None
    if v: os.environ["BGM_LANG"] = v
    return lang()


def default_audience():
    """Audience to assume when none is given: the audience that speaks the interface language."""
    return {"zh": "中文", "en": "英文", "ja": "日文"}[lang()]


# ---------------------------------------------------------------- catalog

def _compile(tpl):
    """'第 {0} 段：{1}' -> a regex with one group per placeholder, and the placeholder order."""
    out = []; order = []; i = 0
    for m in re.finditer(r"\{\{|\}\}|\{(\d+)\}", tpl):
        out.append(re.escape(tpl[i:m.start()])); i = m.end()
        if m.group(1) is None: out.append(re.escape(m.group(0)[0]))
        else: out.append("(.*?)"); order.append(int(m.group(1)))
    out.append(re.escape(tpl[i:]))
    return re.compile("".join(out), re.S), order


def _literal_len(tpl):
    return len(re.sub(r"\{\d+\}", "", tpl))


def catalog():
    global _cat
    if _cat is not None: return _cat
    try:
        with open(CATALOG, encoding="utf-8") as f: raw = json.load(f)
    except FileNotFoundError:
        raw = {}
    keys = raw.get("keys", {}); values = raw.get("values", {})
    c = {"keys": keys, "keys_back": {v: k for k, v in keys.items()},
         "values": values, "values_back": {v: k for k, v in values.items()},
         "verbatim": set(raw.get("verbatim_keys", [])),
         "enum": set(raw.get("enum_keys", [])),
         "const": {}, "tpl": [], "by_file": {}}
    for m in raw.get("messages", []):
        zh = m["zh"]
        if not re.search(r"\{\d+\}", zh):
            k = zh.replace("{{", "{").replace("}}", "}")
            c["const"].setdefault(k, m); c["const"].setdefault(k.strip(), m)
        else:
            rx, order = _compile(zh)
            e = (rx, order, m); c["tpl"].append(e); c["by_file"].setdefault(m.get("f", ""), []).append(e)
    c["tpl"].sort(key=lambda e: -_literal_len(e[2]["zh"]))
    for v in c["by_file"].values(): v.sort(key=lambda e: -_literal_len(e[2]["zh"]))
    _cat = c
    return c


def _fmt(tpl, groups):
    def sub(m):
        if m.group(0) == "{{": return "{"
        if m.group(0) == "}}": return "}"
        return groups.get(int(m.group(1)), "")
    return re.sub(r"\{\{|\}\}|\{(\d+)\}", sub, tpl)


_HAN = re.compile(r"[\u3400-\u9fff]")


def _han(s):
    return len(_HAN.findall(s))


def _try(s, L, c, cands, strict):
    """First template that matches the whole string. strict: the template's own words must make up
    at least half of the Chinese in s -- otherwise a short template would swallow an unrelated sentence."""
    for rx, order, m in cands:
        if not m.get(L): continue
        g = rx.fullmatch(s)
        if not g: continue
        if strict:
            held = sum(_han(x) for x in g.groups())
            if held > _han(s) - held: continue
        return _fmt(m[L], {n: _piece(g.group(i + 1), L, c) for i, n in enumerate(order)})
    return None


def _known(s, L, c, loose=True):
    """A value token or a constant phrase, exactly (ignoring padding)."""
    core = s.strip()
    if not core: return s
    if loose and core in c["values"]: return s.replace(core, c["values"][core], 1)
    m = c["const"].get(s) or c["const"].get(core)
    if m and m.get(L) and (loose or len(core) > 4): return s.replace(core, m[L].strip(), 1)
    if loose and core in c["keys"]: return s.replace(core, c["keys"][core], 1)
    return None


def _piece(s, L, c, split=True, loose=True):
    """One captured hole or one string: a known value or constant, a whole known sentence,
    or known sentences run together. Anything else is returned unchanged."""
    if not s or not _CJK.search(s): return s
    r = _known(s, L, c, loose)
    if r is not None: return r
    r = _try(s, L, c, c["tpl"], True)
    if r is not None: return r
    return _segment(s, L, c) if split else s


_STOPS = "；。，（）—"


def _parts(tpl):
    """'第 {0} 段：{1}' -> [('lit', '第 '), ('hole', 0), ('lit', ' 段：'), ('hole', 1)]"""
    out = []; i = 0
    for m in re.finditer(r"\{\{|\}\}|\{(\d+)\}", tpl):
        if m.start() > i: out.append(("lit", tpl[i:m.start()]))
        if m.group(1) is None: out.append(("lit", m.group(0)[0]))
        else: out.append(("hole", int(m.group(1))))
        i = m.end()
    if i < len(tpl): out.append(("lit", tpl[i:]))
    merged = []
    for kind, v in out:
        if kind == "lit" and merged and merged[-1][0] == "lit": merged[-1] = ("lit", merged[-1][1] + v)
        else: merged.append((kind, v))
    return merged


def _seg_index(c):
    """Templates that can start a piece inside a longer string, by their first character."""
    if "seg" in c: return c["seg"]
    idx = {}
    for m in list(c["const"].values()) + [e[2] for e in c["tpl"]]:
        parts = _parts(m["zh"])
        if not parts or parts[0][0] != "lit": continue
        lit = "".join(v for k, v in parts if k == "lit")
        if _han(lit) < (4 if len(parts) == 1 else 3): continue
        idx.setdefault(parts[0][1][0], []).append((parts, m))
    for v in idx.values(): v.sort(key=lambda e: -len(e[1]["zh"]))
    c["seg"] = idx
    return idx


def _ends(parts, s, i):
    """Where a template starting at s[i] can end: [(end, {hole: text}), ...]."""
    pos = i; groups = {}; hole = None
    for kind, v in parts:
        if kind == "hole": hole = v; continue
        if hole is None:
            if not s.startswith(v, pos): return []
            pos += len(v)
        else:
            j = s.find(v, pos + 1)
            if j < 0 or j - pos > 90 or any(ch in s[pos:j] for ch in "；。"): return []
            groups[hole] = s[pos:j]; pos = j + len(v); hole = None
    if hole is None: return [(pos, groups)]
    out = []                                            # the template ends with a hole: it may stop at any pause
    for j in range(pos + 1, len(s) + 1):
        if j == len(s) or s[j] in _STOPS:
            g = dict(groups); g[hole] = s[pos:j]; out.append((j, g))
            if len(out) >= 4 or (j < len(s) and s[j] in "；。"): break
    return out


def _segment(s, L, c):
    """A string put together from several known sentences: translate each known piece and keep
    whatever is left as it is. Chooses the split that leaves the fewest Chinese characters over."""
    idx = _seg_index(c); n = len(s)
    best = [None] * (n + 1); best[n] = (0, "")
    for i in range(n - 1, -1, -1):
        cost, text = best[i + 1]
        choice = (cost + (1 if _HAN.match(s[i]) else 0), s[i] + text)
        for parts, m in idx.get(s[i], ()):
            if not m.get(L): continue
            for end, groups in _ends(parts, s, i):
                tail = best[end]
                done = {k: _piece(v, L, c, False) for k, v in groups.items()}
                left = tail[0] + sum(_han(v) for k, v in groups.items() if done[k] == v)      # holes that stayed Chinese count too
                if left < choice[0]: choice = (left, _fmt(m[L], done) + tail[1])
        best[i] = choice
    # half-translated sentences read worse than Chinese ones: use the result only if almost nothing is left over
    return best[0][1] if best[0][0] <= 0.12 * _han(s) else s


def translate(s, file=None, line=None, loose=True):
    """One string into the interface language. Unknown strings come back unchanged."""
    L = lang()
    if L == "zh" or not isinstance(s, str) or not _CJK.search(s): return s
    c = catalog()
    if file and file in c["by_file"] and line is not None:      # the format string of this very print call
        near = [e for e in c["by_file"][file] if abs(e[2].get("l", -99) - line) <= 6]
        r = _try(s, L, c, near, False)
        if r is not None: return r
    return _piece(s, L, c, loose=loose)


T = translate


# ---------------------------------------------------------------- JSON in / out

def to_internal(obj, parent=None):
    """English field names and enum values -> internal ones. Chinese input passes through.
    Values are mapped only under fields that hold an enum (film_type, original_audio, ...);
    text under any other field is left exactly as written."""
    c = catalog()
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            k2 = c["keys_back"].get(k, k) if isinstance(k, str) else k
            if k2 in out:
                raise SystemExit(f"同一个字段写了两遍：「{k}」和「{k2}」是同一个字段的两种写法，只留一个")
            out[k2] = to_internal(v, k2)
        return out
    if isinstance(obj, list): return [to_internal(v, parent) for v in obj]
    if isinstance(obj, str) and parent in c["enum"] and obj in c["values_back"]: return c["values_back"][obj]
    return obj


def to_output(obj, parent=None):
    """Internal field names, values and messages -> the interface language (no-op for zh).
    Enum values are mapped only under enum fields; elsewhere only whole sentences the tools
    themselves wrote are translated, so a note you typed stays as you typed it."""
    if lang() == "zh": return obj
    c = catalog()
    if isinstance(obj, dict):
        return {(c["keys"].get(k, k) if isinstance(k, str) else k): to_output(v, k) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)): return [to_output(v, parent) for v in obj]
    if isinstance(obj, str):
        if parent in c["enum"]: return c["values"].get(obj, obj)
        if parent not in c["verbatim"]: return translate(obj, loose=False)
    return obj


def unknown_fields(path):
    """ASCII field names in a JSON file that are not in the word list. In a cue sheet such a
    name is most often a typo, and the tools would silently ignore it."""
    with open(os.path.expanduser(path), encoding="utf-8") as f: raw = json.load(f)
    back = catalog()["keys_back"]; out = []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(k, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_ \-]*", k) and k not in back and k not in out: out.append(k)
                walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    walk(raw)
    return out


def load(fp):
    return to_internal(json.load(fp))


def load_path(path):
    with open(os.path.expanduser(path), encoding="utf-8") as f: return load(f)


def dump(obj, fp, **kw):
    kw.setdefault("ensure_ascii", False)
    return json.dump(to_output(obj), fp, **kw)


def dumps(obj, **kw):
    kw.setdefault("ensure_ascii", False)
    return json.dumps(to_output(obj), **kw)


# ---------------------------------------------------------------- printing

def tprint(*args, **kw):
    """print(), with each argument translated. Used as `from i18n import tprint as print`."""
    if lang() == "zh": return builtins.print(*args, **kw)
    fr = sys._getframe(1); file = os.path.basename(fr.f_code.co_filename); line = fr.f_lineno
    out = []
    for a in args:
        if isinstance(a, str): out.append(translate(a, file, line))
        elif isinstance(a, (dict, list, tuple)): out.append(to_output(a))
        else: out.append(a)
    return builtins.print(*out, **kw)


def exit_message(code):
    """Translate the text carried by SystemExit('...')."""
    return translate(code) if isinstance(code, str) else code
