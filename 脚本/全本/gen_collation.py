# -*- coding: utf-8 -*-
"""生成《晋书》校勘表：逐处列出底本特殊字符、上下文、定字与依据。"""
import json, re, sys, io
import pua_map as PM

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

VOLS = json.load(open("vols.json", encoding="utf-8"))

PUA_SET = set(range(0xE000, 0xF900))
OCR_RE = re.compile(r"\[([A-Z]\d{3})\]")
BRACE_RE = re.compile(r"\{([^}]{1,4})\}")
LAT_RE = re.compile(r"[Ａ-Ｚ]{2}")
RAD = set("讠钅饣纟礻衤忄扌犭阝艹罒髟攵疒彳")


def ctx(s, i, span=6):
    a = max(0, i - span)
    b = min(len(s), i + span + 1)
    return s[a:i].replace("\n", ""), s[i + 1:b].replace("\n", "")


rows, que, unk = [], [], []

for v in VOLS:
    # 卷题亦含底本编码（卷111「慕容E449」），一并入表；表头卷名过定字
    jn_raw = v["juanstr"] + "　" + v["short"]
    jn = PM.map_pua(jn_raw)
    head = "\n".join(v["paras"])
    body = head + "\n〔卷〕" + jn_raw + "\n"
    tail0 = len(head) + 1          # 卷题段起点
    i, n = 0, len(body)
    while i < n:
        ch = body[i]
        cp = ord(ch)
        if i >= tail0:                       # 卷题段：整段作上下文，避免被截断
            left = "〔卷题〕" + body[tail0 + 3:i]
            right = body[i + 1:].replace("\n", "")
        else:
            left, right = ctx(body, i)
        sym = fixed = conf = why = None
        adv = 1

        cls = None
        if i + 1 < n and body[i:i + 2] in PM.LAT_MAP:
            sym = body[i:i + 2]
            fixed, conf, why = PM.LAT_MAP[sym]
            cls = "拉丁码"
            adv = 2
        elif cp in PUA_SET:
            if i + 1 < n and (cp, body[i + 1]) in PM.NEXT_MAP:
                fixed, conf, why = PM.NEXT_MAP[(cp, body[i + 1])]
                sym = "U+%04X %s" % (cp, body[i + 1])
                cls = "PUA 合字"
                adv = 2
            elif i + 1 < n and (cp, ord(body[i + 1])) in PM.PAIR_MAP:
                fixed, conf, why = PM.PAIR_MAP[(cp, ord(body[i + 1]))]
                sym = "U+%04X U+%04X" % (cp, ord(body[i + 1]))
                cls = "双码合字"
                adv = 2
            else:
                sym = "U+%04X" % cp
                fixed, conf, why = PM.resolve(cp, left, right)
                cls = "PUA"
        elif i + 1 < n and body[i:i + 2] in PM.BARE_MAP:
            sym = body[i:i + 2]
            fixed, conf, why = PM.BARE_MAP[sym]
            cls = "裸拆字"
            adv = 2
        elif ch == "[":
            m = OCR_RE.match(body, i)
            if m and m.group(1) in PM.OCR_MAP:
                sym = "[%s]" % m.group(1)
                fixed, conf, why = PM.OCR_MAP[m.group(1)]
                cls = "OCR 占位"
                adv = len(m.group(0))
        elif ch == "{":
            m = BRACE_RE.match(body, i)
            if m and m.group(1) in PM.SPLIT_MAP:
                sym = m.group(0)
                fixed, conf, why = PM.SPLIT_MAP[m.group(1)], "高", "拆字记号还原"
                cls = "花括号拆字"
                adv = len(m.group(0))
        elif ch in PM.CHAR_FIX:
            sym = "'%s'" % ch
            fixed, conf, why = PM.CHAR_FIX[ch], "中", "OCR 误识（希腊／西里尔字母）"
            cls = "零散误识"
        elif ch == PM.REPEAT_MARK:
            sym = "'々'"
            fixed = body[i - 1] if i else "□"
            conf, why = "高", "日文叠字记号，展开为前一字"
            cls = "零散误识"
        elif ch == "阝" and i > 0 and 0x3400 <= ord(body[i - 1]) <= 0x9FFF:
            # 部件在左、邑旁在右（共阝），且不在 BARE_MAP 内
            sym = body[i - 1:i + 1]
            fixed = None
        elif i + 1 < n and body[i] in RAD and 0x3400 <= ord(body[i + 1]) <= 0x9FFF:
            sym = body[i:i + 2]
            fixed = None
            adv = 2
        elif i + 1 < n and ch in RAD and 0xE000 <= ord(body[i + 1]) <= 0xF8FF:
            # 部首 + PUA：PUA 定字后即为裸拆字（如 纟 + 林 = 綝）
            nxt = PM.resolve(ord(body[i + 1]), body[max(0, i - 8):i + 1],
                             body[i + 2:i + 10])[0]
            if body[i] + nxt in PM.BARE_MAP:
                fixed, conf, why = PM.BARE_MAP[body[i] + nxt]
                sym = body[i] + "U+%04X" % ord(body[i + 1])
                cls = "裸拆字"
                adv = 2
        elif ch == "阝" and i > 0 and 0x3400 <= ord(body[i - 1]) <= 0x9FFF:
            # 部件在左、邑旁在右（共阝），且不在 BARE_MAP 内
            sym = body[i - 1:i + 1]
            fixed = None

        if sym:
            if fixed is None:
                unk.append((jn, left, sym, right, "底本拆字，字书无对应简体字形，存原貌"))
            elif fixed == "□":
                que.append((jn, left, sym, right, why))
            elif fixed == "":
                rows.append((jn, left, sym, right, "（衍字，删）", conf, why, cls))
            else:
                rows.append((jn, left, sym, right, fixed, conf, why, cls))
        i += adv

