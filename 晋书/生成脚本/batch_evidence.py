# -*- coding: utf-8 -*-
"""批量旁证：为《晋书》全部 PUA / OCR 占位位置在殆知阁全库反查同文异本。

做法：
  1. 从 vols.json 取每处 PUA 的左右各 4 个汉字，构造模式（中间捕获 1–2 汉字）；
  2. 每个汉字展开为 [简繁] 字符类，兼容全库繁简混排；
  3. 模式去重后分批流式扫描全库（排除晋书底本自身）；
  4. 输出每个唯一模式的候选字统计。

用法：
  python batch_evidence.py            # 全部
  python batch_evidence.py --cp E449  # 只看某码位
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
REPOS = ["史藏", "子藏", "集藏", "儒藏", "艺藏", "诗藏", "编年"]
SKIP = {"晋书.txt"}          # 底本自身，无旁证价值

HAN = re.compile(r"[\u4e00-\u9fff]")
PUA_RE = re.compile(r"[\ue000-\uf8ff]")
OCR_RE = re.compile(r"\[([A-Z]\d{2,4})\]")


def cls(ch):
    """单字 → [简繁] 字符类。"""
    t = S2T.get(ch)
    if t and t != ch:
        return "[%s%s]" % (ch, t)
    return re.escape(ch)


def make_pattern(left, right, gap=r"([\u4e00-\u9fff]{1,2})"):
    """左右汉字串 → 正则。汉字间允许 0–2 个非汉字（标点差异）。"""
    def seq(s):
        return r"[^\u4e00-\u9fff]{0,2}".join(cls(c) for c in s)
    return seq(left) + gap + seq(right)


def collect_targets(vols, only=None):
    """返回 [(标签, 左串, 右串, 卷, 段)]，同模式去重。"""
    seen = {}
    order = []
    for v in vols:
        for pi, p in enumerate(v["paras"]):
            for m in PUA_RE.finditer(p):
                cp = ord(m.group())
                if only and ("%04X" % cp) != only.upper():
                    continue
                lab = "U+%04X" % cp
                _add(seen, order, lab, p, m.start(), m.end(), v["no"], pi)
            for m in OCR_RE.finditer(p):
                if only and only.upper() != m.group(1).upper():
                    continue
                lab = "[%s]" % m.group(1)
                _add(seen, order, lab, p, m.start(), m.end(), v["no"], pi)
    return [seen[k] for k in order]


def _add(seen, order, lab, p, a, b, no, pi):
    left = "".join(HAN.findall(p[max(0, a - 8):a]))[-4:]
    right = "".join(HAN.findall(p[b:b + 8]))[:4]
    if len(left) < 2 or len(right) < 2:
        return
    key = (lab, left, right)
    if key in seen:
        return
    seen[key] = (lab, left, right, no, pi)
    order.append(key)


def scan(patterns, limit=8, ctx=16, batch=600):
    """分批流式扫描，返回 {pattern: [(字, 文件, 上下文)]}"""
    hits = collections.defaultdict(list)
    keys = list(patterns)
    files = 0
    for i in range(0, len(keys), batch):
        chunk = keys[i:i + batch]
        comp = {k: re.compile(make_pattern(k[1], k[2])) for k in chunk}
        for repo in REPOS:
            base = os.path.join(ROOT, repo)
            if not os.path.isdir(base):
                continue
            for dirpath, _dirs, fs in os.walk(base):
                for fn in fs:
                    if not fn.lower().endswith(".txt") or fn in SKIP:
                        continue
                    path = os.path.join(dirpath, fn)
                    try:
                        with open(path, encoding="utf-8-sig", errors="replace") as f:
                            txt = f.read()
                    except OSError:
                        continue
                    if i == 0:
                        files += 1
                    for k, cre in comp.items():
                        if len(hits[k]) >= limit:
                            continue
                        for m in cre.finditer(txt):
                            a = max(0, m.start() - ctx)
                            b = min(len(txt), m.end() + ctx)
                            hits[k].append((m.group(1),
                                            os.path.relpath(path, ROOT),
                                            txt[a:b].replace("\n", "|")))
                            if len(hits[k]) >= limit:
                                break
        print("  批 %d/%d 完成" % (i // batch + 1, (len(keys) + batch - 1) // batch),
              file=sys.stderr)
    return hits, files


def main():
    only = None
    if len(sys.argv) > 2 and sys.argv[1] == "--cp":
        only = sys.argv[2]
    vols = json.load(open(os.path.join(HERE, "vols.json"), encoding="utf-8"))
    targets = collect_targets(vols, only)
    keys = [(t[0], t[1], t[2]) for t in targets]
    print("唯一模式 %d 条（原始位置 %d 处）" % (len(keys), len(targets)), file=sys.stderr)

    hits, files = scan(keys)
    out = ["扫描文件 %d 个，唯一模式 %d 条" % (files, len(keys)), ""]
    by_lab = collections.defaultdict(list)
    for t in targets:
        by_lab[t[0]].append(t)

    for lab in by_lab:
        out.append("=" * 24 + " " + lab)
        for t in by_lab[lab]:
            k = (t[0], t[1], t[2])
            rows = hits.get(k, [])
            head = "  「%s ［%s］ %s」 卷%s 段%s" % (t[1], lab, t[2], t[3], t[4])
            if not rows:
                out.append(head + "  → 无命中")
                continue
            cnt = collections.Counter(r[0] for r in rows)
            out.append(head + "  → " + "，".join("%s×%d" % (a, b) for a, b in cnt.most_common(4)))
            for ch, f, seg in rows[:3]:
                out.append("        「%s」%s  %s" % (ch, f, seg[:70]))
        out.append("")
    txt = "\n".join(out)
    open(os.path.join(HERE, "evidence_all.txt"), "w", encoding="utf-8").write(txt)
    print(txt[:3000])


if __name__ == "__main__":
    main()
