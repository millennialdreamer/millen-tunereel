#!/usr/bin/env python3
"""check_docs.py - do the English, Chinese and Japanese documents still have the same shape?

    python tools/check_docs.py        exit 1 if a file is missing or the three differ

For every English document it looks at the Chinese and Japanese counterparts and compares,
section by section, how many table rows each section has. It cannot tell whether the words
mean the same thing; it catches the common accident: one language was edited and the others
were not. English is authoritative: change it first, then the other two.
"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRIPLES = [
    ("SKILL.md", "zh/SKILL.zh.md", "ja/SKILL.ja.md"),
    ("README.md", "README.zh.md", "README.ja.md"),
    ("UPDATING.md", "zh/更新办法.md", "ja/UPDATING.md"),
    ("CONTRIBUTING.md", "zh/CONTRIBUTING.zh.md", "ja/CONTRIBUTING.ja.md"),
    ("docs/demo/README.md", "docs/demo/README.zh.md", "docs/demo/README.ja.md"),
    ("tools/README.md", "zh/tools/README.md", "ja/tools/README.md"),
    ("references/01_method.md", "zh/references/01_方法论.md", "ja/references/01_method.md"),
    ("references/02_sound_worlds.md", "zh/references/02_声音世界包.md", "ja/references/02_sound_worlds.md"),
    ("references/03_association_risks.md", "zh/references/03_联想风险卡.md", "ja/references/03_association_risks.md"),
    ("references/04_texture_dictionary.md", "zh/references/04_质感词典.md", "ja/references/04_texture_dictionary.md"),
    ("references/05_arrangement_techniques.md", "zh/references/05_编排手法卡.md", "ja/references/05_arrangement_techniques.md"),
    ("references/06_songs_an_audience_recognises.md", "zh/references/06_按观众找认得的歌.md", "ja/references/06_songs_an_audience_recognises.md"),
    ("references/07_cue_sheet_format.md", "zh/references/07_编排单格式.md", "ja/references/07_cue_sheet_format.md"),
    ("references/08_step_details.md", "zh/references/08_每步细则.md", "ja/references/08_step_details.md"),
    ("templates/taste_profile.md", "zh/templates/口味档案.md", "ja/templates/taste_profile.md"),
    ("templates/project_config.md", "zh/templates/项目配置.md", "ja/templates/project_config.md"),
    ("templates/used_songs.md", "zh/templates/用过清单.md", "ja/templates/used_songs.md"),
    ("templates/track_brief.md", "zh/templates/点歌单.md", "ja/templates/track_brief.md"),
]


def shape(rel):
    """Table rows per section, in order. None if the file is missing."""
    try:
        with open(os.path.join(ROOT, rel), encoding="utf-8") as f: t = f.read()
    except FileNotFoundError:
        return None
    t = re.sub(r"\A---\n[\s\S]*?\n---\n", "", t)        # skill front matter
    t = re.sub(r"(?ms)^```.*?^```", "", t)               # code blocks may contain '#' and '|'
    out = [0]
    for line in t.splitlines():
        if re.match(r"#{1,6} ", line): out.append(0)
        elif line.lstrip().startswith("|"): out[-1] += 1
    return out


def check():
    problems = []
    for en, zh, ja in TRIPLES:
        a, b, c = shape(en), shape(zh), shape(ja)
        for rel, s in ((en, a), (zh, b), (ja, c)):
            if s is None: problems.append(f"missing: {rel}")
        if None in (a, b, c) or a == b == c: continue
        i = next(i for i in range(max(map(len, (a, b, c)))) if len({tuple(x[i:i + 1]) for x in (a, b, c)}) > 1)
        problems.append(f"{en} ({len(a) - 1} sections) | {zh} ({len(b) - 1}) | {ja} ({len(c) - 1}): table rows differ from section {i}: {a[i:i + 3]} / {b[i:i + 3]} / {c[i:i + 3]}")
    return problems


if __name__ == "__main__":
    p = check()
    for x in p: print("  ", x)
    print("ok: %d documents in three languages have the same sections and tables" % len(TRIPLES) if not p else f"{len(p)} problem(s)")
    sys.exit(1 if p else 0)
