# -*- coding: utf-8 -*-
"""PUA 定字旁证：在殆知阁全库中按正则反查同文异本。

用法：
  python pua_evidence.py            # 跑内置候选表
  python pua_evidence.py "朐.，拔其"  # 临时查一条

思路：底本 PUA 字形 → 用 `.` 通配，在其它文献中找同句，
命中处对应的真字即候选。多源一致则置信度高。
"""
import os
import re
import sys
import collections

ROOT = r"C:/git/daizhigev20"
REPOS = ["史藏", "子藏", "集藏", "儒藏", "艺藏", "诗藏"]

# (标签, 正则模式)  —— 模式中的 . 即待定 PUA 字
CASES = [
    ("卷1 U+E583 朐?",     r"至于朐(.)，拔其新丰县"),
    ("卷11 U+E3AB 天?",    r"三星曰天(.)，主盛饘粥"),
    ("卷31 U+E519 天?",    r"母仪天(.)，助宣王化"),
    ("卷31 A155 父?",      r"泰山南城人。父(.)，上党太守"),
    ("卷31 A148 婉?",      r"婉(.)有妇德，美映椒房"),
    ("卷31 U+E4B8 娣?",    r"娣(.)以媵御"),
    ("卷31 U+E345 踧?",    r"瓘大踧(.)"),
    ("卷31 U+E4BF+E7B2",   r"陈(..)等唱伐成都王"),
]


def scan(patterns, repos=REPOS, limit=6, ctx=18):
    """流式扫描，返回 {pattern: [(字, 文件, 上下文)]}"""
    hits = collections.defaultdict(list)
    comp = {p: re.compile(p) for p in patterns}
    nfile = 0
    for repo in repos:
        base = os.path.join(ROOT, repo)
        if not os.path.isdir(base):
            continue
        for dirpath, _dirs, files in os.walk(base):
            for fn in files:
                if not fn.lower().endswith(".txt"):
                    continue
                path = os.path.join(dirpath, fn)
                try:
                    with open(path, encoding="utf-8-sig", errors="replace") as f:
                        txt = f.read()
                except OSError:
                    continue
                nfile += 1
                for p, cre in comp.items():
                    if len(hits[p]) >= limit:
                        continue
                    for m in cre.finditer(txt):
                        a = max(0, m.start() - ctx)
                        b = min(len(txt), m.end() + ctx)
                        seg = txt[a:b].replace("\n", "|")
                        got = m.group(1) if cre.groups else m.group(0)
                        hits[p].append((got, os.path.relpath(path, ROOT), seg))
                        if len(hits[p]) >= limit:
                            break
    return hits, nfile


def main():
    if len(sys.argv) > 1:
        cases = [("临时", sys.argv[1])]
    else:
        cases = CASES
    hits, nfile = scan([p for _, p in cases])
    print("扫描文件 %d 个\n" % nfile)
    for label, pat in cases:
        print("=" * 20, label, " 模式:", pat)
        rows = hits.get(pat, [])
        if not rows:
            print("   （无命中）")
            continue
        cnt = collections.Counter(r[0] for r in rows)
        print("   候选字:", ", ".join("%s×%d" % (k, v) for k, v in cnt.most_common()))
        for ch, f, seg in rows[:4]:
            print("   「%s」 %s" % (ch, f))
            print("        %s" % seg)
        print()


if __name__ == "__main__":
    main()
