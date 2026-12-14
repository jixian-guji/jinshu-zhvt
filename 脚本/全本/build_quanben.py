# -*- coding: utf-8 -*-
"""《晋书》竖排全本生成器：130 卷分六册。

册次：
  一 帝纪（卷1–10）      二 志（卷11–30）
  三 列传一（卷31–54）   四 列传二（卷55–77）
  五 列传三（卷78–100）  六 载记（卷101–130）

体例仿《史记》zhvt-classic：卷首「卷N 部类第N 篇名」一列、书口鱼尾下
「晋书＋卷名」、卷末论赞反白题头、志书小节顶格标题、每册独立目录。

用法：
  python build_quanben.py gen          # 生成六册 tex（有 aux 则带真实目录页码）
  python build_quanben.py gen 3        # 只生成第 3 册
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from s2t import S2T                      # noqa: E402
import jie_titles                        # noqa: E402
from pua_map import map_pua              # noqa: E402

VOLS = os.path.join(HERE, "vols.json")

# ============ 一、六册配置 ============
BOOKS = [
    # (序号, 册名, 卷号列表, 文件名主干)
    (1, "帝紀", list(range(1, 11)),   "jinshu_1_diji"),
    (2, "志",   list(range(11, 31)),  "jinshu_2_zhi"),
    (3, "列傳一", list(range(31, 55)), "jinshu_3_lie1"),
    (4, "列傳二", list(range(55, 78)), "jinshu_4_lie2"),
    (5, "列傳三", list(range(78, 101)), "jinshu_5_lie3"),
    (6, "載記", list(range(101, 131)), "jinshu_6_zaiji"),
]

# ============ 二、标点与字符处理 ============
JU_OUT = "。"
DOU_OUT = "、"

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

FW = {chr(0x30 + i): chr(0xFF10 + i) for i in range(10)}
FW.update({chr(0x41 + i): chr(0xFF21 + i) for i in range(26)})
FW.update({chr(0x61 + i): chr(0xFF41 + i) for i in range(26)})

TEX_ESC = {"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}",
           "$": r"\$", "&": r"\&", "#": r"\#", "^": r"\^{}",
           "_": r"\_", "%": r"\%", "~": r"\textasciitilde{}"}

CN_DIGIT = "〇一二三四五六七八九"


def cn_num(n):
    """阿拉伯数字 → 中文数字（目录页码）。"""
    if n <= 0:
        return "〇"
    if n < 10:
        return CN_DIGIT[n]
    if n < 20:
        return "十" + (CN_DIGIT[n % 10] if n % 10 else "")
    if n < 100:
        s = CN_DIGIT[n // 10] + "十"
        return s + (CN_DIGIT[n % 10] if n % 10 else "")
    if n < 1000:
        s = CN_DIGIT[n // 100] + "百"
        r = n % 100
        if r == 0:
            return s
        if r < 10:
            return s + "〇" + CN_DIGIT[r]
        return s + cn_num(r)
    s = CN_DIGIT[n // 1000] + "千"
    r = n % 1000
    if r == 0:
        return s
    if r < 100:
        return s + "〇" + cn_num(r)
    return s + cn_num(r)


def norm_punct(s):
    out = []
    for ch in s:
        if ch in PUNCT:
            out.append(PUNCT[ch])
        elif ch in FW:
            out.append(FW[ch])
        else:
            out.append(ch)
    return "".join(out)


def clean(s):
    s = map_pua(s)
    s = norm_punct(s)
    s = s.replace("\u3000", "").replace("\t", "").strip()
    return s


def tex_escape(s):
    return "".join(TEX_ESC.get(ch, ch) for ch in s)


# 单列溢出微调：书名号连排时禁则使 ︾ 不能起列，末字会顶出框线。
# 仅在实测溢出的段落插入断点（全书一处，卷55「尤善《老》《庄》」）。
MANUAL_BREAK = [
    ("尤善︽老︾︽庄︾", "尤善\\hskip0pt ︽老︾︽庄︾"),
]


def tune_break(s):
    for a, b in MANUAL_BREAK:
        s = s.replace(a, b)
    return s


VERSE_STRIP = r"[，、；：。！？︽︾﹁﹂﹃﹄（）【】…—\s]"


def is_verse(s, ratio=0.8):
    """赞语是四言韵文还是散体。按「小句」长度判，不按「整句」长度判：

    四言赞常作「四句一韵」，整句 16 字、24 字，若按整句长度判会被误作散体；
    而真散体（卷54 陆机、卷80 王羲之）小句长短参差，长句占比过半。
    书名号等已归并的符号先剔净再计长，否则「︽鸿雁︾」占去两格误判。
    """
    body = re.sub(r"^赞曰[：:、，]?", "", s)
    cl = [x for x in re.split(r"[，、；：。！？]", body) if x.strip()]
    if not cl:
        return False
    short = sum(1 for x in cl if len(re.sub(VERSE_STRIP, "", x)) <= 5)
    return short / len(cl) >= ratio


def verse_columns(s, max_chars=20):
    """四言韵文 → 按字数切列（列容量 = 21 字，韵文 24pt 留余量取 20）。

    不能按「句数」切：晋书赞语有四言、六言、八言不等，
    八言两句即 16 字、三句 24 字便溢出列高（实测 2.39pt）。
    """
    body = re.sub(r"^赞曰[：:、，]?", "", s)
    # 先按「小句」切（。 与 、 ， 处），再贪心装箱，避免 24 字整句独占一列而溢出
    units = [x for x in re.split(r"(?<=[。，、；：])", body) if x.strip()]
    cols, cur, n = [], [], 0
    for u in units:
        k = len(re.sub(r"[，、；：！？]", "", u))
        if cur and n + k > max_chars:
            cols.append("".join(cur))
            cur, n = [], 0
        cur.append(u)
        n += k
    if cur:
        cols.append("".join(cur))
    return cols


# ============ 三、导言 ============
PREAMBLE = r"""\documentclass{zhvt-classic}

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

