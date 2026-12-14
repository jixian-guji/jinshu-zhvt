# -*- coding: utf-8 -*-
"""《晋书》竖排样张验收。

五项：
1) 汉字多重集对校（底本 vs 生成 tex）——查丢字/多字
2) 缺字（Missing character）与溢出（Overfull \\hbox）
3) 近空页扫描（正文区几乎无字的页）
4) 列首孤立标点（句读圈贴在列首＝段边界错位）
5) 字体嵌入
"""
import collections
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, "jinshu_sample.tex")
PDF = os.path.join(HERE, "jinshu_sample.pdf")
LOG = os.path.join(HERE, "jinshu_sample.log")

HAN = re.compile(r"[\u4e00-\u9fff]")


def run(cmd):
    r = subprocess.run(cmd, capture_output=True)
    return r.stdout.decode("utf-8", "replace")


def tex_body():
    s = open(TEX, encoding="utf-8").read()
    return s[s.index(r"\begin{document}"):]


def count_source():
    """底本侧：vols.json 里样张各卷的汉字多重集（只算经 clean 后的结果）。"""
    sys.path.insert(0, HERE)
    import build_sample as B
    vols = json.load(open(os.path.join(HERE, "vols.json"), encoding="utf-8"))
    want = [int(x) for x in sys.argv[1:]] or [1, 2, 11, 31, 101]
    c = collections.Counter()
    for v in vols:
        if v["no"] not in want:
            continue
        for p in v["paras"]:
            c.update(HAN.findall(B.clean(p)))
    return c


def count_tex():
    body = tex_body()
    # 剔除命令与参数中的非正文汉字：只取 \\hspace*{2em} 之后到行尾的内容
    c = collections.Counter()
    for line in body.splitlines():
        if line.startswith(r"\hspace*{2em}"):
            c.update(HAN.findall(line))
    # 韵文与题头另行计入
    for line in body.splitlines():
        if line.startswith(r"\hbox to \hsize"):
            c.update(HAN.findall(line))
    # 论赞题头 \shuzanheadw{半宽}{题头文字}
    for m in re.finditer(r"\\shuzanheadw\{[^}]*\}\{([^}]*)\}", body):
        c.update(HAN.findall(m.group(1)))
    return c


def main():
    print("=" * 60)
    print("《晋书》竖排样张验收")
    print("=" * 60)

    # 1 丢字
    src = count_source()
    got = count_tex()
    miss = src - got
    extra = got - src
    print("\n[1] 汉字多重集对校")
    print("    底本 %d 字 / 生成 %d 字" % (sum(src.values()), sum(got.values())))
    print("    缺失 %d 种 %d 字" % (len(miss), sum(miss.values())))
    if miss:
        print("      " + "  ".join("%s×%d" % (k, v) for k, v in miss.most_common(15)))
    print("    多出 %d 种 %d 字" % (len(extra), sum(extra.values())))
    if extra:
        print("      " + "  ".join("%s×%d" % (k, v) for k, v in extra.most_common(15)))

    # 2 缺字与溢出
    log = open(LOG, encoding="utf-8", errors="replace").read()
    mc = len(re.findall(r"Missing character", log))
    ov_h = len(re.findall(r"Overfull \\hbox", log))
    ov_v = len(re.findall(r"Overfull \\vbox", log))
    pages = re.search(r"Output written on .*?\((\d+) pages", log)
    print("\n[2] 编译诊断")
    print("    页数 %s" % (pages.group(1) if pages else "?"))
    print("    Missing character %d / Overfull \\hbox %d / Overfull \\vbox %d"
          % (mc, ov_h, ov_v))

    # 3 近空页
    n = int(pages.group(1)) if pages else 0
    print("\n[3] 近空页扫描（正文区汉字 < 8）")
    empty = []
    for p in range(1, n + 1):
        t = run(["pdftotext", "-f", str(p), "-l", str(p), PDF, "-"])
        han = len(HAN.findall(t))
        if han < 8:
            empty.append((p, han, "".join(t.split())[:40]))
    if empty:
        for p, k, s in empty:
            print("    页 %3d  汉字 %2d  %s" % (p, k, s))
    else:
        print("    （无）")

    # 4 列首孤立标点：pdftotext 按列输出，行首若为标点即可疑
    print("\n[4] 列首孤立标点扫描")
    bad = []
    for p in range(1, n + 1):
        t = run(["pdftotext", "-f", str(p), "-l", str(p), PDF, "-"])
        for ln in t.splitlines():
            s = ln.strip()
            if s and s[0] in "。、，；：！？":
                bad.append((p, s[:30]))
    if bad:
        for p, s in bad[:20]:
            print("    页 %3d  %s" % (p, s))
        print("    合计 %d 处" % len(bad))
    else:
        print("    （无）")

    # 5 字体嵌入
    print("\n[5] 字体嵌入")
    info = run(["pdffonts", PDF])
    print("    " + "\n    ".join(info.strip().splitlines()[:12]))

    print("\n" + "=" * 60)


if __name__ == "__main__":
    main()
