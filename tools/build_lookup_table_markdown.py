#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 用户手册-拆字查询表.md（仓库根目录，纯查询表；给人查阅）。

何时用：块表/字表/块体系清单改动后由 rebuild_all_outputs_and_show_git_diff.py 自动调用（也可单独运行），
重新生成仓库根目录的 用户手册-拆字查询表.md；只读块表/字表/块体系清单与生成器实际拆解统计，只写这一份 Markdown。

数据来源：
- docs/09-块体系/块表.tsv（真源）+ 补充块表.tsv（展示层补充块行，字段同块表；现为空，夬 已并入块表）
- docs/09-块体系/双码清单.tsv（双码区：字形 / 本音 / 本音键 / 双码方式 / 双码根 / 双码键 / 理由）
- 块表.tsv 的 双码方式 / 首双码根 / 尾双码根 列（字形的简化/近似根）
- docs/09-块体系/生僻例外清单.tsv（块名是二级及以下但算常见的例外）
- docs/09-块体系/例字对照.tsv（0 次字形的例字）
- docs/09-块体系/单字补码清单.tsv（单字双码区：按字补的第二套拆法，字级真源）
- 生成器实拆统计（用字数 / 例字）

版式（从上到下，前五区块名不重复，前区出现过的块名后区不再取）：
1. 笔画区：七类笔画按固定顺序 横 → 竖 → 撇 → 捺 → 折 → 钩 → 点；〢 并入「竖」行。
2. 双码区：字形在 双码清单.tsv 里的块（有自己本音、又做了简化 / 近似）：本音一套码 + 双码根一套码。
3. 生僻区：块名在 8105 里是二级及以下（或不在 8105）、且不在生僻例外清单里的块；块名本身那一行 归类=生僻块 的一级字（现 巳）也进本区。
4. 变形区：行里只要有变形字形（DEFORM_GLYPHS：变形写法、部首异形、方向框），整行进本区。
5. 常见区：剩下的；第一列有多个字形的行全部展示，单字形行按次数取前 TOP_SINGLE 个。
6. 单字双码区：按字列 单字补码清单.tsv 里的字（默认一套 + 只给该字补的第二套拆法）。按字成行，不参与前五区块名分区；同一个字本身是块时，前五区也会出现。
（列：字块 | 块名 | 块音 | 键 | 次数 | 例字；变形区、常见区多一列「取键说明」（变形区只写变形字形）；双码区、单字双码区列见区内。）