out = []
out.append("# 《晋书》全本校勘表\n")
out.append("底本：殆知阁《晋书》（简体、带现代标点）。底本以私用区码位（PUA）、")
out.append("全角拉丁字母码、裸部首拆字、花括号拆字、OCR 占位码表示的疑难字，")
out.append("逐处据上下文、底本自身部件及他书旁证定字；无从考定者存阙作「□」，不臆补。\n")

out.append("## 一、逐处定字（共 %d 处）\n" % len(rows))
out.append("| # | 卷 | 上文 | 原符号 | 下文 | 定字 | 置信 | 依据 |")
out.append("|---|---|---|---|---|---|---|---|")
for k, (jn, l, s, r, f, c, w, _) in enumerate(rows, 1):
    out.append("| %d | %s | %s | `%s` | %s | **%s** | %s | %s |"
               % (k, jn, l, s, r, f, c, w))

out.append("\n## 二、阙文存疑（共 %d 处，未臆补）\n" % len(que))
out.append("| # | 卷 | 上文 | 原符号 | 下文 | 说明 |")
out.append("|---|---|---|---|---|---|")
for k, (jn, l, s, r, w) in enumerate(que, 1):
    out.append("| %d | %s | %s | `%s` | %s | %s |" % (k, jn, l, s, r, w))

out.append("\n## 三、底本拆字存原貌（共 %d 处）\n" % len(unk))
out.append("此类底本以「部首＋部件」记字，而该字无对应简体字形可归，")
out.append("或部件已被 OCR 误识、无从确证，故仍其旧，读者可据上下文自识。\n")
out.append("| # | 卷 | 上文 | 原符号 | 下文 | 说明 |")
out.append("|---|---|---|---|---|---|")
for k, (jn, l, s, r, w) in enumerate(unk, 1):
    out.append("| %d | %s | %s | `%s` | %s | %s |" % (k, jn, l, s, r, w))

