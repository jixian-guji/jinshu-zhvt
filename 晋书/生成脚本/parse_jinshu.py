# -*- coding: utf-8 -*-
r"""《晋书》底本解析器
底本：C:/git/daizhigev20/史藏/正史/晋书.txt（四库本系统，带全角标点，单层白文无注）

结构（130 卷，全卷一致）：
  部类行   帝纪第一 / 志第一 / 列传第一 / 载记第一
  篇题区   7 个全角空格缩进，纯人名或主题（可跨 1–2 行，不含句读标点）
  正文段   2 个全角空格缩进，含全角标点

切分策略：部类行为锚点；部类行之后、第一个含句读标点的行之前的所有非空行 = 篇题区。
（正文段必含 ，。：；？！ 之一；篇题为人名/主题列表，只可能出现 （））
"""
import re
import json
import os
import sys

W = os.path.dirname(os.path.abspath(__file__))
os.chdir(W)

SRC = "C:/git/daizhigev20/史藏/正史/晋书.txt"

# 部类行：帝纪第一 / 志第一 / 列传第一 / 载记第一（全角数字序数）
RE_JUAN = re.compile(r"^(帝紀|帝纪|志|列傳|列传|載記|载记)第([一二三四五六七八九十百]+)$")
# 正文段的判据：含句读标点
RE_PUNCT = re.compile(r"[，。：；？！]")
# 部类归一
BU = {"帝紀": "帝纪", "帝纪": "帝纪", "志": "志",
      "列傳": "列传", "列传": "列传", "載記": "载记", "载记": "载记"}

CN = {"〇": 0, "零": 0, "一": 1, "二": 2, "三": 3, "四": 4,
      "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def cn2int(s):
    """中文数字 → int：支持 一/十/十一/二十/七十三/九十九/一百/一百零一/一百一十/一百三十"""
    total = 0          # 已累加的百位以上
    num = 0            # 当前待并入的个位
    for ch in s:
        if ch in CN:
            num = CN[ch]
        elif ch == "十":
            total += (num if num else 1) * 10
            num = 0
        elif ch == "百":
            total += (num if num else 1) * 100
            num = 0
    return total + num


def parse():
    lines = open(SRC, encoding="utf-8-sig").read().splitlines()
    # ① 卷首目录：卷一到卷一百三十共 130 行，形如「卷一百一 载记第一」
    #    卷次写法以此为准（底本作「一百一」而非「一百零一」），不自行换算
    toc = []
    for l in lines[:200]:
        t = l.strip()
        m = re.match(r"^(卷[一二三四五六七八九十百]+)\s+(.+)$", t)
        if m and RE_JUAN.match(m.group(2)):
            toc.append((m.group(1), m.group(2)))
    # ② 跳过卷首目录区：直到出现书名行「晋  书」
    start = 0
    for i, l in enumerate(lines):
        if re.match(r"^晋\s+书\s*$", l.strip()):
            start = i + 1
            break
    # ② 找全部部类行
    marks = []
    for i in range(start, len(lines)):
        t = lines[i].strip()
        m = RE_JUAN.match(t)
        if m:
            marks.append((i, BU[m.group(1)], m.group(2), t))
    # ③ 逐卷切分
    vols = []
    for k, (li, bu, ordn, raw) in enumerate(marks):
        end = marks[k + 1][0] if k + 1 < len(marks) else len(lines)
        seg = lines[li + 1:end]
        # 篇题区：部类行后，第一个含句读标点的行之前
        head_parts, body_from = [], 0
        for j, l in enumerate(seg):
            t = l.strip()
            if not t:
                continue
            if RE_PUNCT.search(t):
                body_from = j
                break
            head_parts.append(t)
            body_from = j + 1
        paras = [l.strip() for l in seg[body_from:] if l.strip()]
        head = "".join(head_parts)
        # 书口短名：篇题在第一个 ○ / 全角空格 / （ 之前的主名
        #   「列女○羊耽妻辛氏…」→ 列女；「宗室　安平献王孚（…」→ 宗室
        #   「天文上（天体　仪象…」→ 天文上；「宣帝」→ 宣帝
        short = re.split(r"[○\u3000（]", head, 1)[0].strip()
        vols.append({
            "bu": bu,                    # 部类
            "ord": ordn,                 # 部类内序数（原文）
            "ordn": cn2int(ordn),        # 部类内序数（数字）
            "title": raw,                # 部类行原文，如「帝纪第一」
            "head": head,                # 篇题（合并跨行，全文）
            "short": short,              # 书口短名
            "paras": paras,
        })
    # 卷次换算：帝纪 1–10 / 志 11–30 / 列传 31–100 / 载记 101–130
    OFF = {"帝纪": 0, "志": 10, "列传": 30, "载记": 100}
    for v in vols:
        v["no"] = OFF[v["bu"]] + v["ordn"]
    # 卷次字串取自卷首目录（按卷次顺序一一对应）
    if len(toc) == len(vols):
        for v, (juanstr, ttl) in zip(sorted(vols, key=lambda x: x["no"]), toc):
            v["juanstr"] = juanstr
            assert v["title"] == ttl, (v["no"], v["title"], ttl)
    else:
        print("⚠ 目录行数 %d 与卷数 %d 不符，卷次字串回退" % (len(toc), len(vols)))
        for v in vols:
            v["juanstr"] = "卷" + v["ord"]
    return vols


if __name__ == "__main__":
    vols = parse()
    print("卷数", len(vols))
    from collections import Counter
    print("部类分布", dict(Counter(v["bu"] for v in vols)))
    # 校验卷次连续 1..130
    nos = [v["no"] for v in vols]
    print("卷次范围", min(nos), "-", max(nos), "| 连续:", nos == list(range(1, 131)))
    # 校验每卷篇题非空、正文非空
    bad = [v for v in vols if not v["head"] or not v["paras"]]
    print("篇题或正文为空:", len(bad), [ (v["no"],v["title"]) for v in bad[:5] ])
    # 篇题长度分布（过长者可能吞了正文）
    L = [(len(v["head"]), v["no"], v["head"][:30]) for v in vols]
    L.sort(reverse=True)
    print("最长篇题 top5:", L[:5])
    # 字数
    han = sum(len(re.findall(r"[\u4e00-\u9fff]", "".join(v["paras"]))) for v in vols)
    print("正文汉字", han)
    json.dump(vols, open("vols.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("已写 vols.json")
