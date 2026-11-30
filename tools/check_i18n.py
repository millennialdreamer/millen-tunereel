#!/usr/bin/env python3
"""check_i18n.py - is the word list (i18n_catalog.json) complete and consistent?

    python check_i18n.py            report; exit 1 if something is missing or inconsistent
    python check_i18n.py --dump X   also write every extracted string to X (json), for translators

The tools keep Chinese strings in the code. This script pulls them out of the source with `ast`
and checks that each one is accounted for in the catalog as one of:
  keys      a JSON field name            -> English name
  values    an enum value                -> English token
  messages  a sentence shown to a person -> en / ja templates ({0} {1} ... are the f-string holes)
  skip      not for people: search terms, parsing tables, file suffixes, argparse dest names
A string in none of the four is printed in Chinese whatever the interface language is.
"""
import ast, glob, json, os, re, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
CJK = re.compile(r"[㐀-鿿]")
SELF = ("bgm.py", "i18n.py", "check_i18n.py", "demo.py", "run_tests.py", "check_docs.py")


def _template(node, src):
    """f-strings and '+' chains -> one template with {0} {1} holes."""
    parts = []; holes = []

    def walk(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, str): parts.append(n.value.replace("{", "{{").replace("}", "}}"))
        elif isinstance(n, ast.JoinedStr):
            for v in n.values:
                if isinstance(v, ast.Constant): parts.append(str(v.value).replace("{", "{{").replace("}", "}}"))
                else: parts.append("{%d}" % len(holes)); holes.append(ast.get_source_segment(src, v.value) or "?")
        elif isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add): walk(n.left); walk(n.right)
        else: parts.append("{%d}" % len(holes)); holes.append(ast.get_source_segment(src, n) or "?")
    walk(node)
    return "".join(parts), holes


def _is_str(n):
    return (isinstance(n, ast.Constant) and isinstance(n.value, str)) or isinstance(n, ast.JoinedStr)


def _str_add(n):
    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add): return _str_add(n.left) or _str_add(n.right)
    return _is_str(n)


def extract_file(path):
    """-> (field names used as dict keys, [{'l': line, 'zh': template, 'holes': [...]}, ...])"""
    with open(path, encoding="utf-8") as fh: src = fh.read()
    tree = ast.parse(src)
    keys = set(); out = []; done = set(); docs = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr) and isinstance(getattr(n.body[0], "value", None), ast.Constant):
            docs.add(id(n.body[0].value))

    def key(k, short=False):
        if isinstance(k, ast.Constant) and isinstance(k.value, str) and CJK.search(k.value) and (not short or len(k.value) <= 12):
            keys.add(k.value); done.add(id(k))
    for n in ast.walk(tree):
        if isinstance(n, ast.Dict):
            for k in n.keys: key(k)
        elif isinstance(n, ast.Subscript): key(n.slice)
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("get", "setdefault", "pop") and n.args: key(n.args[0])
        elif isinstance(n, ast.Compare) and len(n.ops) == 1 and isinstance(n.ops[0], (ast.In, ast.NotIn)): key(n.left, short=True)

    def visit(n):
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add) and _str_add(n):
            t, holes = _template(n, src)
            if CJK.search(t): out.append({"l": n.lineno, "zh": t, "holes": holes})
            for c in ast.walk(n):
                if _is_str(c): done.add(id(c))
            inner(n); return
        if isinstance(n, ast.JoinedStr) and id(n) not in done:
            t, holes = _template(n, src)
            if CJK.search(t): out.append({"l": n.lineno, "zh": t, "holes": holes})
            done.add(id(n))
            for v in n.values:
                if not isinstance(v, ast.Constant): visit(v)
            return
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in done and id(n) not in docs and CJK.search(n.value):
            out.append({"l": n.lineno, "zh": n.value.replace("{", "{{").replace("}", "}}"), "holes": []}); done.add(id(n)); return
        for c in ast.iter_child_nodes(n): visit(c)

    def inner(n):
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add): inner(n.left); inner(n.right)
        elif isinstance(n, ast.JoinedStr):
            for v in n.values:
                if not isinstance(v, ast.Constant): visit(v)
        elif not isinstance(n, ast.Constant): visit(n)
    visit(tree)
    return sorted(keys), out


def extract(directory=HERE):
    keys = {}; strings = {}
    for p in sorted(glob.glob(os.path.join(directory, "*.py"))):
        name = os.path.basename(p)
        if name.startswith("测_") or name.startswith("test_") or name in SELF: continue
        k, s = extract_file(p)
        for x in k: keys.setdefault(x, []).append(name)
        strings[name] = s
    return keys, strings


def holes(s):
    return sorted(re.findall(r"\{(\d+)\}", s))


def check(directory=HERE):
    with open(os.path.join(directory, "i18n_catalog.json"), encoding="utf-8") as fh: cat = json.load(fh)
    keys, strings = extract(directory)
    problems = []; missing = []
    for k in keys:
        if k not in cat["keys"] and k not in cat.get("skip", []): missing.append(("field name", ",".join(keys[k]), 0, k))
    for name, n in collections.Counter(cat["keys"].values()).items():
        if n > 1: problems.append(f"two field names map to {name!r}")
    for name, n in collections.Counter(cat["values"].values()).items():
        if n > 1: problems.append(f"two values map to {name!r}")
    known = {m["zh"] for m in cat["messages"]} | set(cat.get("skip", [])) | set(cat["values"]) | set(cat["keys"])
    for f, lst in strings.items():
        for x in lst:
            if x["zh"] not in known and re.search(r"[一-鿿]{2}", x["zh"]): missing.append(("string", f, x["l"], x["zh"]))
    for m in cat["messages"]:
        for L in ("en", "ja"):
            if not m.get(L, "").strip(): problems.append(f"{m.get('f')}:{m.get('l')} has no {L} text")
            elif holes(m[L]) != holes(m["zh"]): problems.append(f"{m.get('f')}:{m.get('l')} {L} placeholders differ from the source: {m['zh'][:50]}")
    return cat, keys, strings, missing, problems


if __name__ == "__main__":
    cat, keys, strings, missing, problems = check()
    if "--dump" in sys.argv:
        json.dump({"keys": keys, "strings": strings}, open(sys.argv[sys.argv.index("--dump") + 1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    n = sum(len(v) for v in strings.values())
    print(f"catalog: {len(cat['keys'])} field names, {len(cat['values'])} values, {len(cat['messages'])} messages, {len(cat.get('skip', []))} skipped; source: {len(keys)} field names, {n} strings")
    for kind, f, l, s in missing: print(f"  missing {kind}  {f}:{l}  {s[:100]!r}")
    for p in problems: print("  problem ", p)
    print("ok" if not missing and not problems else f"{len(missing)} missing, {len(problems)} problems")
    sys.exit(1 if missing or problems else 0)
