# -*- coding: utf-8 -*-
"""第二轮旁证：短模式（左右各 3 汉字），专攻首轮无命中的码位。

首轮用左右各 4 汉字 + 标点容忍，对异文鲁棒性不足；
本轮的短模式放宽到左右各 3 汉字、标点容忍 0–2，
命中率提高但须人工判读（类书系统性地把生僻字换成「防」等伪字）。
"""
import json
import os
import re
import sys
import collections

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from s2t import S2T   # noqa: E402

ROOT = r"C:/git/daizhigev20"
REPOS = ["史藏", "子藏", "集藏", "儒藏", "艺藏", "诗藏"]
SKIP = {"晋书.txt"}
HAN = re.compile(r"[\u4e00-\u9fff]")
PUA_RE = re.compile(r"[\ue000-\uf8ff]")
OCR_RE = re.compile(r"\[([A-Z]\d{2,4})\]")

# 首轮无命中或命中过少的码位
WANT = {
    0xE406, 0xE4C0, 0xE4C1, 0xE3FF, 0xE467, 0xE4B9, 0xE409, 0xE3FD,
    0xE400, 0xE401, 0xE403, 0xE407, 0xE4A3, 0xE3FE, 0xE848, 0xE4AE,
    0xE836, 0xE405, 0xE4B8, 0xE4B7, 0xE1CF, 0xE4BE, 0xE3AB, 0xE404,
    0xE232, 0xE1D6, 0xE4BC, 0xE567, 0xE583, 0xE4C7, 0xE3AB,
}


def cls(ch):
    t = S2T.get(ch)
    return "[%s%s]" % (ch, t) if t and t != ch else re.escape(ch)


def make_pattern(left, right):
    def seq(s):
        return r"[^\u4e00-\u9fff]{0,2}".join(cls(c) for c in s)
    return seq(left) + r"([\u4e00-\u9fff]{1,2})" + seq(right)


def main():
    vols = json.load(open(os.path.join(HERE, "vols.json"), encoding="utf-8"))
    seen, order = {}, []
    for v in vols:
        for pi, p in enumerate(v["paras"]):
            for m in PUA_RE.finditer(p):
                cp = ord(m.group())
                if cp not in WANT:
                    continue
                left = "".join(HAN.findall(p[max(0, m.start() - 6):m.start()]))[-3:]
                right = "".join(HAN.findall(p[m.end():m.end() + 6]))[:3]
                if len(left) < 2 or len(right) < 2:
                    continue
                k = (cp, left, right)
                if k in seen:
                    continue
                seen[k] = (cp, left, right, v["no"], pi)
                order.append(k)

    print("短模式 %d 条" % len(order), file=sys.stderr)
    comp = {k: re.compile(make_pattern(k[1], k[2])) for k in order}
    hits = collections.defaultdict(list)
    LIM = 6
    files = 0
    for repo in REPOS:
        base = os.path.join(ROOT, repo)
        if not os.path.isdir(base):
            continue
        for dp, _d, fs in os.walk(base):
            for fn in fs:
                if not fn.lower().endswith(".txt") or fn in SKIP:
                    continue
                try:
                    txt = open(os.path.join(dp, fn), encoding="utf-8-sig",
                               errors="replace").read()
                except OSError:
                    continue
                files += 1
                for k, cre in comp.items():
                    if len(hits[k]) >= LIM:
                        continue
                    for m in cre.finditer(txt):
                        a = max(0, m.start() - 14)
                        b = min(len(txt), m.end() + 14)
                        hits[k].append((m.group(1),
                                        os.path.relpath(os.path.join(dp, fn), ROOT),
                                        txt[a:b].replace("\n", "|")))
                        if len(hits[k]) >= LIM:
                            break

    out = ["扫描 %d 文件，短模式 %d 条" % (files, len(order)), ""]
    bycp = collections.defaultdict(list)
    for k in order:
        bycp[k[0]].append(k)
    for cp in sorted(bycp):
        out.append("=" * 24 + " U+%04X" % cp)
        allc = collections.Counter()
        for k in bycp[cp]:
            rows = hits.get(k, [])
            head = "  「%s ［?］ %s」 卷%s 段%s" % (k[1], k[2], seen[k][3], seen[k][4])
            if not rows:
                out.append(head + "  → 无命中")
                continue
            cnt = collections.Counter(r[0] for r in rows)
            for a, b in cnt.items():
                allc[a] += b
            out.append(head + "  → " + "，".join("%s×%d" % (a, b) for a, b in cnt.most_common(4)))
            for ch, f, seg in rows[:3]:
                out.append("        「%s」%s  %s" % (ch, f, seg[:64]))
        out.append("  【码位汇总】" + "，".join("%s×%d" % (a, b) for a, b in allc.most_common(6)))
        out.append("")
    txt = "\n".join(out)
    open(os.path.join(HERE, "evidence_short.txt"), "w", encoding="utf-8").write(txt)
    print(txt)


if __name__ == "__main__":
    main()
