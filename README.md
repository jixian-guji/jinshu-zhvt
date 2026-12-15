# 晋书 · 竖排古籍排版工程

> 本仓库属 **[集贤古籍工程](https://github.com/jixian-guji)**（`jixian-guji` 组织）的成员工程之一。
> 参与排版 / 验收 / 提交规范见 [CONTRIBUTING.md](CONTRIBUTING.md) 与 [工程总览](README.md)。

用 XeLaTeX + `xeCJK` + `flowfram` 排版的《晋书》竖排本（**130卷**）。成品为筒子页（双半叶）装帧风格：竖排右起、棕色版框与书口、书名章题合并于鱼尾下、钤印、句读圆圈。

## 成品（均在 `成品/`）

| `成品/晋书.pdf` | 成品 PDF |

共 1 个成品 PDF，约 3236页。PDF 已内嵌字体，可直接阅读。

## 目录结构

```
模板/      zhvt-classic.cls + yshs.png（版式模板与钤印）
tex/      6 个 LaTeX 源文件（合订母本 + 分篇）
脚本/      底本→tex→编译→装配→目录→验收全流程脚本
成品/      合订 PDF + 封面总目录 PDF
```

## 字体依赖（重编时需要）

均在 `模板/zhvt-classic.cls` 中设置，路径为本机安装位置：

| 用途 | 字体 | 获取 |
|---|---|---|
| 正文 | 源明体 GenRyuMin2TW | 开源字体，可自行下载安装 |
| 题注/夹注 | 仿宋 `simfang.ttf` | Windows 系统字体 |

> 若他机路径不同，需修改 cls 中的 `FontSpec` 路径或改用系统字体名调用。

## 重编方法

```bash
xelatex -cnf-line=pool_size=12000000 -interaction=nonstopmode -halt-on-error <篇名>.tex
# 两遍编译使 aux 稳定；目录册需从成品书口回查页码后生成
```

`pool_size=12000000` 不可省——本工程 TikZ 记录量大，默认池会溢出。目录页码必须从成品 PDF 书口回查，不能依赖 flowfram 中偏早展开的 `\zhnum{page}`。详见 `脚本/` 下各脚本。

## 底本与版权

- 《晋书》原文为公有领域；仓库 `.tex` 中所录文字系以公版原文为底、由本项目独立整理句读，未复制任何现代点校出版物的文本与标点。
- 本项目的句读、排版源码与成品 PDF 以 CC BY-NC-SA 4.0 授权发布，详见根目录 [LICENSE](LICENSE)。
- `模板/zhvt-classic.cls` 版权归原作者所有，按其自有声明授权。