- 字块：一行一个块名，第一列列该块名下全部字形（含 0 次字形）；变形字形后紧跟「（变形）」。
- 次数：该行全部字形用字数之和。用字数＝8105 字首选拆解提示里该字形作为首块或尾块出现的字数（同字只算一次；不算它自己；中间块不计；不分级）。
- 例字：按第一列字块顺序一一对应，每个字形一个例字（一对一）；0 次字形查 例字对照.tsv。
- 双码区：键写作 本音键/双码键（两套码都收）；两套键相同（冘 Y/Y）编码去重只出一套码。
- 从此不再设「意思」列；说明只剩变形区「取键说明」一列，写成 `字形→为什么`，只写变形字形。
- 没数据的格子一律留空，不填「—」。
- 表头单独一行加粗写明键位基准（小鹤双拼，特殊声母键位 V=ZH、I=CH、U=SH）。
- 排序：前五区 次数 多→少 → 键 A→Z → 块音 → 字形码点；单字双码区按本音拼音 → 补码 → 字。
"""
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
import sys

from pypinyin import lazy_pinyin

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_code_table_and_decomposition_hints as B  # 两本真源读取 + 实际用块统计都走生成器

DIR09 = ROOT / "docs" / "09-块体系"
EXTRA_BLOCK_TSV = DIR09 / "补充块表.tsv"
SHUANGMA_TSV = DIR09 / "双码清单.tsv"
PIBIAN_EXCEPT_TSV = DIR09 / "生僻例外清单.tsv"
LIZI_TSV = DIR09 / "例字对照.tsv"
CHAR_EXTRA_TSV = DIR09 / "单字补码清单.tsv"

DASH = "—"
TOP_SINGLE = 30   # 常见区：单字形行按次数展示前多少个

# 变形字形（标「（变形）」并整行进变形区）：字形一眼看得出是块名那个字的变形写法 /
# 偏旁形变（如 艸 草、⺜ 日、灬 火、朩 木、𠂉 人、夬 央），以及方向框（凵 冂 ⺆ 匚 彐 ⺕ 㐄，
# 没自己读音、按开口方向取键）；卅 龷 也是草字头的变形写法。
# 不算变形：一眼认得的通行偏旁（病字头 疒、走之底 辶、宝盖头 宀、建字底 廴…）与 冫/彳/氺、
# 曰/囗 都在常见区、不写说明；配了双码（简化 / 近似）且有自己本音的字形在双码区。
# 卅 龷 进了本表；草行里的 卅/龷 也跟着标（变形）。
DEFORM_GLYPHS = {
    "艸", "艹", "⺜", "朩", "𠂉", "辵", "糸", "禸", "𧰨", "𦣞", "𫠣", "𠂎", "𠃜", "戉", "ス", "龶", "𠃓", "𠂒", "歺", "𠂇", "𠂆", "夬", "𫝀",
    "龷", "凵", "冂", "⺆", "匚", "彐", "⺕", "㐄",
}
# 变形字形的说明（查询表「取键说明」列，写成 字形→为什么）
DEFORM_WHY = {
    "艸": "草字头全形（双屮），所以变形成「草」",
    "艹": "草字头异形（甍/薨/芈 的顶），所以变形成「草」",
    "⺜": "日字头，所以取「日」",
    "朩": "木字底变体，所以取「木」",
    "𠂉": "每字头（人字头），所以取「人」",
    "辵": "走之底异形，所以取「走」",
    "糸": "绞丝底（丝字底），所以取「丝」",
    "禸": "离/禽 的字底，像「内」，所以取「内」",
    "𧰨": "豕字底，所以取「豕」",
    "𦣞": "臣字左旁（姬/颐 左边），所以取「臣」",
    "𫠣": "东字旁（拣/炼/练 右边），所以取「东」",
    "𠂎": "卯/卵/卿 的左旁，所以取「卯」",
    "𠃜": "声/眉 的字顶，所以取「尸」",
    "戉": "戊字旁（越/钺 右边），所以取「戊」",
    "ス": "经/轻/劲 的右上，像「又」，所以取「又」",
    "龶": "丰字头（青/表/麦 的顶），所以取「丰」",
    "𠃓": "场/扬/汤 的右边，像「乃」，所以取「乃」",
    "𠂒": "告/先 的字头，像「牛」，所以取「牛」",
    "歺": "歹字旁（餐/粲 的字顶），所以取「歹」",
    "𠂇": "右字头（右/有/左 的顶），所以取「右」",
    "𠂆": "厂字头，所以取「厂」",
    "夬": "比「央」少左边一竖，所以变形成「央」",
    "𫝀": "五字变体，所以取「五」",
    "龷": "共字头（两竖两横），近似草字头，所以变形成「草」字头",
    "凵": "开口朝上，所以取「上」",
    "冂": "开口朝下，所以取「下」",
    "⺆": "开口朝下（附形），所以取「下」",
    "匚": "开口朝右，所以取「右」",
    "彐": "开口朝左，所以取「左」",
    "⺕": "开口朝左（附形），所以取「左」",
    "㐄": "朝右开口的框，所以取「右」",
}


def esc(x):
    return str(x).replace("|", "\\|").strip()


def strip_marks(s):
    """带调拼音 → 无声调 ASCII（ü → u），用于排序。"""
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if not unicodedata.combining(c)).replace("ü", "u").lower()


def is_deform(r):
    """这个字形算不算变形字形（看 DEFORM_GLYPHS 字形清单，不看块表「取键」）。"""
    return r["字形"] in DEFORM_GLYPHS


# 字形的白话意思（意思列）：说清这是什么偏旁 / 什么字；没有收录的字形回退成名称
MEANING = {
    # 生僻块区
    "龷": "共字头（草字头形）",
    "艹": "草字头异形（甍/薨/芈的顶）",
    "卅": "一横三竖（草字头形）",
    "𠂊": "刀字头（⺈）",
    "𫠣": "东字旁（拣/炼/练的右块）",
    "龶": "丰字头（青/表/麦的顶）",
    "丏": "丐字少一横",
    "乂": "叉（交叉）",
    "𦣞": "臣字左旁（姬/颐的左边）",
    "㠯": "官字底（像吕）",
    "𠂎": "卯/卵/卿的左旁",
    "𠃓": "场/扬/汤的右旁（像乃）",
    "禸": "离/禽的字底（像内）",
    "𠂒": "告/先的字头（像牛）",
    "𠂉": "每字头（人字头）",
    "𧰨": "豕字底（像豕）",
    "朿": "市字旁（刺/枣/策的右块）",
    "𠃜": "声/眉的字顶（像尸）",
    "戉": "戊字旁（越/钺的右边）",
    "㐄": "朝右开口的框",
    "ス": "经/轻/劲的右上（像又）",
    "𠂇": "右字头（右/有/左的顶）",
    "冘": "尤字旁（沈/忱/枕的右边）",
    "龰": "足字底（走/足/是/定）",
    "疌": "捷/睫/婕的右旁（像足）",
    # 偏旁块区
    "宀": "宝盖头（“宝”）",
    "疒": "病字旁（“病”）",
    "釆": "采字头（“采”）",
    "廾": "弄字底（草字头族）",
    "歺": "歹字旁（餐/粲的字顶）",
    "癶": "登字头（“登”）",
    "阝": "软耳刀（左/右耳刀，“耳”）",
    "⻏": "右耳刀（“耳”）",
    "⻖": "左耳刀（“耳”）",
    "卩": "硬耳刀（单耳刀，“耳”）",
    "㔾": "硬耳刀附形（卩的写法，“巳”）",
    "𠘨": "几字附形（“几”）",
    "冖": "秃宝盖（“盖”）",
    "彑": "互字头（“互”）",
    "灬": "四点底（“火”）",
    "𠂆": "厂字头（“厂”）",
    "廴": "建之旁（“建”）",
    "丬": "将字旁（“将”）",
    "囗": "国字框（“口”）",
    "朩": "木字底变体（“木”）",
    "毋": "母字旁（“母”）",
    "豸": "豸（反犬旁一类，像“犬”）",
    "彳": "双人旁（“人”）",
    "曰": "曰字旁（日字变体，“日”）",
    "罒": "四字头（网字头，“四”）",
    "糸": "绞丝旁/丝字底（“丝”）",
    "凵": "朝上开口的框",
    "龺": "朝字左半（像“十”）",
    "冫": "两点水（“水”）",
    "亠": "文字头（“文”）",
    "攵": "反文旁（“文”）",
    "夂": "折文（“文”）",
    "攴": "敲字旁（反文一类，“文”）",
    "夊": "折文变体（“文”）",
    "旡": "无字旁（“无”）",
    "覀": "西字头（“西”）",
    "襾": "西字头异形（“西”）",
    "冂": "朝下开口的框",
    "⺆": "朝下开口的框附形",
    "匚": "朝右开口的框",
    "尢": "尤字旁（“尤”）",
    "尣": "尤字旁附形（“尤”）",
    "辶": "走之底（“走”）",
    "辵": "走之底异形（“走”）",
    "疋": "足字旁（“足”）",
    "彐": "朝左开口的框",
    "⺕": "朝左开口的框附形",
    "夬": "夬（决/块/快/缺 的右边，比央少左边一竖）",
    # 按名称合并及附形
    "𫝀": "五字变体（“五”）",
    "𥫗": "竹字头（“竹”）",
    "⺮": "竹字头扁平写法（“竹”）",
    "牜": "牛字旁（“牛”）",
    "⺩": "斜玉旁（王字旁，“王”）",
    "⺜": "日字头附形（“日”）",
    "⺶": "羊字旁附形（“羊”）",
    "勹": "包字头（“包”）",
    "⺊": "卜字旁（“卜”）",
    "艹": "草字头（“草”）",
    "艸": "草字头异形（双屮，“草”）",
    "刂": "立刀旁（“刀”）",
    "⺈": "刀字头（“刀”）",
    "虍": "虎字头（“虎”）",
    "镸": "长字旁（“长”）",
    "車": "车字旁繁体（“车”）",
    "屮": "出字头（“出”）",
    "巛": "三拐（“川”）",
    "钅": "金字旁（“金”）",
    "𦥑": "臼字旁（“臼”）",
    "耂": "老字头（“老”）",
    "爿": "片字旁（丬的繁体，“片”）",
    "犭": "反犬旁（“犬”）",
    "亻": "单人旁（“人”）",
    "入": "入字旁（归“人”）",
    "纟": "绞丝旁（“丝”）",
    "糹": "绞丝旁繁体（“丝”）",
    "厶": "私字儿（“私”）",
    "礻": "示字旁（“示”）",
    "饣": "食字旁（“食”）",
    "飠": "食字旁繁体（“食”）",
    "扌": "提手旁（“手”）",
    "龵": "手字旁（“手”）",
    "氵": "三点水（“水”）",
    "氺": "水字底（“水”）",
    "爫": "爪字头（“爪”）",
    "⺌": "小字头（“小”）",
    "忄": "竖心旁（“心”）",
    "⺗": "竖心底（心字底，“心”）",
    "讠": "言字旁（“言”）",
    "衤": "衣字旁（“衣”）",
    "肀": "聿字旁附形（“聿”）",
    "⺻": "聿字旁附形（“聿”）",
    "⺼": "月字旁左旁写法（“月”）",
    "⺝": "月字旁附形（“月”）",
    "𧾷": "足字旁（“足”）",
    "𧘇": "衣字底（衣/辰的字底）",
}

# 常见区的取键说明（挑着写，不是每行都有；有说明的行排在最前）
COMMON_WHY = {
    "水": "冫→两点水，所以取「水」；氵→三点水，所以取「水」；氺→水字底，所以取「水」",
    "文": "亠→文字头，所以取「文」；夂→读 zhǐ（音同“纸”），俗称“折文旁”，近似成「文」；攵→读 pū（音同“扑”），俗称“反文旁”，与「攴」是同一部首，近似成「文」；夊→读 suī（音同“虽”），不叫文旁，也近似成「文」",
    "火": "灬→四点底，火字底，所以取「火」",
    "手": "龵→读 shǒu，是「手」作偏旁时的写法（手字旁），所以取「手」",
    "衣": "𧘇→衣字底（衣/辰 的字底），所以取「衣」",
    "刀": "刂→立刀旁，所以取「刀」；⺈→刀字头，所以取「刀」；𠂊→刀字头（⺈ 同形），所以取「刀」",
    "小": "⺌→小字头，所以取「小」",
    "羊": "⺶→羊字头，所以取「羊」",
    "川": "巛→读 chuān，同「川」，所以取「川」",
    "老": "耂→老字头，所以取「老」",
}

# 多字形行的意思（按块名给一句总说）
GROUP_MEANING = {
    "草": "草字头族：共字头 / 草字头异形 / 一横三竖（“草”）",
    "右": "开口朝右的框 / 右字头（“右”）",
    "足": "足字底 / 捷字右旁（“足”）",
    "耳": "软耳刀（左 ⻖ / 右 ⻏）、硬耳刀（“耳”）",
    "文": "文字头、反文旁、折文、敲字旁、折文变体（“文”）",
    "下": "朝下开口的框（含附形，“下”）",
    "央": "央（央字本身；夬 是它的变形字形）",
}


def meaning_of(glyph, name):
    if glyph in MEANING:
        return MEANING[glyph]
    if glyph == name:
        return f"「{name}」字本身"
    return f"「{glyph}」字（叫「{name}」）"


def auto_merge_meaning(items, name):
    """把多行的意思并成一句：去掉重复的（“名称”），末尾统一补一次。"""
    cores = []
    for it in items:
        m = it["meaning"]
        m = re.sub(r"^「(.+)」字本身$", r"\1字本身", m)
        m = re.sub(r"（[^（）]*“" + re.escape(name) + r"”）$", "", m)
        if m not in cores:
            cores.append(m)
    return "、".join(cores) + f"（“{name}”）"


# ---------------------------------------------------------------- 数据载入
blocks = B.read_tsv(B.BLOCK_TSV)
if EXTRA_BLOCK_TSV.exists():
    blocks = blocks + B.read_tsv(EXTRA_BLOCK_TSV)
qujian_rows = [{"字形": r["字形"], "首块简化": r.get("首双码根", ""), "尾块简化": r.get("尾双码根", "")} for r in blocks if r.get("双码方式", "").strip()]
pibian_except = {r["块名"] for r in B.read_tsv(PIBIAN_EXCEPT_TSV)} if PIBIAN_EXCEPT_TSV.exists() else set()
lizi_manual = {r["字形"]: r for r in B.read_tsv(LIZI_TSV)} if LIZI_TSV.exists() else {}

levels = {}
for _ln in (ROOT / "tools/data/8105.tsv").read_text(encoding="utf-8").splitlines()[1:]:
    if _ln.strip():
        _lv, _ch = _ln.split("\t")[:2]
        levels[_ch] = int(_lv)


_IDS_OP2 = set("⿰⿱⿴⿵⿶⿷⿸⿹⿺⿻⿼⿽⿾⿿")
_IDS_OP3 = set("⿲⿳")


def _ids_parse(s):
    if not s:
        return None, ""
    c = s[0]
    if c in _IDS_OP2:
        a, r = _ids_parse(s[1:])
        b, r = _ids_parse(r)
        return [c, a, b], r
    if c in _IDS_OP3:
        a, r = _ids_parse(s[1:])
        b, r = _ids_parse(r)
        d, r = _ids_parse(r)
        return [c, a, b, d], r
    return c, s[1:]


def ids_top_parts(s):
    """ids 串 → 顶层部件列表（去掉 [..] 注记）；如 ⿰纟黾 → ['纟','黾']。"""
    s = re.sub(r"\[[^\]]*\]", "", s or "").strip()
    node, _ = _ids_parse(s)
    if isinstance(node, list):
        return node[1:]
    return [node] if node else []


def compute_usage():
    """8105 字首选拆解提示里每字形的 用字数 与 例字。
    用字数＝该字形作为首块或尾块出现的字数（同字只算一次；不算它自己；中间块不计；不分级）。
    简化字形若在提示里被换成了简化根（如 黾 展开成 口/电）而统计不到，按 ids 顶层部件补算。"""
    order, level = B.load_8105()
    forms = B.load_ids()
    base_keys, base_self, rad_keys, pp_keys, block_name, name_py, char_rows = B.load_tables()
    bihua_codes, _ = B.load_bihua(char_rows)
    lv1 = {c for c in order if level[c] == 1}
    coder = B.Coder(forms, base_keys, rad_keys, pp_keys, lv1, B.load_no_block_common())
    ctx = B.make_hint_ctx(char_rows, block_name, name_py, level)
    base_rows = {r["字"]: r for r in char_rows if r["规则"] == "自身拆法"}
    use = Counter()
    head_use = Counter()   # 作首块的次数（用于简化区：没作首块就不填 首块简化）
    tail_use = Counter()
    head_ex = {}           # 作首块的第一个字（首码例字）
    tail_ex = {}           # 作尾块的第一个字（尾码例字）
    examples = defaultdict(list)
    for ch in order:
        if ch in bihua_codes:
            gl = [ch]
        elif ch in B.OVERRIDES:
            gl = list(B.OVERRIDE_GLYPH.get(ch) or B.OVERRIDE_DISP.get(ch, ch))
        elif ch in base_self:
            gl = list(ctx["base_glyph"](base_rows[ch]["自身拆法"]))
        else:
            bl, _, _ = coder.analyse(ch)
            if not bl:
                continue
            bl = B.trim_stroke_tail(bl)
            gl = [bl[0][0]] + ([bl[-1][0]] if len(bl) > 1 else [])
        seen = set()
        for g in gl:
            if not g.strip() or g == ch or g in seen:
                continue
            seen.add(g)
            use[g] += 1
            if len(examples[g]) < 1:
                examples[g].append(ch)
        if gl and gl[0].strip() and gl[0] != ch:
            head_use[gl[0]] += 1
            head_ex.setdefault(gl[0], ch)
        if len(gl) > 1 and gl[-1].strip() and gl[-1] != ch:
            tail_use[gl[-1]] += 1
            tail_ex.setdefault(gl[-1], ch)
    # 简化字形补算（提示里被简化根顶掉、统计为 0 的）：按 ids 顶层面部是否是该字形
    for q in qujian_rows:
        G = q["字形"]
        if use.get(G, 0) > 0:
            continue
        for ch in order:
            if ch == G:
                continue
            parts = ids_top_parts(forms.get(ch, ""))
            if not parts:
                continue
            is_head = parts[0] == G
            is_tail = len(parts) > 1 and parts[-1] == G
            if not (is_head or is_tail):
                continue
            use[G] += 1
            if not examples[G]:
                examples[G].append(ch)
            if is_head:
                head_use[G] += 1
                head_ex.setdefault(G, ch)
            if is_tail:
                tail_use[G] += 1
                tail_ex.setdefault(G, ch)
    return use, examples, coder, head_use, tail_use, head_ex, tail_ex


use, examples, coder, head_use, tail_use, head_ex, tail_ex = compute_usage()

# ---------------------------------------------------------------- 笔画区
STROKES = ["横", "竖", "撇", "捺", "折", "钩", "点"]
STROKE_GLYPH_ORDER = {
    "横": ["一"],
    "竖": ["丨", "𠄌", "〢"],
    "撇": ["丿", "㇀", "彡"],
    "捺": ["㇏"],
    "折": ["乛", "𠃍", "㇇", "⺄", "𠃊", "𠃋", "𡿨", "㇅", "𠃌", "ㄣ", "𠄎", "𤴔"],
    "钩": ["乚", "亅", "㇂"],
    "点": ["丶", "丷", "⺍"],
}
STROKE_LABEL = {"丷": "（两点）", "⺍": "（三点）", "亅": "（竖钩）", "㇂": "（斜钩）", "㇀": "（提）", "彡": "（三撇）", "𠄌": "（竖提）"}
STROKE_MEANING = {
    "横": "横画",
    "竖": "竖画（竖提同归）",
    "撇": "撇画（提、三撇同归）",
    "捺": "捺画",
    "折": "折画（转折类写法统一）",
    "钩": "钩画（竖钩、斜钩同归）",
    "点": "点画（两点、三点同归）",
}
STROKE_NAMES = set(STROKES)


def stroke_rows():
    """返回 [(字形, 意思, 名称, 键, 名音)]；字形按 STROKE_GLYPH_ORDER 排；〢 并入竖行。"""
    rows_out = []
    for nm in STROKES:
        mine = [r for r in blocks if r["名称"] == nm and r["归类"] == "笔画块"]
        key = mine[0]["键"] if mine else ""
        py = mine[0]["名音"] if mine else ""
        have = {r["字形"] for r in mine}
        if nm == "竖":
            have.add("〢")   # 〢 归生僻块，展示并进笔画区竖行
        glyphs = []
        for g in STROKE_GLYPH_ORDER[nm]:
            if g == "㇀" or g in have:
                glyphs.append(g + STROKE_LABEL.get(g, ""))
        rows_out.append(("　".join(glyphs), STROKE_MEANING[nm], nm, key, py))
    return rows_out


# ---------------------------------------------------------------- 分行与分区
by_name = defaultdict(list)
name_order = []
for r in blocks:
    if r["名称"] not in by_name:
        name_order.append(r["名称"])
    by_name[r["名称"]].append(r)

qujian_by_glyph = {r["字形"]: r for r in qujian_rows}
# 统计不出首块用例、但确实作首块的简化字形（髟：提示里记成 镸，按 ids 补算不到）
QJ_FORCE_HEAD = {"髟"}


def row_reason(rs):
    """取键说明（只有变形区有这一列）：只写变形字形，写成 `字形→为什么`（如 灬→四点底，火字底，所以取「火」）。"""
    parts = []
    for r in rs:
        g = r["字形"]
        if g in DEFORM_GLYPHS:
            parts.append(f"{g}→{DEFORM_WHY.get(g, '变形字形')}")
    return "；".join(parts)


def glyph_ex(g):
    """某个字形配的例字：手改对照表（例字对照.tsv）优先，其次生成器实拆统计（该字形第一次作首/尾块的字）；没有留空。"""
    if g in lizi_manual:
        ex = lizi_manual[g].get("例字", "").strip()
        return "" if ex in ("", DASH, "无", "不列") else ex   # 表里写空/— 表示不列（真实字形对不上，不硬配）
    if use.get(g, 0) > 0 and examples.get(g):
        return examples[g][0]
    return ""


def row_lizi(rs):
    """例字：第一列每个字形各占一行，写成「字形→例字」，单元格内用 <br> 换行；没有例字的字形不列。"""
    lines = []
    for r in rs:
        g = r["字形"]
        ex = glyph_ex(g)
        if ex:
            lines.append(f"{g}→{ex}")
    return "；".join(lines)


shuangma_rows = B.read_tsv(SHUANGMA_TSV) if SHUANGMA_TSV.exists() else []
char_extra_rows = B.read_tsv(CHAR_EXTRA_TSV) if CHAR_EXTRA_TSV.exists() else []
char_extra_sorted = sorted(char_extra_rows, key=lambda r: (strip_marks(r["本音"]), r["本音"], r["补码"], r["字"]))
shuangma_by_glyph = {r["字形"]: r for r in shuangma_rows}
block_glyphs = {r["字形"] for r in blocks}
_order8105, _level8105 = B.load_8105()
_forms8105 = B.load_ids()


def shuangma_usage(g):
    """双码区用字数：实拆统计有数就用；没数（圭 未成块、攴 按又拆）按 ids 顶层部件补算。"""
    if g in block_glyphs and use.get(g, 0) > 0:
        return use[g]
    n = 0
    for ch in _order8105:
        if ch == g:
            continue
        if g in _forms8105.get(ch, ""):
            n += 1
    return n


zones = {"双码": [], "变形": [], "生僻": [], "常见": []}

for name in name_order:
    if name in STROKE_NAMES:
        continue                      # 笔画区
    rs = [r for r in by_name[name] if r["字形"] not in shuangma_by_glyph]
    if not rs:
        continue                      # 整行字形全在双码区
    cnt = sum(use.get(r["字形"], 0) for r in rs)
    if cnt == 0:
        continue                      # 整行 0 次不列
    glyphs = []
    for r in rs:
        if not glyph_ex(r["字形"]):
            continue                      # 没有例字的字形（没拆过）不列
        glyphs.append(r["字形"] + ("（变形）" if is_deform(r) else ""))
    shown = [r for r in rs if glyph_ex(r["字形"])] or rs
    key = shown[0]["键"]
    second = shown[0]["并收键"].strip()
    pys = []
    for r in rs:
        py = r["名音"]
        if py not in pys:
            pys.append(py)
    item = {
        "name": name,
        "glyphs": "　".join(glyphs),
        "name_py": "；".join(pys),
        "key": f"{key}/{second}" if second else key,
        "sort_key": key,
        "count": cnt,
        "reason": row_reason(shown),
        "lizi": row_lizi(shown),
        "n_glyphs": len(shown),
        "sort_py": strip_marks(pys[0]),
        "sort_glyph": rs[0]["字形"],
    }
    if any(is_deform(r) for r in shown):
        zones["变形"].append(item)
    elif name not in pibian_except and (
        levels.get(name, 0) != 1
        or any(r["字形"] == name and r["归类"] == "生僻块" for r in rs)
    ):
        # 块名二级及以下（或不在 8105）进生僻区；另：块名本身那一行 归类=生僻块 的一级字也进（现 巳）
        zones["生僻"].append(item)
    else:
        item["reason"] = COMMON_WHY.get(name, "")
        zones["常见"].append(item)

def shuangma_examples(g):
    """例字：作首块、作尾块都用到 → 首、尾各给一个；只一端用到 → 一个。
    不在块表的字形（圭）按 ids 顶层部件补算首/尾用例。"""
    if g in block_glyphs and (head_ex.get(g) or tail_ex.get(g)):
        he = head_ex.get(g, "")
        te = tail_ex.get(g, "")
    else:
        he = te = ""
        for ch in _order8105:
            if ch == g:
                continue
            parts = ids_top_parts(_forms8105.get(ch, ""))
            if len(parts) >= 2:
                if not he and parts[0] == g:
                    he = ch
                if not te and parts[-1] == g:
                    te = ch
            if he and te:
                break
    lines = []
    if he:
        lines.append(f"{g}→{he}")
    if te:
        lines.append(f"{g}→{te}")
    if not lines:
        ex = glyph_ex(g)
        if ex:
            lines.append(f"{g}→{ex}")
    return "；".join(lines)


# 双码区：字形逐个成行（有本音 + 做了简化 / 近似；本音一套码 + 双码根一套码）
for r in shuangma_rows:
    g = r["字形"]
    lizi = shuangma_examples(g)
    zones["双码"].append({
        "glyphs": g,
        "name_py": r["本音"],
        "bkey": r["本音键"],
        "shuangma": r["双码方式"],
        "root": r["双码根"],
        "skey": r["双码键"],
        "count": shuangma_usage(g),
        "why": r["理由"],
        "lizi": lizi,
        "sort_key": r["本音键"],
        "sort_py": strip_marks(r["本音"]),
        "sort_glyph": g,
    })

for z in zones:
    zones[z].sort(key=lambda x: (-x["count"], x.get("sort_key", x.get("key", "")), x["sort_py"], x["sort_glyph"]))

common_all = zones["常见"]
common_multi = [x for x in common_all if x["n_glyphs"] > 1]
common_single = [x for x in common_all if x["n_glyphs"] == 1]
common_single_show = common_single[:TOP_SINGLE]
common_show = sorted(
    common_multi + common_single_show,
    key=lambda x: (0 if x.get("reason") else 1, -x["count"], x["sort_key"], x["sort_py"], x["sort_glyph"]),
)

# ---------------------------------------------------------------- 写文件
out = []
out.append("# 富贵码 · 拆字查询表\n")
out.append("> 分区：前五区按块排——笔画区 → 双码区 → 生僻区 → 变形区 → 常见区（一个块名只在一区）；第六区「单字双码区」按字排，只给这个字补第二套拆法，不参与前五区块名分区（同一个字本身是块时，前五区也会出现）。")
out.append("> 列：字块 → 块名 → 块音 → 键 → 次数 → 例字；变形区、常见区另有「取键说明」；生僻区一字一行、不列块名；双码区、单字双码区另有列，各区标题下说明。")
out.append("> 说法：次数＝该行全部字形用字数之和（用字数＝该字形作首块或尾块的字数）；例字＝`字形→例字`，多个用 `；` 隔开，没例字的字形不列；`（变形）`＝变形字形；整行 0 次不列；没数据的格子留空。\n")
out.append("> **键位说明：本表以小鹤双拼为例。特殊声母键位：V=ZH、I=CH、U=SH**（其余声母取拼音首字母，零声母取拼音首字母）。\n")

out.append("## 一、笔画区\n")
out.append("> 横 竖 撇 捺 折 钩 点，按此顺序。乙 是字不是笔画，按读音取键 `Y`，不在本区。\n")
out.append("| 字形（各种写法） | 名称 | 键 | 名音 |")
out.append("|---|---|---|---|")
for glyphs, _meaning, nm, key, py_ in stroke_rows():
    out.append(f"| {esc(glyphs)} | {esc(nm)} | {key} | {py_} |")
out.append("")

out.append("\n## 二、双码区（%d）\n" % len(zones["双码"]))
out.append("> 双码根：按第一眼原则，一眼就能认出来的那个字形。它和本音并列、不分主次——拆字时按本音拆、按双码根拆都行，两套码都能用。\n")
out.append("> **两套辅助码都能用：如「绳」可打 SM（纟 sī→S、黾 mǐn→M），也可打 SD（纟 S、黾简化成电 diàn→D）；「朝」可打 VY（龺 zhuó→V、月 yuè→Y），也可打 UY（龺简化成十 shí→U、月 Y）。**\n")
out.append("| 字块 | 本音 | 本音键 | 双码方式 | 双码根 | 双码键 | 次数 | 理由 | 例字 |")
out.append("|---|---|---|---|---|---|---|---|---|")
for x in zones["双码"]:
    out.append(f"| {esc(x['glyphs'])} | {esc(x['name_py'])} | {esc(x['bkey'])} | {esc(x['shuangma'])} | {esc(x['root'])} | {esc(x['skey'])} | {x['count']} | {esc(x['why'])} | {esc(x['lizi'])} |")
out.append("")

out.append("\n## 三、生僻区（%d）\n" % len(zones["生僻"]))
out.append("> 块名生僻（8105 二级及以下或不在 8105，除去生僻例外清单）的块，以及按设计归入生僻块的一级字（现 巳：归类=生僻块、一字一行）。\n")
out.append("| 字块 | 块音 | 键 | 次数 | 例字 |")
out.append("|---|---|---|---|---|")
for x in zones["生僻"]:
    out.append(f"| {esc(x['glyphs'])} | {esc(x['name_py'])} | {esc(x['key'])} | {x['count']} | {esc(x['lizi'])} |")
out.append("")

out.append("\n## 四、变形区（%d）\n" % len(zones["变形"]))
out.append("> 字形后标 `（变形）` 的是变形写法、部首异形或方向框；`取键说明` 写它为什么这么叫、取哪个键（`字形→为什么`），一眼认得的不写。\n")
out.append("| 字块 | 块名 | 块音 | 键 | 次数 | 取键说明 | 例字 |")
out.append("|---|---|---|---|---|---|---|")
for x in zones["变形"]:
    out.append(f"| {esc(x['glyphs'])} | {esc(x['name'])} | {esc(x['name_py'])} | {esc(x['key'])} | {x['count']} | {esc(x['reason'])} | {esc(x['lizi'])} |")
out.append("")

out.append("\n## 五、常见区（共 %d 行：多字形 %d 行全列 + 单字形前 %d 行，展示 %d 行）\n" % (
    len(common_all), len(common_multi), len(common_single_show), len(common_show)))
out.append("> 其余常用块（按块名读音取键）；`取键说明` 只解释容易看岔的字形，有说明的行排最前。多字形行全列；单字形行只列次数前 %d 个，其余 %d 个不列。\n" % (
    len(common_single_show), len(common_single) - len(common_single_show)))
out.append("| 字块 | 块名 | 块音 | 键 | 次数 | 取键说明 | 例字 |")
out.append("|---|---|---|---|---|---|---|")
for x in common_show:
    out.append(f"| {esc(x['glyphs'])} | {esc(x['name'])} | {esc(x['name_py'])} | {esc(x['key'])} | {x['count']} | {esc(x['reason'])} | {esc(x['lizi'])} |")
out.append("")

out.append("\n## 六、单字双码区（%d）\n" % len(char_extra_sorted))
out.append("> 只给这个字自己补的第二套拆法，别的字用不上。按字成行，不参与前五区块名分区（同一个字本身是块时，前五区也会出现）。默认码按拆字规则来；补码只补这一个字，两套都收，敲哪套都行。\n")
out.append("| 字 | 本音 | 默认拆法 | 默认码 | 补拆法 | 补码 | 说明 |")
out.append("|---|---|---|---|---|---|---|")
for r in char_extra_sorted:
    out.append(f"| {esc(r['字'])} | {esc(r['本音'])} | {esc(r['默认拆法'])} | {esc(r['默认码'])} | {esc(r['补拆法'])} | {esc(r['补码'])} | {esc(r['说明'])} |")
out.append("")

out_path = ROOT / "用户手册-拆字查询表.md"
out_path.write_text("\n".join(out) + "\n", encoding="utf-8")
print("笔画区 7 类；双码区 %d、变形 %d、生僻 %d、常见 %d（多字形 %d + 单字形前 %d/%d）、单字双码区 %d" % (
    len(zones["双码"]), len(zones["变形"]), len(zones["生僻"]), len(common_all),
    len(common_multi), len(common_single_show), len(common_single), len(char_extra_sorted)))