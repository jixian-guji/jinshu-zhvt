# -*- coding: utf-8 -*-
"""全量扫描《晋书》底本的特殊字符：PUA、OCR 占位、拆字记号、小节标记。

输出：
  special_all.txt   逐条列出（码位／卷次／上下文），供定字与校勘
  special_stat.txt  汇总统计
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
VOLS = os.path.join(HERE, "vols.json")

PUA_RE = re.compile(r"[\ue000-\uf8ff]")
OCR_RE = re.compile(r"\[([A-Z]\d{2,4})\]")
SPLIT_RE = re.compile(r"\{[^}]{1,4}\}")
JIE_RE = re.compile(r"[○◎◆◇●]")


def ctx(t, a, b, w=14):
    return t[max(0, a - w):a], t[b:b + w]


def main():
    vols = json.load(open(VOLS, encoding="utf-8"))
    pua = defaultdict(list)     # 码位 → [(卷, 位置, 前, 后)]
    ocr = defaultdict(list)
    spl = []
    jie = []

    for v in vols:
        for pi, p in enumerate(v["paras"]):
            for m in PUA_RE.finditer(p):
                pre, post = ctx(p, m.start(), m.end())
                pua[ord(m.group())].append((v["no"], pi, pre, post))
            for m in OCR_RE.finditer(p):
                pre, post = ctx(p, m.start(), m.end())
                ocr[m.group(1)].append((v["no"], pi, pre, post))
            for m in SPLIT_RE.finditer(p):
                pre, post = ctx(p, m.start(), m.end())
                spl.append((v["no"], pi, m.group(), pre, post))
            for m in JIE_RE.finditer(p):
                pre, post = ctx(p, m.start(), m.end(), 20)
                jie.append((v["no"], pi, m.group(), pre, post))

    lines = []
    lines.append("=========== 一、PUA 码位（%d 种 / %d 处） ==========="
                 % (len(pua), sum(len(x) for x in pua.values())))
    for cp in sorted(pua, key=lambda c: -len(pua[c])):
        items = pua[cp]
        lines.append("\n### U+%04X  ×%d" % (cp, len(items)))
        for no, pi, pre, post in items:
            lines.append("  卷%-4s 段%-4s ... %s［PUA］%s ..." % (no, pi, pre, post))

    lines.append("\n\n=========== 二、OCR 占位（%d 种 / %d 处） ==========="
                 % (len(ocr), sum(len(x) for x in ocr.values())))
    for k in sorted(ocr, key=lambda c: -len(ocr[c])):
        items = ocr[k]
        lines.append("\n### [%s]  ×%d" % (k, len(items)))
        for no, pi, pre, post in items:
            lines.append("  卷%-4s 段%-4s ... %s［%s］%s ..." % (no, pi, pre, k, post))

    lines.append("\n\n=========== 三、拆字记号（%d 处） ===========" % len(spl))
    for no, pi, g, pre, post in spl:
        lines.append("  卷%-4s 段%-4s ... %s%s%s ..." % (no, pi, pre, g, post))

    lines.append("\n\n=========== 四、小节标记（%d 处） ===========" % len(jie))
    for no, pi, g, pre, post in jie:
        lines.append("  卷%-4s 段%-4s %s ... %s［%s］%s ..." % (no, pi, g, pre, g, post))

    open(os.path.join(HERE, "special_all.txt"), "w", encoding="utf-8").write("\n".join(lines))

    stat = []
    stat.append("PUA 种数 %d，实例 %d" % (len(pua), sum(len(x) for x in pua.values())))
    stat.append("OCR 占位 种数 %d，实例 %d" % (len(ocr), sum(len(x) for x in ocr.values())))
    stat.append("拆字记号 %d 处" % len(spl))
    stat.append("小节标记 %d 处（%s）" % (len(jie), dict(Counter(x[2] for x in jie))))
    stat.append("")
    stat.append("PUA 按卷分布：")
    per = Counter()
    for cp, items in pua.items():
        for no, pi, _, _ in items:
            per[no] += 1
    for no in sorted(per, key=lambda x: int(x)):
        stat.append("  卷%-4s %d 处" % (no, per[no]))
    stat.append("")
    stat.append("小节标记按卷分布：")
    perj = Counter(x[0] for x in jie)
    for no in sorted(perj, key=lambda x: int(x)):
        stat.append("  卷%-4s %d 处" % (no, perj[no]))
    open(os.path.join(HERE, "special_stat.txt"), "w", encoding="utf-8").write("\n".join(stat))
    print("\n".join(stat))


if __name__ == "__main__":
    main()
