# -*- coding: utf-8 -*-
"""《晋书》竖排样张生成器：五卷覆盖四类体例。

卷 1 帝纪·宣帝（散体论赞「制曰」）
卷 2 帝纪·景帝（四言韵文「赞曰」）
卷 11 志·天文上（表格式罗列 + ○ 小节标记）
卷 31 列传·后妃上（OCR 占位、PUA 密集、多人合传）
卷 101 载记·刘元海（载记体、附传）

体例仿《史记》zhvt-classic：经文大字、篇首「卷N 部类第N 篇名」一列、
书口鱼尾下「晋书＋篇名」、卷末论赞反白题头。
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
VOLS = os.path.join(HERE, "vols.json")

# ============ 一、PUA 定字表（样张涉及 8 处） ============
# 键为 PUA 码位；值为 (定字, 依据, 置信)
PUA_MAP = {
    0xE583: ("䏰", "地名朐䏰（巴郡属县），《华阳国志》作朐忍，形近", "中"),
    0xE3AB: ("樽", "《隋书·天文志》同文作「天樽，主盛饘粥」", "高"),
    0xE519: ("壸", "《宋会要辑稿》《宋大诏令集》有「天壸」指后宫；类书讹作「防」不可通", "中高"),
    0xE4B8: ("姒", "「娣姒」成语，四源旁证", "高"),
    0xE345: ("踖", "《通志》《资治通鉴纲目》《古今储贰金鉴》《通鉴总类》四源皆作「踧踖」", "高"),
    0xE4BF: ("□", "底本二字不可识；《旧晋书九家辑本》此处即缺文（校注「当作●」），《太平御览》作「陈午」", "阙文"),
    0xE7B2: ("□", "同上", "阙文"),
}

# OCR 编码占位（[A155] 之类）定字表
OCR_MAP = {
    "A155": ("衜", "《通志》《史传三编》皆作「父衟上党太守」；衜/衟为「道」异体，通行本作衜", "高"),
    "A148": ("嫕", "「婉嫕」成语，《明实录》等多见，文义为婉顺有德", "高"),
}

# 志书小节标记（底本以 ○ / ◎ 领起，标题与正文间无分隔符，须手工切分）
# 天文上：◎仪象 / ◎天文经星 / ◎中宫 / ◎二十八舍 / ○十二次度数
JIE_TITLES = {
    11: [("○", "十二次度数"), ("◎", "仪象"), ("◎", "天文经星"),
         ("◎", "中宫"), ("◎", "二十八舍")],
}

# ============ 二、标点转换 ============
# 句读系统：句圈「。」＝句末，读点「、」＝句中停顿。
# cls 只对 。与 、 做了 active 映射（TikZ 绘制、位置有保证），
# 其余标点一律归并到这两种，避免竖排位置失准。
JU_OUT = "。"     # 句圈
DOU_OUT = "、"    # 读点

PUNCT = {
    "，": DOU_OUT, "；": DOU_OUT, "：": DOU_OUT,
    "！": JU_OUT, "？": JU_OUT,
    "“": "﹁", "”": "﹂",
    "‘": "﹃", "’": "﹄",
    "《": "︽", "》": "︾",
    "（": "︵", "）": "︶",
    "【": "︻", "】": "︼",
    "…": "︙", "—": "︱",
}

# 全角数字/字母（底本 志 中有零散半角，竖排须直立等宽）
FW = {chr(0x30 + i): chr(0xFF10 + i) for i in range(10)}
FW.update({chr(0x41 + i): chr(0xFF21 + i) for i in range(26)})
FW.update({chr(0x61 + i): chr(0xFF41 + i) for i in range(26)})

# TeX 特殊字符
TEX_ESC = {"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}",
           "$": r"\$", "&": r"\&", "#": r"\#", "^": r"\^{}",
           "_": r"\_", "%": r"\%", "~": r"\textasciitilde{}"}


def map_pua(s):
    """PUA 与 OCR 占位定字。"""
    out = []
    for ch in s:
        o = ord(ch)
        if 0xE000 <= o <= 0xF8FF:
            rep = PUA_MAP.get(o, ("□", "未定", "待核"))
            out.append(rep[0])
        else:
            out.append(ch)
    s = "".join(out)
    # [A155] 形态的 OCR 占位
    def _ocr(m):
        key = m.group(1)
        return OCR_MAP.get(key, ("□", "未定", "待核"))[0]
    s = re.sub(r"\[([A-Z]\d{3,4})\]", _ocr, s)
    # 残留方括号（如 [B231]）一律转阙文框
    s = re.sub(r"\[[^\]]{0,12}\]", "□", s)
    # 拆字记号 {乂心} → 阙文框（形不可组，见校勘表）
    s = re.sub(r"\{[^}]{1,4}\}", "□", s)
    return s


def norm_punct(s):
    """标点归并 + 全角化。"""
    out = []
    for ch in s:
        if ch in PUNCT:
            out.append(PUNCT[ch])
        elif ch in FW:
            out.append(FW[ch])
        elif ch == "○":
            out.append("○")          # 小节标记，另行处理
        else:
            out.append(ch)
    return "".join(out)


def clean(s):
    """PUA → 标点 → 去空白。"""
    s = map_pua(s)
    s = norm_punct(s)
    s = s.replace("\u3000", "").replace("\t", "").strip()
    return s


def tex_escape(s):
    out = []
    for ch in s:
        out.append(TEX_ESC.get(ch, ch))
    return "".join(out)


def is_verse(s, ratio=0.7):
    """判断是否四言韵文：按句号切分后，4 字句占比 ≥ ratio。"""
    body = re.sub(r"^赞曰[：:]?", "", s)
    segs = [x for x in re.split(r"[。！？]", body) if x.strip()]
    if not segs:
        return False
    four = sum(1 for x in segs if len(re.sub(r"[，、；：]", "", x)) <= 8)
    return four / len(segs) >= ratio


def verse_columns(s, per_col=2):
    """四言韵文 → 每列 per_col 个句号段（=4 句），返回列列表。"""
    body = re.sub(r"^赞曰[：:]?", "", s)
    segs = [x.strip() for x in re.split(r"(?<=。)", body) if x.strip()]
    cols = []
    for i in range(0, len(segs), per_col):
        cols.append("".join(segs[i:i + per_col]))
    return cols


# ============ 三、TeX 模板 ============
PREAMBLE = r"""\documentclass{zhvt-classic}

