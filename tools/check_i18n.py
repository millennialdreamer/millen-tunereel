#!/usr/bin/env python3
"""check_i18n.py - are the messages and the word list complete and consistent?

    python tools/check_i18n.py          exit 1 if anything is wrong

It reads the tools' source with `ast` and checks:
  - every t("some.id", name=...) call uses an id that exists in i18n_catalog.json;
  - every message has en, zh and ja text, and the three use the same placeholder names;
  - the call passes exactly the names the message needs;
  - field names and enum values map one-to-one between English and Chinese;
  - the code itself contains no CJK text, except option aliases kept for old users ("--观众") and
    UPPER_CASE module constants that hold data for matching what other sites publish (search terms,
    section names, country names).
Messages nobody calls are listed as a note, not an error. An id counts as called when a t() call
names it, when an f-string id starts with its fixed prefix (t(f"analyze_video.change_{name}")), when a
string constant equal to it is passed on (NOTE = "fetch.disabled_note"; t(NOTE)), or when a test calls it.
"""
import ast, glob, json, os, re, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
CJK = re.compile(r"[぀-ヿ㐀-鿿]")
WIDE = re.compile(r"[\u3000-\u303f\uff00-\uffef]")          # full-width punctuation: wrong in English output
OWN_TEXT = ("bgm.py", "demo.py", "i18n.py")           # carry their own three-language text or aliases


def placeholders(s):
    return sorted(set(re.findall(r"\{([A-Za-z_][A-Za-z0-9_]*)\}", s.replace("{{", "").replace("}}", ""))))


def scan(path):
    """-> (calls: [(line, id, kw names or None if **kw)], stray CJK literals: [(line, text)])
    The fixed prefixes of computed ids and the id-shaped string constants go into scan.prefixes / scan.constants."""
    with open(path, encoding="utf-8") as fh: src = fh.read()
    tree = ast.parse(src); calls = []; stray = []; allowed = set(); docs = set(); prefixes = scan.prefixes; constants = scan.constants
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr) and isinstance(getattr(n.body[0], "value", None), ast.Constant):
            docs.add(id(n.body[0].value))
    for n in tree.body:                                # data constants: NAME = ... at module level, NAME upper case
        if isinstance(n, ast.Assign) and all(isinstance(x, ast.Name) and x.id.upper() == x.id for x in n.targets):
            for c in ast.walk(n.value): allowed.add(id(c))
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and ((isinstance(n.func, ast.Name) and n.func.id == "t") or (isinstance(n.func, ast.Attribute) and n.func.attr == "t" and isinstance(n.func.value, ast.Name) and n.func.value.id == "i18n")):
            if n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str):
                kws = None if any(k.arg is None for k in n.keywords) else sorted(k.arg for k in n.keywords)
                calls.append((n.lineno, n.args[0].value, kws))
            else:
                calls.append((n.lineno, None, None))
                for part in ast.walk(n.args[0]) if n.args else ():     # t(f"prefix.{x}") or t(f"a" if c else f"b"): keep the fixed prefixes
                    if isinstance(part, ast.JoinedStr) and part.values and isinstance(part.values[0], ast.Constant):
                        prefixes.add(part.values[0].value)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and re.fullmatch(r"[a-z_]+\.[a-z0-9_]+", n.value):
            constants.add(n.value)                                     # an id kept in a constant and passed to t() later
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and (CJK.search(n.value) or WIDE.search(n.value)) and id(n) not in allowed and id(n) not in docs and not n.value.startswith("--"):      # "--观众": an option alias kept for old users
            stray.append((n.lineno, n.value[:60]))
    return calls, stray


scan.prefixes = set(); scan.constants = set()


def check(directory=HERE):
    with open(os.path.join(directory, "i18n_catalog.json"), encoding="utf-8") as fh: cat = json.load(fh)
    problems = []; notes = []; used = set()
    for name, table in (("field names", cat["keys"]), ("values", cat["values"])):
        for zh, n in collections.Counter(table.values()).items():
            if n > 1: problems.append(f"{name}: two English names map to {zh!r}")
    for mid, m in cat["messages"].items():
        missing = [L for L in ("en", "zh", "ja") if not str(m.get(L, "")).strip() and m.get("zh", "x") != ""]
        if missing: problems.append(f"message {mid}: no text for {', '.join(missing)}")
        elif len({tuple(placeholders(m[L])) for L in ("en", "zh", "ja")}) > 1: problems.append(f"message {mid}: the three languages use different placeholders")
        if WIDE.search(str(m.get("en", ""))): problems.append(f"message {mid}: full-width punctuation in the English text")
    for token, label in cat.get("labels", {}).items():       # how en/ja show an enum value on its own
        if token not in cat["values"]: problems.append(f"label {token!r}: not a known value")
        if not all(str(label.get(L, "")).strip() for L in ("en", "ja")): problems.append(f"label {token!r}: needs en and ja")
        if WIDE.search(str(label.get("en", ""))): problems.append(f"label {token!r}: full-width punctuation in the English text")
    scan.prefixes.clear(); scan.constants.clear()
    for path in sorted(glob.glob(os.path.join(directory, "*.py"))):
        name = os.path.basename(path)
        if name.startswith("test_"):                    # tests call unknown ids on purpose: only count what they use
            used.update(mid for _, mid, _ in scan(path)[0] if mid); continue
        calls, stray = scan(path)
        for line, mid, kws in calls:
            if mid is None: notes.append(f"{name}:{line} t() called with a computed id (not checked)"); continue
            used.add(mid)
            if mid not in cat["messages"]: problems.append(f"{name}:{line} unknown message id {mid!r}"); continue
            if kws is not None and kws != placeholders(cat["messages"][mid]["en"]):
                problems.append(f"{name}:{line} {mid}: passes {kws}, the message needs {placeholders(cat['messages'][mid]['en'])}")
        if name not in OWN_TEXT and not name.startswith("test_"):
            for line, text in stray: problems.append(f"{name}:{line} CJK text in code: {text!r}")
    used.update(mid for mid in cat["messages"] if mid in scan.constants or any(mid.startswith(p) for p in scan.prefixes if p))
    unused = sorted(set(cat["messages"]) - used)
    if unused: notes.append(f"{len(unused)} message(s) no call refers to: " + ", ".join(unused[:12]) + (" ..." if len(unused) > 12 else ""))
    return cat, problems, notes


if __name__ == "__main__":
    cat, problems, notes = check()
    print(f"catalog: {len(cat['keys'])} field names, {len(cat['values'])} values, {len(cat['messages'])} messages in en/zh/ja")
    for p in problems: print("  problem:", p)
    for n in notes: print("  note:", n)
    print("ok" if not problems else f"{len(problems)} problem(s)")
    sys.exit(1 if problems else 0)
