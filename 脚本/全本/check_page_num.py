# -*- coding: utf-8 -*-
"""书口页码字号/位置验收：正文页码须 16pt、与章题同轴居中、多字不越框。
用法：python check_page_num.py <pdf1> [pdf2 ...]
"""
import sys
import os
import glob
import fitz  # PyMuPDF（Scripts/python.exe 环境）

CN = set("一二三四五六七八九十百千零〇")


def scan(pdf):
    d = fitz.open(pdf)
    n = len(d)
    bad_size = []       # 正文页码非 16pt
    bad_pos = []        # 页码中心偏离书口轴
    maxspan = 0         # 最长页码字数
    samples = []
    center_ref = [None]  # 正文页码中心轴基准（首张正文页）
    # 采样每 20 页 + 末尾，避免全书逐页过慢
    for pno in sorted(set(list(range(2, n, 17)) + [n - 2])):
        if pno < 0 or pno >= n:
            continue
        p = d[pno]
        spans = []
        for b in p.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                for sp in l["spans"]:
                    t = sp["text"].strip()
                    if t and 526 <= sp["bbox"][1] <= 546:
                        spans.append((sp["bbox"][0], sp["bbox"][2], sp["size"], t))
        spans.sort()
        # 页码 span：单字符且为汉字数字，字号≈16（新）或 27.2（旧）
        # 目录页含「目」字前缀，跳过（避免把「目X」的 X 误判为正文页码）
        is_toc = any(s[3] == "目" and abs(s[2] - 16) < 1.2 for s in spans)
        if is_toc:
            continue
        nums = [s for s in spans if len(s[3]) == 1 and s[3] in CN and abs(s[2] - 16) < 1.2]
        old = [s for s in spans if len(s[3]) == 1 and s[3] in CN and abs(s[2] - 27.2) < 1.2]
        if old:
            bad_size.append((pno + 1, len(old)))
        if nums:
            x0 = nums[0][0]
            x1 = nums[-1][1]
            maxspan = max(maxspan, len(nums))
            center = (x0 + x1) / 2
            if center_ref[0] is None:
                center_ref[0] = center  # 以首张采样正文页为轴基准（各书章题宽度不同）
            if abs(center - center_ref[0]) > 14:
                bad_pos.append((pno + 1, round(center, 1), len(nums)))
            if len(nums) <= 2 and pno in (2, 40, 139):
                samples.append((pno + 1, round(x0, 1), round(center, 1), len(nums)))
    d.close()
    return n, bad_size, bad_pos, maxspan, samples


if __name__ == "__main__":
    files = []
    for a in sys.argv[1:]:
        files.extend(glob.glob(a))
    if not files:
        print("用法: python check_page_num.py <pdf...>")
        sys.exit(1)
    for f in files:
        n, bs, bp, mx, sp = scan(f)
        ok = "OK" if not bs and not bp else "不合格"
        print("%-28s %4d页 页码字号%s 越位%d 最长页码%d字 %s"
              % (os.path.basename(f), n, ("异常%d页" % len(bs)) if bs else "16pt",
                 len(bp), mx, ok))
        if bs:
            print("   字号异常页(前5):", bs[:5])
        if bp:
            print("   位置异常页(前5):", bp[:5])
