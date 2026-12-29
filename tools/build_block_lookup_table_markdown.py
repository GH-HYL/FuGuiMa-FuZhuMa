#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 块查询表.md（仓库根目录，纯查询表；给人查阅）。

何时用：块表/字表/改版清单改动后由 rebuild_all_outputs_and_show_git_diff.py 自动调用（也可单独运行），
重新生成仓库根目录的 块查询表.md；只读块表/字表/改版清单与生成器实际拆解统计，只写这一份 Markdown。

数据来源：
- docs/09-块体系/块表.tsv（真源）+ 补充块表.tsv（展示层新增的块行，如 夬 名称=央，字段同块表）
- docs/09-块体系/取简清单.tsv（取简区：字形 / 首块取简 / 尾块取简 / 理由）
- docs/09-块体系/偏僻例外清单.tsv（块名是二级及以下但算常见的例外）
- docs/09-块体系/例字对照.tsv（0 次字形的例字）
- 生成器实拆统计（用字数 / 例字）

版式（从上到下，块名不重复，前区出现过的块名后区不再取）：
1. 笔画区：七类笔画按固定顺序 横 → 竖 → 撇 → 捺 → 折 → 钩 → 点；〢 并入「竖」行。
2. 取简区：取简清单里的字形（不认识读音的生僻块，拆字时先正常拆出、再按位置取简根）。
3. 偏僻区：块名在 8105 里是二级及以下（或不在 8105）、且不在偏僻例外清单里的块。
4. 变形区：行里只要有变形字形（见 DEFORM_GLYPHS：字形一眼看得出是块名的变形写法），整行进本区。
5. 常见区：剩下的；第一列有多个字形的行全部展示，单字形行按次数取前 TOP_SINGLE 个。
（展示顺序 偏僻 在 变形 之上；行归哪一区的判定优先级不变：取简 → 变形 → 偏僻 → 常见。）

列：字块 | 块名 | 块音 | 键 | 次数 | 取键说明（取简区为 首块取简 / 尾块取简 / 理由）| 意思 | 例字。
- 字块：一行一个块名，第一列列该块名下全部字形（含 0 次字形）；变形字形后紧跟「（变形）」。
- 次数：该行全部字形用字数之和。用字数＝8105 字首选拆解提示里该字形作为首块或尾块出现的字数（同字只算一次；不算它自己；中间块不计；不分级）。
- 例字：按第一列字块顺序一一对应，每个字形一个例字（一对一）；0 次字形查 例字对照.tsv。
- 取简区：键写作 原键/取简键（两套码都收）；首块取简只在该字形确实作首块用时才填，没用过留空。
- 排序：各区 次数 多→少 → 键 A→Z → 块音 → 字形码点。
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
QUJIAN_TSV = DIR09 / "取简清单.tsv"
PIBIAN_EXCEPT_TSV = DIR09 / "偏僻例外清单.tsv"
LIZI_TSV = DIR09 / "例字对照.tsv"

DASH = "—"
TOP_SINGLE = 30   # 常见区：单字形行按次数展示前多少个

