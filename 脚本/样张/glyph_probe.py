# -*- coding: utf-8 -*-
"""字形墨迹检测：判断 PDF 中每个字符是否真的画出了墨迹。

用法：python glyph_probe.py <pdf> [页码从1起]
对每一页：提取 rawdict 的每个字符及其 bbox，渲染该 bbox 区域，
统计非背景像素数。墨迹≈0 的字符即「字形缺失 / 画不出来」。
"""
import sys
import pymupdf


def ink_count(page, bbox, zoom=4):
    """渲染 bbox 区域，返回非白像素数。"""
    r = pymupdf.Rect(bbox)
    if r.is_empty or r.width <= 0 or r.height <= 0:
        return 0
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=r)
    n = 0
    samples = pix.samples
    step = pix.n
    for i in range(0, len(samples), step):
        # 背景为白；任何通道 < 200 记为墨
        if samples[i] < 200 or (step > 1 and samples[i + 1] < 200):
            n += 1
    return n


def scan(pdf, pages=None, zoom=4):
    doc = pymupdf.open(pdf)
    rows = []
    targets = pages or range(1, len(doc) + 1)
    for pno in targets:
        if pno < 1 or pno > len(doc):
            continue
        page = doc[pno - 1]
        d = page.get_text("rawdict")
        for blk in d.get("blocks", []):
            for ln in blk.get("lines", []):
                for sp in ln.get("spans", []):
                    for ch in sp.get("chars", []):
                        c = ch["c"]
                        if c.strip() == "":
                            continue
                        n = ink_count(page, ch["bbox"], zoom)
                        rows.append((pno, c, n, ch["bbox"], sp.get("font", "")))
    doc.close()
    return rows


def main():
    pdf = sys.argv[1]
    pages = [int(x) for x in sys.argv[2:]] or None
    rows = scan(pdf, pages)
    # 按字符聚合
    agg = {}
    for pno, c, n, bb, font in rows:
        a = agg.setdefault(c, {"n": 0, "min": 10**9, "max": 0, "font": set()})
        a["n"] += 1
        a["min"] = min(a["min"], n)
        a["max"] = max(a["max"], n)
        a["font"].add(font)
    print("字符种类", len(agg), "实例", len(rows))
    print("\n--- 墨迹为 0 的字符（字形缺失）---")
    bad = [(c, a) for c, a in agg.items() if a["max"] == 0]
    if not bad:
        print("  （无）")
    for c, a in sorted(bad, key=lambda x: x[0]):
        print("  %r U+%04X  次数%3d  字体 %s" % (c, ord(c), a["n"], ",".join(sorted(a["font"]))))
    print("\n--- 非汉字字符明细（标点/符号）---")
    for c, a in sorted(agg.items(), key=lambda x: x[0]):
        if "\u4e00" <= c <= "\u9fff":
            continue
        print("  %r U+%04X  次数%3d  墨迹 %d~%d  字体 %s"
              % (c, ord(c), a["n"], a["min"], a["max"], ",".join(sorted(a["font"]))))


if __name__ == "__main__":
    main()
