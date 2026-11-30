"""Language boundary for the tools (English / 中文 / 日本語).

The tools are written in English: field names, enum values and code. Three things depend on
the interface language, and all three go through this module:

  messages   t("lay.unprotected_speech", count=3)   every sentence shown to a person has an id
             and one template per language in i18n_catalog.json.
  JSON out   dump() / dumps()   with lang "zh", field names and enum values are written with
             their Chinese names, exactly as earlier versions wrote them; otherwise English.
  JSON in    load() / load_path()   Chinese field names and enum values are accepted anywhere
             and turned into the English ones, so old cue sheets and caches keep working.

Interface language: env BGM_LANG, else "lang" in the config file, else "en".  en | zh | ja.
"""
import json, os, re, sys

_HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG = os.path.join(_HERE, "i18n_catalog.json")
LANGS = ("en", "zh", "ja")
_ALIAS = {"cn": "zh", "zh-cn": "zh", "zh-hans": "zh", "chinese": "zh", "中文": "zh", "jp": "ja", "japanese": "ja",
          "日文": "ja", "日本語": "ja", "english": "en", "英文": "en"}
_lang = None
_cat = None

for _stream in (sys.stdout, sys.stderr):        # legacy Windows code pages cannot print CJK or the warning sign
    try:
        if (getattr(_stream, "encoding", "") or "").lower().replace("-", "") != "utf8": _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def lang():
    """The interface language: en, zh or ja."""
    global _lang
    if _lang: return _lang
    value = os.environ.get("BGM_LANG")
    if not value:
        try:
            with open(os.path.expanduser(os.environ.get("BGM_DIRECTOR_CONFIG", "~/.config/bgm-director/config.json")), encoding="utf-8") as f:
                data = json.load(f)
            value = data.get("lang") or data.get("语言")
        except Exception:
            value = None
    value = str(value or "en").strip().lower()
    value = _ALIAS.get(value, value).replace("_", "-").split("-")[0]
    _lang = value if value in LANGS else "en"
    return _lang


def set_lang(value=None):
    """Force the language (tests, bgm.py --lang). None re-reads env and config."""
    global _lang
    _lang = None
    if value: os.environ["BGM_LANG"] = value
    return lang()


def default_audience():
    """Audience to assume when none is given: the one that speaks the interface language."""
    return {"zh": "Chinese", "en": "English", "ja": "Japanese"}[lang()]


def catalog():
    global _cat
    if _cat is not None: return _cat
    with open(CATALOG, encoding="utf-8") as f: raw = json.load(f)
    keys = raw.get("keys", {}); values = raw.get("values", {})
    _cat = {"keys": keys, "keys_back": {zh: en for en, zh in keys.items()},
            "values": values, "values_back": {zh: en for en, zh in values.items()},
            "enum": set(raw.get("enum_keys", [])), "messages": raw.get("messages", {}), "labels": raw.get("labels", {})}
    return _cat


def t(msg_id, **kw):
    """The sentence with this id in the interface language. Numbers are passed in already formatted."""
    entry = catalog()["messages"][msg_id]
    return entry[lang()].format(**kw)


# ---------------------------------------------------------------- JSON in / out

def to_internal(obj, parent=None):
    """Chinese field names and enum values -> the English ones. English input passes through.
    Values are mapped only under fields that hold an enum; other text is left as written."""
    c = catalog()
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            k2 = c["keys_back"].get(k, k) if isinstance(k, str) else k
            if k2 in out: raise SystemExit(t("i18n.field_written_twice", first=k, second=k2))
            out[k2] = to_internal(v, k2)
        return out
    if isinstance(obj, list): return [to_internal(v, parent) for v in obj]
    if isinstance(obj, str) and parent in c["enum"] and obj in c["values_back"]: return c["values_back"][obj]
    return obj


def to_output(obj, parent=None):
    """What gets written: unchanged for en and ja; Chinese field names and enum values for zh."""
    if lang() != "zh": return obj
    c = catalog()
    if isinstance(obj, dict):
        return {(c["keys"].get(k, k) if isinstance(k, str) else k): to_output(v, k) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)): return [to_output(v, parent) for v in obj]
    if isinstance(obj, str) and parent in c["enum"]: return c["values"].get(obj, obj)
    return obj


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


def unknown_fields(path):
    """ASCII field names in a JSON file that the tools do not know. In a cue sheet such a name is
    most often a typo, and it would otherwise be silently ignored."""
    with open(os.path.expanduser(path), encoding="utf-8") as f: raw = json.load(f)
    known = catalog()["keys"]; out = []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(k, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_ \-]*", k) and k not in known and k not in out: out.append(k)
                walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    walk(raw)
    return out


def display(value, field=None):
    """An enum value or field name as this language shows it (for printing one on its own)."""
    if not isinstance(value, str): return value
    c = catalog()
    if field is not None and field not in c["enum"]: return value
    if lang() != "zh": return c["labels"].get(value, {}).get(lang(), value)      # en/ja: a readable label where one exists
    return c["values"].get(value, c["keys"].get(value, value))


tprint = print
