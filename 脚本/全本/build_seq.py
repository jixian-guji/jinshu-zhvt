# -*- coding: utf-8 -*-
"""串行编译六册：每册两轮（首轮取页码锚点，次轮写目录）。"""
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_quanben import BOOKS, build_book   # noqa: E402

vols = json.load(open(os.path.join(HERE, "vols.json"), encoding="utf-8"))
only = [int(x) for x in sys.argv[1:]] or None

for idx, cname, rng, stem in BOOKS:
    if only and idx not in only:
        continue
    t0 = time.time()
    for rnd in (1, 2):
        path, nv, han, nl = build_book((idx, cname, rng, stem), vols)
        r = subprocess.run(
            ["xelatex", "-interaction=nonstopmode",
             "-cnf-line=pool_size=30000000", "-jobname=" + stem, stem + ".tex"],
            capture_output=True)
        log = open(os.path.join(HERE, stem + ".log"), encoding="utf-8",
                   errors="replace").read()
        pages = re.search(r"Output written on .*?\((\d+) pages", log)
        miss = len(re.findall(r"Missing character", log))
        over = len(re.findall(r"Overfull \\hbox", log))
        print("册%d %-4s 轮%d  %4s 页  缺字 %d  溢出 %d  目录 %s  用时 %.0fs"
              % (idx, cname, rnd, pages.group(1) if pages else "?",
                 miss, over, ("%d 条" % nl) if nl else "—", time.time() - t0),
              flush=True)
        if not pages:
            print("  ！编译失败，见 %s.log" % stem, flush=True)
            break
print("全部完成", flush=True)
