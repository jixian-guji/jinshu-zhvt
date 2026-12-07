# -*- coding: utf-8 -*-
"""统计各册零字页（正文区无汉字，仅书口）与 1-3 字孤叶页。"""
import io
import os
import re
import subprocess
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
HAN = re.compile(r"[\u4e00-\u9fff]")
STEMS = ["jinshu_1_diji", "jinshu_2_zhi", "jinshu_3_lie1",
         "jinshu_4_lie2", "jinshu_5_lie3", "jinshu_6_zaiji"]


def run(cmd):
    r = subprocess.run(cmd, capture_output=True)
    return r.stdout.decode("utf-8", "replace")


def pages(pdf):
    m = re.search(r"Pages:\s+(\d+)", run(["pdfinfo", pdf]))
    return int(m.group(1)) if m else 0


def text(pdf, p):
    return "".join(run(["pdftotext", "-f", str(p), "-l", str(p), pdf, "-"]).split())


tot = 0
for stem in STEMS:
    pdf = os.path.join(HERE, stem + ".pdf")
    if not os.path.exists(pdf):
        print("缺 %s" % stem)
        continue
    n = pages(pdf)
    zero, thin = [], []
    for p in range(1, n + 1):
        c = len(HAN.findall(text(pdf, p)))
        # 书口本身含「晋书＋卷名＋汉字页码」，约 5-9 字；正文区无字时总数仍 <12
        if c <= 12:
            zero.append(p)
        elif c <= 40:
            thin.append((p, c))
    tot += len(zero)
    print("%-16s 页%4d  零字页 %2d %s" % (stem, n, len(zero), zero[:15]))
    if thin:
        print("%-16s        孤叶(1-3字) %2d %s" % ("", len(thin), thin[:15]))
print("零字页合计 %d" % tot)