% 版框、界栏、书口与钤印同《史记》定稿口径
\usepackage{xcolor}
\usepackage{tikz}
\definecolor{sealbrown}{HTML}{874434}
\ExplSyntaxOn
\color_set:nnn { sealbrown } { HTML } { 874434 }
\ExplSyntaxOff

\zhvtset{
  grid color       = sealbrown,
  main font        = GenRyuMin2TW-SB,
  main font path   = C:/Users/Administrator/texmf/fonts/opentype/public/GenRyuMin2TW/,
  jiazhu font      = GenRyuMin2TW-M,
  jiazhu font path = C:/Users/Administrator/texmf/fonts/opentype/public/GenRyuMin2TW/,
  shukou page number chars = 5,
  shukou title chars = 4,
}

\title{晋书}
\author{唐·房玄龄 等}
\maker{闲叟漫记·重製}

\ExplSyntaxOn
\AtBeginDocument{
  \dim_set:Nn \l__zhvt_shukou_chapter_title_start_dim
    { \l__zhvt_shukou_title_height_dim + \l__zhvt_font_size_dim * 2 }
  \dim_set:Nn \l__zhvt_shukou_page_number_start_dim
    { \l__zhvt_shukou_chapter_title_start_dim + \l__zhvt_shukou_chapter_title_height_dim }
}
\ExplSyntaxOff

