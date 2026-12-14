# -*- coding: utf-8 -*-
r"""《晋书》竖排全本验收：逐册核对。

期望文本由 build_quanben.py 直接输出（<stem>.expect.json），不从 tex 反解，
避免正则误伤。核对项：

  1. 汉字多重集：底本（正文＋卷名）vs 生成（expect.json），零丢字零多字
  2. 编译日志：Missing character / Overfull \hbox
  3. 页数、近空页（<60 汉字）
  4. 目录页码与 .aux 锚点一致（仅在目录页范围内查）
  5. 字体是否全部嵌入

用法：python check_quanben.py [册号]
"""
import json
import os
import re
import subprocess
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_quanben import BOOKS, cn_num, read_labels   # noqa: E402
from pua_map import map_pua                             # noqa: E402

HAN = re.compile(r"[\u4e00-\u9fff]")


def run(cmd):
    r = subprocess.run(cmd, capture_output=True)
    return r.stdout.decode("utf-8", "replace")


def pdf_text(pdf, page=None):
    cmd = ["pdftotext"]
    if page:
        cmd += ["-f", str(page), "-l", str(page)]
    cmd += [pdf, "-"]
    return "".join(run(cmd).split())


def count_pages(pdf):
    m = re.search(r"Pages:\s+(\d+)", run(["pdfinfo", pdf]))
    return int(m.group(1)) if m else 0


def main():
    only = int(sys.argv[1]) if len(sys.argv) > 1 else None
    vols = json.load(open(os.path.join(HERE, "vols.json"), encoding="utf-8"))
    rows = []
    for idx, cname, rng, stem in BOOKS:
        if only and idx != only:
            continue
        tex_p = os.path.join(HERE, stem + ".tex")
        pdf_p = os.path.join(HERE, stem + ".pdf")
        exp_p = os.path.join(HERE, stem + ".expect.json")
        log_p = os.path.join(HERE, stem + ".log")
        if not (os.path.exists(tex_p) and os.path.exists(exp_p)):
            print("册%d %s：未生成" % (idx, cname))
            continue

        # 底本侧：正文 + 卷首卷名
        src = Counter()
        for v in vols:
            if v["no"] in rng:
                src.update(HAN.findall(map_pua("".join(v["paras"]))))   # 底本侧同样定字
                # 卷名亦须过 map_pua：底本卷题含 PUA（卷111「慕容E449」），
                # 生成侧已定作「暐」，不比即误报多字。
                src.update(HAN.findall("%s~%s　%s"
                                       % (map_pua(v["juanstr"]),
                                          map_pua(v["title"]),
                                          map_pua(v["short"]))))

        # 生成侧
        exp = Counter()
        for t in json.load(open(exp_p, encoding="utf-8")):
            exp.update(HAN.findall(t))

        lack = src - exp
        extra = exp - src

        miss = over = 0
        if os.path.exists(log_p):
            lg = open(log_p, encoding="utf-8", errors="replace").read()
            miss = len(re.findall(r"Missing character", lg))
            over = len(re.findall(r"Overfull \\hbox", lg))

        pages = count_pages(pdf_p) if os.path.exists(pdf_p) else 0
        thin = []
        if pages:
            for p in range(1, pages + 1):
                if len(HAN.findall(pdf_text(pdf_p, p))) < 60:
                    thin.append(p)

        # 目录页码：只在目录页范围查
        lab = read_labels(os.path.join(HERE, stem + ".aux"))
        bad = []
        if lab and pages:
            ndir = 1
            for p in range(2, min(pages, 10) + 1):
                t = pdf_text(pdf_p, p)
                if "目錄" in t:
                    ndir = p
            for v in vols:
                if v["no"] not in rng:
                    continue
                no = v["no"]
                if no not in lab:
                    bad.append((no, "无锚点"))
                    continue
                want = cn_num(lab[no])
                ok = False
                for p in range(2, ndir + 1):
                    t = pdf_text(pdf_p, p)
                    if map_pua(v["short"]) in t and want in t:
                        ok = True
                        break
                if not ok:
                    bad.append((no, "目录页码应为 %s" % want))

        fonts = run(["pdffonts", pdf_p]) if os.path.exists(pdf_p) else ""
        notemb = [l for l in fonts.splitlines()[2:] if " no " in l]

        print("=" * 60)
        print("册%d %s  %s" % (idx, cname, stem))
        print("  底本汉字 %d ｜ 生成 %d" % (sum(src.values()), sum(exp.values())))
        print("  丢字 %d %s" % (sum(lack.values()),
                              dict(lack.most_common(6)) if lack else ""))
        print("  多字 %d %s" % (sum(extra.values()),
                              dict(extra.most_common(6)) if extra else ""))
        print("  Missing character %d ｜ Overfull \\hbox %d" % (miss, over))
        print("  页数 %d ｜ 近空页 %d %s" % (pages, len(thin), thin[:12]))
        print("  目录异常 %d %s" % (len(bad), bad[:5]))
        print("  未嵌入字体 %d" % len(notemb))

        rows.append((idx, cname, sum(src.values()), sum(lack.values()),
                     sum(extra.values()), miss, over, pages, len(thin), len(bad)))

    print("\n" + "=" * 60)
    print("%-4s %-8s %9s %6s %6s %6s %6s %7s %6s %6s"
          % ("册", "名", "汉字", "丢字", "多字", "缺字", "溢出", "页数", "空页", "目录"))
    for r in rows:
        print("%-4d %-8s %9d %6d %6d %6d %6d %7d %6d %6d" % r)
    if rows:
        print("\n合计页数 %d" % sum(r[7] for r in rows))


if __name__ == "__main__":
    main()