# 变形字形（标「（变形）」并整行进变形区）：字形一眼看得出是块名那个字的变形写法 /
# 偏旁形变（如 艸 草、⺜ 日、宀 宝、疒 病、辶 走、灬 火、攵 文、朩 木、𠂉 人、夬 央）。
# 不算变形：①看着跟块名字几乎一样的字（曰≈日、囗≈口、尢≈尤、毋≈母、丏≈丐、㔾≈巳、
# 旡≈无、乂≈叉、彑≈互、冫/彳/氺、凹 凸）——只是同格并列；
# ②完全不像、只是借名的（廾 卅 龷 叫草、匚 冂 ⺆ 凵 彐 ⺕ 㐄 方向框、冖 盖、龺 十、
# 豸 犬、㠯 吕、朿 市、冘 尢尣 尤、疋 疌 足）。
DEFORM_GLYPHS = {
    # 草
    "艸", "艹",
    # 日 / 木 / 人 / 刀 / 文 / 火 / 宝 / 病 / 走 / 将 / 建 / 登 / 采 / 四 / 西 / 丝 / 内 / 豕 / 臣 / 东 / 卯 / 尸 / 戊 / 又 / 足 / 丰 / 乃 / 牛 / 歹 / 右 / 厂 / 央
    "⺜", "朩", "𠂉", "𠂊", "亠", "攵", "夂", "夊", "攴", "灬", "宀", "疒", "辶", "辵",
    "丬", "廴", "癶", "釆", "罒", "覀", "襾", "糸", "禸", "𧰨", "𦣞", "𫠣", "𠂎",
    "𠃜", "戉", "ス", "龰", "龶", "𠃓", "𠂒", "歺", "𠂇", "𠂆", "夬",
    # 片 / 五 / 爪 / 小
    "爿", "𫝀", "爫", "⺌",
}
# 变形字形的补说（块表「依据」为空时用）
DEFORM_NOTE = {
    "⺜": "日字头，日 字的变形写法",
    "艸": "草字头全形（双屮），草 字的变形写法",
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
    # 偏僻块区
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
qujian_rows = B.read_tsv(QUJIAN_TSV) if QUJIAN_TSV.exists() else []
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
    取简字形若在提示里被换成了取简根（如 黾 展开成 口/电）而统计不到，按 ids 顶层部件补算。"""
    order, level = B.load_8105()
    forms = B.load_ids()
    base_keys, base_self, rad_keys, pp_keys, block_name, name_py, char_rows = B.load_tables()
    bihua_codes, _ = B.load_bihua(char_rows)
    lv1 = {c for c in order if level[c] == 1}
    coder = B.Coder(forms, base_keys, rad_keys, pp_keys, lv1, B.load_no_block_common())
    ctx = B.make_hint_ctx(char_rows, block_name, name_py, level)
    base_rows = {r["字"]: r for r in char_rows if r["规则"] == "自身拆法"}
    use = Counter()
    head_use = Counter()   # 作首块的次数（用于取简区：没作首块就不填 首块取简）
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
    # 取简字形补算（提示里被取简根顶掉、统计为 0 的）：按 ids 顶层面部是否是该字形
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
            have.add("〢")   # 〢 归偏僻块，展示并进笔画区竖行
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


def san_basis(b):
    """块表「依据」里旧说法「本音」→ 换成「读音」（查询表里不出现「本音」概念）。"""
    return b.replace("有本音就是", "读音就是").replace("本音", "读音")


def row_reason(rs, name, key, second_key):
    """取键说明：变形字形写清为什么这么叫；借名而不算变形的写明「不算变形」；没说明填 —。"""
    parts = []
    for r in rs:
        g = r["字形"]
        b = san_basis(r["依据"].strip())
        if is_deform(r):
            parts.append(f"{g}：{b or DEFORM_NOTE.get(g, '按「' + name + '」')}")
        elif r["取键"] != "本音":
            parts.append(f"{g}：{b or '按「' + name + '」取键'}（不算变形）")
        elif b:
            parts.append(f"{g}：{b}" if len(rs) > 1 else b)
    if parts:
        return "；".join(parts)
    if second_key:
        return f"多音两收（主键 {key}，并收键 {second_key}）"
    return DASH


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
    return "<br>".join(lines) or DASH


zones = {"取简": [], "变形": [], "偏僻": [], "常见": []}

for name in name_order:
    if name in STROKE_NAMES:
        continue                      # 笔画区
    rs = by_name[name]
    cnt = sum(use.get(r["字形"], 0) for r in rs)
    if cnt == 0 and not any(r["字形"] in qujian_by_glyph for r in rs) and not any(glyph_ex(r["字形"]) for r in rs):
        continue                      # 整行 0 次不列（取简区、及有真实例字的手动字形除外）
    if any(r["字形"] in qujian_by_glyph for r in rs):
        q = next(qujian_by_glyph[r["字形"]] for r in rs if r["字形"] in qujian_by_glyph)
        root_head, root_tail = q["首块取简"], q["尾块取简"]
        orig_key = rs[0]["键"]
        head_key = coder.py_key(root_head) if root_head else ""
        tail_key = coder.py_key(root_tail) if root_tail else ""
        if head_key and tail_key and head_key != tail_key:
            disp_key = f"{orig_key}/{head_key}·{tail_key}"   # 首块尾块取简根不同：原键/首块取简键·尾块取简键
        else:
            disp_key = f"{orig_key}/{tail_key or head_key}"
        used_head = any(head_use.get(r["字形"], 0) > 0 for r in rs)
        he = next((head_ex[r["字形"]] for r in rs if head_ex.get(r["字形"])), "")
        te = next((tail_ex[r["字形"]] for r in rs if tail_ex.get(r["字形"])), "")
        qg = q["字形"]
        q_lizi_lines = []
        if he:
            q_lizi_lines.append(f"{qg}→{he}")
        if te:
            q_lizi_lines.append(f"{qg}→{te}")
        qj_lizi = "<br>".join(q_lizi_lines) or (next((lizi_manual[r["字形"]]["例字"] for r in rs if r["字形"] in lizi_manual), DASH))
        zones["取简"].append({
            "name": name,
            "glyphs": "　".join(r["字形"] for r in rs if glyph_ex(r["字形"])),
            "name_py": rs[0]["名音"],
            "key": disp_key,
            "sort_key": orig_key,
            "count": cnt,
            "head": root_head if used_head else "",
            "tail": root_tail,
            "why": q["理由"],
            "lizi": qj_lizi,
            "sort_py": strip_marks(rs[0]["名音"].split("；")[0]),
            "sort_glyph": rs[0]["字形"],
        })
        continue
    glyphs = []
    for r in rs:
        if not glyph_ex(r["字形"]):
            continue                      # 没有例字的字形（没拆过）不列
        glyphs.append(r["字形"] + ("（变形）" if is_deform(r) else ""))
    rs = [r for r in rs if glyph_ex(r["字形"])] or rs
    key = rs[0]["键"]
    second = rs[0]["并收键"].strip()
    pys = []
    for r in rs:
        py = r["名音"]
        if py not in pys:
            pys.append(py)
    items = [{"meaning": meaning_of(r["字形"], name)} for r in rs]
    item = {
        "name": name,
        "glyphs": "　".join(glyphs),
        "name_py": "；".join(pys),
        "key": f"{key}/{second}" if second else key,
        "sort_key": key,
        "count": cnt,
        "reason": row_reason(rs, name, key, second),
        "meaning": GROUP_MEANING.get(name) or auto_merge_meaning(items, name),
        "lizi": row_lizi(rs),
        "n_glyphs": len(rs),
        "sort_py": strip_marks(pys[0]),
        "sort_glyph": rs[0]["字形"],
    }
    if any(is_deform(r) for r in rs):
        zones["变形"].append(item)
    elif levels.get(name, 0) != 1 and name not in pibian_except:
        zones["偏僻"].append(item)
    else:
        zones["常见"].append(item)

for z in zones:
    zones[z].sort(key=lambda x: (-x["count"], x.get("sort_key", x["key"]), x["sort_py"], x["sort_glyph"]))

common_all = zones["常见"]
common_multi = [x for x in common_all if x["n_glyphs"] > 1]
common_single = [x for x in common_all if x["n_glyphs"] == 1]
common_single_show = common_single[:TOP_SINGLE]
common_show = sorted(common_multi + common_single_show, key=lambda x: (-x["count"], x["sort_key"], x["sort_py"], x["sort_glyph"]))

# ---------------------------------------------------------------- 写文件
out = []
out.append("# 富贵码 · 块查询表\n")
out.append("> 纯查询表，给人查阅；数据只来自两本真源（`docs/09-块体系/块表.tsv`）+ 生成器实拆统计 + 改版清单（`取简清单.tsv` / `偏僻例外清单.tsv` / `例字对照.tsv` / `补充块表.tsv`）。**要改块，改表再重跑脚本，不要手改本文件。**\n")
out.append("> **分区从上到下**：笔画区 → 取简区 → 偏僻区 → 变形区 → 常见区；块名不重复，前区列过的块名后区不再取。（展示顺序 偏僻 在 变形 之上；行归哪一区的判定优先级不变：取简 → 变形 → 偏僻 → 常见。）\n")
out.append("> **每张表从左往右读**：字块长什么样（全部字形列在一格）→ 叫什么 → 怎么读 → 按哪个键 → 用得多不多 → 为什么这么取键 → 什么意思 → 例字。")
out.append("> · **字块**＝一个块名一行，第一列列该块名下全部字形（含 0 次字形）；**变形字形**后紧跟 `（变形）`。")
out.append("> · **块名**＝给这块起的叫法（唯一，同名同格的若干字形并在一行）；**块音**＝块名的带调拼音（块表「名音」）；**键**＝码表里取的字母（并收键写作 `主键/并收键`；取简区写作 `原键/取简键`）。")
out.append("> · **次数**＝该行全部字形用字数之和。用字数＝8105 字首选拆解提示里，该字形作为首块或尾块出现的字数（同字只算一次；不算它自己；中间块不计；不分级）。")
out.append("> · **取键说明**＝变形字形为什么这么叫；借了块名但不算变形的（如 曰、囗、廾）写明「不算变形」；没有说明的填 `—`。")
out.append("> · **例字**＝第一列每个字形各占一行，写成 `字形→例字`（一格内换行）；脚本拆不出字头的字形（如竹字头）在 `docs/09-块体系/例字对照.tsv` 手动维护，表里有就优先用表里的；没有例字的字形不列。")
out.append("> · **排序**：各区按 次数 多→少；同次数按 键 A→Z → 块音 → 字形。")
out.append("> · **整行 0 次不列**（取简区的除外）；常见区里第一列有多个字形的行全部展示，单字形行按次数取前 %d 个。\n" % TOP_SINGLE)

out.append("## 一、笔画区\n")
out.append("> 七类笔画按固定顺序排：**横 竖 撇 捺 折 钩 点**。第一列是拆字字形（同一笔画的各种写法放一起；`〢` 并进竖行），第二列是意思，第三列是笔画名。")
out.append("> 乙 不是笔画块：它就是一个字，按块名读音 yǐ 取键 `Y`，不在本区。\n")
out.append("| 字形（各种写法） | 意思 | 名称 | 键 | 名音 |")
out.append("|---|---|---|---|---|")
for glyphs, meaning, nm, key, py_ in stroke_rows():
    out.append(f"| {esc(glyphs)} | {esc(meaning)} | {esc(nm)} | {key} | {py_} |")
out.append("")

out.append("\n## 二、取简区（%d）\n" % len(zones["取简"]))
out.append("> 不认识读音的生僻字块：拆字时先正常拆出这个块，再按位置取简根（多作尾块取尾根）。")
out.append("> · **键**写作 `原键/取简键`：由取简字块组成的字有两套编码——第一套按块表原键（块名读音），第二套按取简根的键（如 聿 `Y/E`）；两套都收。首块、尾块取简根不同的写作 `原键/首块取简键·尾块取简键`（如 黾 `M/K·D`）。")
out.append("> · **首块取简**只在该字形确实作首块用时才填，没作过首块的留空。")
out.append("> · **例字**：写成 `字形→例字`（一格内换行）；作首块（首码）和作尾块（尾码）都有 → 展示两行（首码例字、尾码例字）；只作尾块 → 只展示一行尾码例字。")
out.append("| 字块 | 块名 | 块音 | 键 | 次数 | 首块取简 | 尾块取简 | 理由 | 例字 |")
out.append("|---|---|---|---|---|---|---|---|---|")
for x in zones["取简"]:
    out.append(f"| {esc(x['glyphs'])} | {esc(x['name'])} | {x['name_py']} | {esc(x['key'])} | {x['count']} | {esc(x['head'])} | {esc(x['tail'])} | {esc(x['why'])} | {esc(x['lizi'])} |")
out.append("")

out.append("\n## 三、偏僻区（%d）\n" % len(zones["偏僻"]))
out.append("> 块名在 8105 里是二级及以下（或不在 8105）、又不在 `偏僻例外清单.tsv` 里的块。\n")
out.append("| 字块 | 块名 | 块音 | 键 | 次数 | 取键说明 | 意思 | 例字 |")
out.append("|---|---|---|---|---|---|---|---|")
for x in zones["偏僻"]:
    out.append(f"| {esc(x['glyphs'])} | {esc(x['name'])} | {x['name_py']} | {esc(x['key'])} | {x['count']} | {esc(x['reason'])} | {esc(x['meaning'])} | {esc(x['lizi'])} |")
out.append("")

out.append("\n## 四、变形区（%d）\n" % len(zones["变形"]))
out.append("> 行里只要有变形字形（字形一眼看得出是块名那个字的变形写法），整行进本区；变形字形后紧跟 `（变形）`，取键说明里写清为什么这么叫。看着跟块名几乎一样、或只是借名的字形（曰、囗、廾 等）同格并列，但不算变形。\n")
out.append("| 字块 | 块名 | 块音 | 键 | 次数 | 取键说明 | 意思 | 例字 |")
out.append("|---|---|---|---|---|---|---|---|")
for x in zones["变形"]:
    out.append(f"| {esc(x['glyphs'])} | {esc(x['name'])} | {x['name_py']} | {esc(x['key'])} | {x['count']} | {esc(x['reason'])} | {esc(x['meaning'])} | {esc(x['lizi'])} |")
out.append("")

out.append("\n## 五、常见区（共 %d 行：多字形 %d 行全列 + 单字形前 %d 行，展示 %d 行）\n" % (
    len(common_all), len(common_multi), len(common_single_show), len(common_show)))
out.append("> 剩下的块（块名一级常用、按块名读音取键；以及 `偏僻例外清单.tsv` 里的例外）。第一列有多个字形的行**全部展示**；单字形的行按次数多→少取前 %d 个，其余 %d 个单字形块名不逐一列出。\n" % (
    len(common_single_show), len(common_single) - len(common_single_show)))
out.append("| 字块 | 块名 | 块音 | 键 | 次数 | 取键说明 | 意思 | 例字 |")
out.append("|---|---|---|---|---|---|---|---|")
for x in common_show:
    out.append(f"| {esc(x['glyphs'])} | {esc(x['name'])} | {x['name_py']} | {esc(x['key'])} | {x['count']} | {esc(x['reason'])} | {esc(x['meaning'])} | {esc(x['lizi'])} |")
out.append("")

out_path = ROOT / "块查询表.md"
out_path.write_text("\n".join(out) + "\n", encoding="utf-8")
print("笔画区 7 类；取简 %d、变形 %d、偏僻 %d、常见 %d（多字形 %d + 单字形前 %d/%d）" % (
    len(zones["取简"]), len(zones["变形"]), len(zones["偏僻"]), len(common_all),
    len(common_multi), len(common_single_show), len(common_single)))