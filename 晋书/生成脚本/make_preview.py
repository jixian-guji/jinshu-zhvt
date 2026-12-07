# -*- coding: utf-8 -*-
"""出预览图：从六册成品中取代表性页面，渲染 PNG。"""
import io
import os
import re
import subprocess
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "预览")
os.makedirs(OUT, exist_ok=True)
HAN = re.compile(r"[\u4e00-\u9fff]")


def run(cmd):
    r = subprocess.run(cmd, capture_output=True)
    return r.stdout.decode("utf-8", "replace")


def pages(pdf):
    m = re.search(r"Pages:\s+(\d+)", run(["pdfinfo", pdf]))
    return int(m.group(1)) if m else 0


def text(pdf, p):
    return "".join(run(["pdftotext", "-f", str(p), "-l", str(p), pdf, "-"]).split())


def find(pdf, n, cond, lo=2, hi=None):
    for p in range(lo, (hi or n) + 1):
        if cond(text(pdf, p)):
            return p
    return None


def render(pdf, p, name, dpi=150):
    base = os.path.join(OUT, name)
    subprocess.run(["pdftoppm", "-f", str(p), "-l", str(p), "-r", str(dpi),
                    "-png", "-singlefile", pdf, base], capture_output=True)
    return base + ".png"


jobs = [
    ("jinshu_1_diji.pdf", "册一 帝紀"),
    ("jinshu_2_zhi.pdf", "册二 志"),
    ("jinshu_6_zaiji.pdf", "册六 載記"),
]

made = []
for pdf, label in jobs:
    if not os.path.exists(pdf):
        print("缺 %s" % pdf)
        continue
    n = pages(pdf)
    tag = os.path.splitext(pdf)[0]
    # 封面
    made.append((label + " 封面", render(pdf, 1, tag + "_01封面")))
    # 目录：前 10 页内题「目錄」者
    dp = find(pdf, n, lambda t: "目錄" in t, 2, 10)
    if dp:
        made.append((label + " 目录", render(pdf, dp, tag + "_02目录")))
    # 正文：取汉字最多的一页（在 20 页之后）
    best, bn = None, 0
    for p in range(20, min(n, 60) + 1):
        c = len(HAN.findall(text(pdf, p)))
        if c > bn:
            best, bn = p, c
    if best:
        made.append((label + " 正文", render(pdf, best, tag + "_03正文")))
    # 论赞：首个含「赞曰」的页（正文用字随底本为简体，勿写繁体「贊」）
    zp = find(pdf, n, lambda t: "赞曰" in t, 10)
    if zp:
        made.append((label + " 论赞", render(pdf, zp, tag + "_04论赞")))

# 志书小节：册二首个含「○」的页
if os.path.exists("jinshu_2_zhi.pdf"):
    n = pages("jinshu_2_zhi.pdf")
    jp = find("jinshu_2_zhi.pdf", n, lambda t: "○" in t, 20)
    if jp:
        made.append(("册二 志书小节", render("jinshu_2_zhi.pdf", jp, "jinshu_2_zhi_05小节")))

for label, p in made:
    print("%-14s %s" % (label, p))
print("共 %d 张，输出于 %s" % (len(made), OUT))