% 论赞题头：黑体竖排 + 圆角棕框反白，框宽随字数（半宽 = (23n+37)/2 pt）
\newCJKfontfamily{\shuzanfont}[Path=C:/Windows/Fonts/,RawFeature={vertical:+vert}]{simhei.ttf}
\newCJKfontfamily{\shuzanbody}[Path=C:/Windows/Fonts/,RawFeature={vertical:+vert}]{simfang.ttf}
\newcommand{\shuzanheadw}[2]{%
  \begin{tikzpicture}[baseline={(0,2)}]
    \fill[sealbrown, rounded corners=6pt]
      (-#1pt,-15pt) rectangle (#1pt,15pt);
    \node[text=white, inner sep=0pt, anchor=center] at (0pt,8.2pt)
      {\shuzanfont\fontsize{23}{23}\selectfont #2};
  \end{tikzpicture}%
}

\begin{document}
% 阙文方框 □ 归 CJK 字类，否则落西文字体缺字
\xeCJKDeclareCharClass{CJK}{"25A1}
\xeCJKDeclareCharClass{CJK}{"25CB}
\xeCJKDeclareCharClass{CJK}{"25CE}

\ExplSyntaxOn
% 卷标题：书口篇名 → chapter 框；正文卷名 → 卷首一列
% 与《史记》\juan 同构，但目录补宽按晋书最长卷名（13 字）取 14，
% 且不用 \int_step_inline:nn 的负数分支（卷名超过 7 字时会退化）。
\NewDocumentCommand { \juanj } { mm } {
	\clearpage
	\tl_set:Nn \l__zhvt_chapter_title_tl { #1 }
	\tl_set:Nn \l_tmpa_tl { #2 }
	\tl_set_eq:NN \l_tmpc_tl \l_tmpa_tl
	\int_compare:nNnT { \str_count:n { #2 } } < { 14 }
	  {
	    \int_step_inline:nn { 14 - \str_count:n { #2 } }
	      { \tl_put_right:Nn \l_tmpc_tl { 　 } }
	  }
	\tl_set:Nx \l_tmpb_tl { \zhnum { page } }
	\tl_put_left:Nn \l_tmpb_tl { \hspace { 4em } }
	\tl_put_left:Nn \l_tmpb_tl { \l_tmpc_tl }
	\tl_put_left:Nn \l_tmpb_tl { \par \hspace { 3.5em } }
	\addtocontents { toc } { \l_tmpb_tl }
	\skip_horizontal:n { \l__zhvt_font_size_dim * 4 }
	\l_tmpa_tl
	\par
	\thispagestyle { empty }
}
\cs_set_protected:Npn \__zhvt_set_shukou_content: {
	\setstaticcontents * { title } {
		\vbox_to_ht:nn { \l__zhvt_baseline_skip_dim } {
			\vskip 14.2pt
			\hbox_to_wd:nn { \l__zhvt_shukou_title_height_dim } {
				\hfil
				\rotatebox [ origin = c ] { 90 } { \includegraphics [ width = 7mm , height = 33.8mm ] { yshs.png } }
				\hfil
			}
		}
	}
	\setdynamiccontents * { chapter }
	{ \color{sealbrown} \vbox { \vskip 8.2pt \hbox to \l__zhvt_shukou_chapter_title_height_dim
		{ \hfil \fontsize{18pt}{18pt}\selectfont \l__zhvt_title_str \quad \l__zhvt_chapter_title_tl \hfil } } }
	\setdynamiccontents * { page~number } { \color{sealbrown} \quad \zhnum { page } }
}
\__zhvt_set_shukou_content:
\ExplSyntaxOff

\maketitle
"""


def emit_vol(v):
    """生成一卷的 tex 片段。"""
    no = v["no"]
    bu = v["bu"]
    short = v["short"]
    juanstr = v["juanstr"]                    # 卷一 / 卷十一 / 卷一百一
    title = v["title"]                        # 帝纪第一
    paras = v["paras"]

    out = []
    out.append("\n%%%% ==================== 卷%d %s·%s ====================\n" % (no, bu, short))
    out.append("\\juanj{%s}{%s~%s　%s}\n" % (short, juanstr, title, short))

    body = []            # 已生成的正文行
    zan_head = None      # 论赞题头
    jie_titles = JIE_TITLES.get(no, [])

    for p in paras:
        p = clean(p)
        if not p:
            continue
        # —— 志书小节：手工标题切分，标题单独成段
        for mark, jt in jie_titles:
            key = mark + jt
            if key in p:
                pre, _, rest = p.partition(key)
                if pre.strip():
                    body.append(("para", pre.strip()))
                body.append(("jie", jt))
                p = rest.strip()
                if not p:
                    break
        if not p:
            continue

        # —— 论赞
        m = re.match(r"^(史臣曰|赞曰|制曰)[：:]?", p)
        if m:
            kw = m.group(1)
            if kw == "赞曰" and is_verse(p):
                body.append(("verse", p))
            else:
                body.append(("lun", p))
            continue
        body.append(("para", p))

    # —— 输出
    for kind, txt in body:
        if kind == "jie":
            # 小节标题顶格（不缩进，与正文段首缩进形成层级），另起一列但不另起一页
            out.append("{\\fontsize{30}{41}\\selectfont ○%s}\\par\n" % tex_escape(txt))
        elif kind == "verse":
            cols = verse_columns(txt)
            half = (23 * 2 + 37) / 2
            out.append("\\clearpage\n")
            out.append("\\shuzanheadw{%.1f}{赞曰}\\linebreak\n" % half)
            out.append("{\\shuzanbody\\fontsize{24}{41}\\selectfont\n")
            for c in cols:
                out.append("\\hbox to \\hsize{\\hfil %s\\hfil}\\linebreak\n" % tex_escape(c))
            out.append("%\n\\par}\n")
        elif kind == "lun":
            kw = re.match(r"^(史臣曰|赞曰|制曰)", txt).group(1)
            half = (23 * len(kw) + 37) / 2
            # 题头已承担「史臣曰／制曰」的标记作用，正文剥掉前缀免得重复
            body_txt = re.sub(r"^(?:史臣曰|赞曰|制曰)[：:]?", "", txt).strip()
            out.append("\\clearpage\n")
            out.append("\\shuzanheadw{%.1f}{%s}\\linebreak\n" % (half, kw))
            out.append("\\hspace*{2em}%s\\par\n" % tex_escape(body_txt))
        else:
            out.append("\\hspace*{2em}%s\\\\\n" % tex_escape(txt))

    # 末段改 \par（篇末以 \\ 收尾会在满页时把空行顶成空白页）
    for i in range(len(out) - 1, -1, -1):
        if out[i].startswith("\\hspace*{2em}") and out[i].endswith("\\\\\n"):
            out[i] = out[i][:-3] + "\\par\n"
            break
    return "".join(out)


def main():
    vols = json.load(open(VOLS, encoding="utf-8"))
    want = [int(x) for x in sys.argv[1:]] or [1, 2, 11, 31, 101]
    picked = [v for v in vols if v["no"] in want]
    picked.sort(key=lambda v: want.index(v["no"]))

    pieces = []
    for v in picked:
        pieces.append(emit_vol(v))

    tex = PREAMBLE + "".join(pieces) + "\n\\end{document}\n"
    path = os.path.join(HERE, "jinshu_sample.tex")
    open(path, "w", encoding="utf-8").write(tex)

    han = sum(len(re.findall(r"[\u4e00-\u9fff]", "".join(v["paras"]))) for v in picked)
    print("已生成 %s" % path)
    print("卷数 %d：%s" % (len(picked), "、".join("卷%d %s" % (v["no"], v["short"]) for v in picked)))
    print("汉字 %d，tex %.1f KB" % (han, len(tex.encode("utf-8")) / 1024))


if __name__ == "__main__":
    main()