out.append("\n## 四、全角拉丁字母码表（%d 码）\n" % len(PM.LAT_MAP))
out.append("底本以两个全角大写字母代表一字（字体槽位编码）。同码异处所指相同，可互校。\n")
out.append("| 码 | 定字 | 置信 | 依据 |")
out.append("|---|---|---|---|")
for k in sorted(PM.LAT_MAP):
    v = PM.LAT_MAP[k]
    out.append("| `%s` | %s | %s | %s |" % (k, v[0], v[1], v[2]))

out.append("\n## 五、双码合字表（%d 组）\n" % len(PM.PAIR_MAP))
out.append("底本偶以一个字的两个 PUA 码位连写，不合并即成重字。\n")
out.append("| 码位 | 定字 | 置信 | 依据 |")
out.append("|---|---|---|---|")
for k in PM.PAIR_MAP:
    v = PM.PAIR_MAP[k]
    out.append("| U+%04X U+%04X | %s | %s | %s |" % (k[0], k[1], v[0], v[1], v[2]))

out.append("\n## 五之二、PUA 与邻字合表（%d 组）\n" % len(PM.NEXT_MAP))
out.append("| 底本 | 定字 | 置信 | 依据 |")
out.append("|---|---|---|---|")
for k in PM.NEXT_MAP:
    v = PM.NEXT_MAP[k]
    out.append("| `U+%04X %s` | %s | %s | %s |" % (k[0], k[1], v[0], v[1], v[2]))

out.append("\n## 六、裸部首拆字表（%d 组）\n" % len(PM.BARE_MAP))
out.append("底本以「部首＋部件」两字符记一字，竖排占两格，须合回。\n")
out.append("| 底本 | 定字 | 置信 | 依据 |")
out.append("|---|---|---|---|")
for k in sorted(PM.BARE_MAP):
    v = PM.BARE_MAP[k]
    out.append("| `%s` | %s | %s | %s |" % (k, v[0], v[1], v[2]))

out.append("\n## 七、PUA 码位定字总表（%d 种）\n" % len(PM.PUA_MAP))
out.append("| 码位 | 默认定字 |")
out.append("|---|---|")
for cp in sorted(PM.PUA_MAP):
    out.append("| U+%04X | %s |" % (cp, PM.PUA_MAP[cp]))

out.append("\n## 八、同码异字分流规则（%d 条）\n" % len(PM.RULES))
out.append("底本 OCR 将若干不同字映射到同一 PUA 码位，须按左右邻字分流。\n")
out.append("| 码位 | 左邻 | 右邻 | 定字 | 置信 | 依据 |")
out.append("|---|---|---|---|---|---|")
for c, lp, rp, ch, conf, why in PM.RULES:
    out.append("| U+%04X | %s | %s | %s | %s | %s |"
               % (c, lp.replace("$", "").replace("^", "") or "—",
                  rp.replace("^", "").replace("$", "") or "—", ch, conf, why))

out.append("\n## 九、花括号拆字表（%d 组）\n" % len(PM.SPLIT_MAP))
out.append("| 底本 | 定字 | 依据 |")
out.append("|---|---|---|")
for k in sorted(PM.SPLIT_MAP):
    out.append("| `{%s}` | %s | — |" % (k, PM.SPLIT_MAP[k]))

open("校勘表.md", "w", encoding="utf-8").write("\n".join(out))
from collections import Counter
cc = Counter(r[7] for r in rows)
print("定字 %d 处｜阙文 %d 处｜存原貌 %d 处" % (len(rows), len(que), len(unk)))
print("分类：" + "｜".join("%s %d" % (k, v) for k, v in cc.most_common()))
print("拉丁码 %d｜双码合字 %d｜裸拆字 %d｜PUA %d｜分流规则 %d"
      % (len(PM.LAT_MAP), len(PM.PAIR_MAP), len(PM.BARE_MAP),
         len(PM.PUA_MAP), len(PM.RULES)))