\title{晋书}[晋书·@@CE@@]
\author{唐·房玄龄 等　撰}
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

% 换叶防御：back frame 刚满时 \clearpage 会先跳到下一叶的 front frame 再清页，
% 留下一整叶只有书口的空白页。此处分流：已在 back 则连跳两次。
\newcommand{\znpage}{%
  \ifnum\value{thisframe}=2 \newpage\newpage \else \clearpage \fi}

\begin{document}
% 阙文方框 □ / 小节圈 ○◎ 归 CJK 字类，否则落西文字体缺字
\xeCJKDeclareCharClass{CJK}{"25A1}
\xeCJKDeclareCharClass{CJK}{"25CB}
\xeCJKDeclareCharClass{CJK}{"25CE}

\ExplSyntaxOn
% 卷标题：书口卷名 → chapter 框；正文卷名 → 卷首一列；同时写页码锚点
\NewDocumentCommand { \juanj } { mmm } {
	\clearpage
	\tl_set:Nn \l__zhvt_chapter_title_tl { #1 }
	\skip_horizontal:n { \l__zhvt_font_size_dim * 4 }
	#2 \label { jp:#3 }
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
	% 正文页码：缩至 16pt 并照章题 vbox 锁列位，避免多字页码超长／横向偏移
	\setdynamiccontents * { page~number }
	{ \color{sealbrown} \vbox { \vskip 9.2pt \hbox to \l__zhvt_shukou_chapter_title_height_dim
		{ \hfil \fontsize{16pt}{16pt}\selectfont \zhnum { page } \hfil } } }
}
\__zhvt_set_shukou_content:
\ExplSyntaxOff

\maketitle
"""


# ============ 四、单卷排版 ============
def emit_vol(v, collect=None):
    """生成一卷的 tex 片段；collect 非 None 时同步收集排版文本（供验收比对）。"""
    no = v["no"]
    # 卷名一律过 map_pua：底本卷题亦含 PUA（如卷111「慕容E449」＝慕容暐），
    # 书口章题逐页重排，漏映射会按页数放大成批量 Missing character。
    short = map_pua(v["short"])
    juanstr = v["juanstr"]
    bu = v["bu"]
    title = map_pua(v["title"])
    paras = v["paras"]
    jie = jie_titles.JIE.get(no, {})
    small = no in jie_titles.SMALL_JIE

    out = []
    out.append("\n%%%% ========== 卷%d %s·%s ==========\n" % (no, bu, short))
    out.append("\\juanj{%s}{%s~%s　%s}{%d}\n" % (short, juanstr, title, short, no))

    body = []
    for i, p in enumerate(paras):
        # —— 小节标题（按段号精确锁定）
        if i in jie:
            body.append(("jie", jie[i], small))
            continue
        p = clean(p)
        if not p:
            continue
        # 底本偶有「○标题」与正文连排，切出标题
        m0 = re.match(r"^[○◎]([^，。、；：]{2,8})", p)
        if m0 and no in jie_titles.JIE:
            body.append(("jie", m0.group(1), small))
            p = p[m0.end():].strip()
            if not p:
                continue
        # —— 论赞
        # 「制曰」须在卷末（末三段内）方为论赞；礼志中段所引制书是诏令正文，不是论
        m = re.match(r"^(史臣曰|赞曰|制曰)[：:]?", p)
        if m and not (m.group(1) == "制曰" and i < len(paras) - 3):
            kw = m.group(1)
            if kw == "赞曰" and is_verse(p):
                body.append(("verse", p, None))
            else:
                body.append(("lun", p, None))
            continue
        body.append(("para", p, None))

    for k, (kind, txt, flag) in enumerate(body):
        first = (k == 0)   # 卷首第一段不再另起一叶（\juanj 已 clearpage）
        if collect is not None:
            if kind == "jie":
                collect.append("○" + txt)
            elif kind == "verse":
                collect.append("赞曰")
                collect.append(re.sub(r"^赞曰[：:、，]?", "", txt))
            elif kind == "lun":
                kw = re.match(r"^(史臣曰|赞曰|制曰)", txt).group(1)
                collect.append(kw)
                collect.append(re.sub(r"^(?:史臣曰|赞曰|制曰)[：:、，]?", "", txt).strip())
            else:
                collect.append(txt)
        if kind == "jie":
            size = 28 if flag else 30
            out.append("{\\fontsize{%d}{41}\\selectfont ○%s}\\par\n"
                       % (size, tex_escape(txt)))
        elif kind == "verse":
            cols = verse_columns(txt)
            half = (23 * 2 + 37) / 2
            if not first:
                out.append("\\znpage\n")
            out.append("\\shuzanheadw{%.1f}{赞曰}\\linebreak\n" % half)
            out.append("{\\shuzanbody\\fontsize{24}{41}\\selectfont\n")
            for c in cols:
                out.append("\\hbox to \\hsize{\\hfil %s\\hfil}\\linebreak\n" % tex_escape(c))
            out.append("%\n\\par}\n")
        elif kind == "lun":
            kw = re.match(r"^(史臣曰|赞曰|制曰)", txt).group(1)
            half = (23 * len(kw) + 37) / 2
            body_txt = re.sub(r"^(?:史臣曰|赞曰|制曰)[：:、，]?", "", txt).strip()
            if not first:
                out.append("\\znpage\n")
            out.append("\\shuzanheadw{%.1f}{%s}\\linebreak\n" % (half, kw))
            out.append("\\hspace*{2em}%s\\par\n" % tune_break(tex_escape(body_txt)))
        else:
            out.append("\\hspace*{2em}%s\\\\\n" % tune_break(tex_escape(txt)))

    # 卷末段改 \par（以 \\ 收尾会在满页时把空行顶成空白页）
    for i in range(len(out) - 1, -1, -1):
        if out[i].startswith("\\hspace*{2em}") and out[i].endswith("\\\\\n"):
            out[i] = out[i][:-3] + "\\par\n"
            break
    return "".join(out)


# ============ 五、目录 ============
def read_labels(aux):
    """从 .aux 读 \newlabel{jp:N} 的页码。"""
    if not os.path.exists(aux):
        return {}
    s = open(aux, encoding="utf-8", errors="replace").read()
    out = {}
    for m in re.finditer(r"\\newlabel\{jp:(\d+)\}\{\{([^}]*)\}\{([^}]*)\}", s):
        try:
            out[int(m.group(1))] = int(m.group(3))
        except ValueError:
            pass
    return out


def emit_mulu(vols, labels, book_name):
    """册内目录：一条一卷，竖排一列；页码取锚点。

    卷次按册内最宽补全角空格，页码左补空格到 5 字位，
    使各条页码下端对齐（竖排目录的右对齐等价形式）。
    """
    # 卷名一律过 map_pua（与 emit_vol 一致），PUA 单码换单字，长度不变
    vols = [dict(v, short=map_pua(v["short"]), title=map_pua(v["title"]),
                 juanstr=map_pua(v["juanstr"])) for v in vols]
    jw = max(len(v["juanstr"]) for v in vols)
    pw = 5
    out = []
    out.append("\\clearpage\n")
    out.append("\\setcounter{page}{1}\n")
    out.append("\\ExplSyntaxOn\n")
    out.append("\\setdynamiccontents * { chapter } {\n")
    out.append("  \\color{sealbrown}\\vbox{\\vskip 8.2pt\\hbox to \\l__zhvt_shukou_chapter_title_height_dim\n")
    out.append("    {\\hfil\\fontsize{18pt}{18pt}\\selectfont \\l__zhvt_title_str \\quad 目錄\\hfil}}\n")
    out.append("}\n")
    out.append("\\setdynamiccontents * { page~number } {\n")
    out.append("  \\color{sealbrown}\\vbox{\\vskip 9.2pt\\hbox to \\l__zhvt_shukou_chapter_title_height_dim\n")
    out.append("    {\\hfil\\fontsize{16pt}{16pt}\\selectfont 目\\zhnum{page}\\hfil}}\n")
    out.append("}\n")
    out.append("\\ExplSyntaxOff\n")
    # 首列：冊名目录
    out.append("\\par \\hspace{3.5em}晉書%s目錄\n" % book_name)
    for v in vols:
        no = v["no"]
        pg = labels.get(no)
        pgs = cn_num(pg) if pg else "□"
        jpad = "　" * (jw - len(v["juanstr"]))
        npad = "　" * max(0, 4 - len(v["short"]))
        ppad = "　" * max(0, pw - len(pgs))
        out.append("\\par \\hspace{3.5em}%s%s　%s%s\\hspace{1em}%s%s\n"
                   % (v["juanstr"], jpad, v["short"], npad, ppad, pgs))
    out.append("\\clearpage\n")
    out.append("\\setcounter{page}{1}\n")          # 正文自「一」起
    out.append("\\ExplSyntaxOn\n")
    out.append("\\__zhvt_set_shukou_content:\n")
    out.append("\\ExplSyntaxOff\n")
    return "".join(out)


# ============ 六、单册组装 ============
def build_book(book, vols_all):
    idx, cname, rng, stem = book
    vols = [v for v in vols_all if v["no"] in rng]
    vols.sort(key=lambda v: v["no"])
    aux = os.path.join(HERE, stem + ".aux")
    labels = read_labels(aux)

    pre = PREAMBLE.replace("@@CE@@", cname)
    parts = [pre]
    if labels:
        parts.append(emit_mulu(vols, labels, cname))
    else:
        parts.append("\\clearpage\n\\setcounter{page}{1}\n")
    expect = []
    for v in vols:
        expect.append(map_pua(v["juanstr"]) + "~" + map_pua(v["title"]) + "　"
                      + map_pua(v["short"]))   # 卷首卷名（与 tex 同过 map_pua）
        parts.append(emit_vol(v, expect))
    parts.append("\n\\end{document}\n")
    tex = "".join(parts)

    path = os.path.join(HERE, stem + ".tex")
    open(path, "w", encoding="utf-8").write(tex)
    json.dump(expect, open(os.path.join(HERE, stem + ".expect.json"), "w",
                           encoding="utf-8"), ensure_ascii=False)

    han = sum(len(re.findall(r"[\u4e00-\u9fff]", "".join(v["paras"]))) for v in vols)
    return path, len(vols), han, len(labels)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "gen"
    only = int(sys.argv[2]) if len(sys.argv) > 2 else None
    vols = json.load(open(VOLS, encoding="utf-8"))

    if mode != "gen":
        print("用法: python build_quanben.py gen [册号]")
        return

    total_v = total_h = 0
    for book in BOOKS:
        if only and book[0] != only:
            continue
        path, nv, han, nl = build_book(book, vols)
        total_v += nv
        total_h += han
        flag = "目录 %d 条" % nl if nl else "无 aux（首轮，目录待第二轮）"
        print("册%d %-4s %2d 卷 %7d 字  %-28s  %s"
              % (book[0], book[1], nv, han, os.path.basename(path), flag))
    if not only:
        print("合计 %d 卷 %d 字" % (total_v, total_h))


if __name__ == "__main__":
    main()
