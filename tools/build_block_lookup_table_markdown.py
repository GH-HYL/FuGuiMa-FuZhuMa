#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 块查询表.md（仓库根目录，纯查询表；给人查阅）。

何时用：块表/字表改动后由 rebuild_all_outputs_and_show_git_diff.py 自动调用（也可单独运行），
重新生成仓库根目录的 块查询表.md；只读两本真源表与生成器实际拆解统计，只写这一份 Markdown。

数据来源：docs/09-块体系/块表.tsv（块的真源）+ 字表.tsv（自身码）+ 生成器实拆统计（用字数/例字）。
版式：
- 开头「笔画区」：七类笔画按固定顺序 横 → 竖 → 撇 → 捺 → 折 → 钩 → 点；一行一类，字形列放同一笔画的各种写法。
- 之后按块表「取键」列分两大类：
  **本音区**（取键=本音）与 **特殊取键区**（取键=近似 / 方向 / 自定义）；
  每区依次三张表：偏僻块 → 偏旁块 → 整字块。
- 末尾 **双音区**：块表「并收键」非空的多音两收块（曾 / 重 / 乐）。
- 列语义：字形 → 意思 → 名称 → 键 → 名音 → 字音 → 用字数 → 取键说明（偏僻块另列 例字）。
- 用字数＝8105 字首选拆解提示里该字形作为首块或尾块出现的字数（同字只算一次；不算它自己）。
- 排序：偏僻块 / 偏旁块 按 键 A→Z → 名音 → 用字数多→少 → 字形；整字块 按 用字数多→少 → 名音 → 字形。
"""
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
import sys

from pypinyin import lazy_pinyin, pinyin, Style

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_code_table_and_decomposition_hints as B  # 两本真源读取 + 实际用块统计都走生成器

# 带声调拼音（字音列）：多音字按需选读音；例外人工定
TONE_OVERRIDE = {"毌": "guàn", "子": "zǐ", "了": "liǎo", "的": "dí"}
PY_RE = re.compile(r"^[a-záǎàōóǒòēéěèīíǐìūúǔùǖǘǚǜüńňǹḿ]+$")
DASH = "—"


def tone_py(ch, plain=None):
    if not ch:
        return ""
    if ch in TONE_OVERRIDE:
        return TONE_OVERRIDE[ch]
    try:
        tones = pinyin(ch, style=Style.TONE, heteronym=True)[0]
        if plain:
            plains = pinyin(ch, style=Style.NORMAL, heteronym=True)[0]
            if plain in plains:
                return tones[plains.index(plain)]
        return tones[0] if tones else ""
    except Exception:
        return ""


def valid_py(s):
    """pypinyin 对不认识的符号会原样返回字形本身 → 当没有读音。"""
    return s if s and PY_RE.fullmatch(s) else ""


def strip_marks(s):
    """带调拼音 → 无声调 ASCII（ü → u），用于排序。"""
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if not unicodedata.combining(c)).replace("ü", "u").lower()


def esc(x):
    return str(x).replace("|", "\\|").strip()


def glyph_reading(g):
    """原字形当字读时的读音（带调）；不是字或读不出 → —。"""
    return valid_py(tone_py(g)) or DASH


# 字形的白话意思（第二列）：说清这是什么偏旁 / 什么字；没有收录的字形回退成「名称」字本身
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
    "肀": "聿字旁（“聿”）",
    "⺻": "聿字旁附形（“聿”）",
    "⺼": "月字旁左旁写法（“月”）",
    "⺝": "月字旁附形（“月”）",
    "𧾷": "足字旁（“足”）",
    "𧘇": "衣字底（衣/辰的字底）",
}


def meaning_of(glyph, name, kind):
    if glyph in MEANING:
        return MEANING[glyph]
    if glyph == name:
        return f"「{name}」字本身"
    return f"「{glyph}」字（叫「{name}」）"


# 合并行时的意思（同 名称+键 的多个字形放同一单元格）；没列出的自动合并
# 键：(归类, 取键分区, 名称, 键)
GROUP_MEANING = {
    ("偏僻", "特殊", "草", "C"): "草字头族：共字头 / 草字头异形 / 一横三竖（“草”）",
    ("偏僻", "特殊", "右", "Y"): "开口朝右的框 / 右字头（“右”）",
    ("偏僻", "特殊", "足", "Z"): "足字底 / 捷字右旁（“足”）",
    ("偏旁", "本音", "耳", "E"): "软耳刀（左 ⻖ / 右 ⻏）、硬耳刀（“耳”）",
    ("偏旁", "特殊", "文", "W"): "文字头、反文旁、折文、敲字旁、折文变体（“文”）",
    ("偏旁", "特殊", "下", "X"): "朝下开口的框（含附形，“下”）",
}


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


def merge_rows(rs, kind, zone):
    """同 名称+键 的字形合并进第一列同一单元格（像笔画区竖=丨　𠄌 那样）。"""
    merged = []
    idx = {}
    for x in rs:
        k = (x["name"], x["key"])
        if k not in idx:
            y = dict(x)
            y["_items"] = [x]
            idx[k] = y
            merged.append(y)
        else:
            idx[k]["_items"].append(x)
    for y in merged:
        its = y.pop("_items")
        if len(its) == 1:
            continue
        y["glyph"] = "　".join(i["glyph"] for i in its)
        y["meaning"] = GROUP_MEANING.get((kind, zone, y["name"], y["key"])) or auto_merge_meaning(its, y["name"])
        y["count"] = sum(i["count"] for i in its)
        reasons = list(dict.fromkeys(i["reason"] for i in its))
        y["reason"] = "；".join(reasons)
        nob = [i["glyph"] for i in its if i.get("noblock")]
        if nob:
            y["reason"] += f"；其中 {'、'.join(nob)} 为字典行不作块"
        if "examples" in y:
            exs = []
            for i in its:
                for e in i.get("examples", []):
                    if e not in exs:
                        exs.append(e)
            y["examples"] = exs[:6]
    return merged


# ---------------------------------------------------------------- 数据载入
blocks = B.read_tsv(B.BLOCK_TSV)
char_rows = B.read_tsv(B.CHAR_TSV)
char_by = {r["字"]: r for r in char_rows}

levels = {}
for _ln in (ROOT / "tools/data/8105.tsv").read_text(encoding="utf-8").splitlines()[1:]:
    if _ln.strip():
        _lv, _ch = _ln.split("\t")[:2]
        levels[_ch] = int(_lv)


def compute_usage():
    """8105 字首选拆解提示里每字形的 用字数 与 例字。
    用字数＝该字形作为首块或尾块出现的字数（同字只算一次；不算它自己；中间块不计；不分级）。"""
    order, level = B.load_8105()
    forms = B.load_ids()
    base_keys, base_self, rad_keys, pp_keys, block_name, name_py, char_rows = B.load_tables()
    bihua_codes, _ = B.load_bihua(char_rows)
    lv1 = {c for c in order if level[c] == 1}
    coder = B.Coder(forms, base_keys, rad_keys, pp_keys, lv1, B.load_no_block_common())
    ctx = B.make_hint_ctx(char_rows, block_name, name_py, level)
    base_rows = {r["字"]: r for r in char_rows if r["规则"] == "自身拆法"}
    use = Counter()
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
            if len(examples[g]) < 6:
                examples[g].append(ch)
    return use, examples, coder


use, examples, coder = compute_usage()

# ---------------------------------------------------------------- 笔画区
STROKES = ["横", "竖", "撇", "捺", "折", "钩", "点"]
STROKE_GLYPH_ORDER = {
    "横": ["一"],
    "竖": ["丨", "𠄌"],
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


def stroke_rows():
    """返回 [(字形, 意思, 名称, 键, 名音)]；字形按 STROKE_GLYPH_ORDER 排，同一笔画的各种写法一格放一起。"""
    rows_out = []
    stroke_blocks = [r for r in blocks if r["归类"] == "笔画块"]
    for nm in STROKES:
        mine = [r for r in stroke_blocks if r["名称"] == nm]
        if not mine:
            continue
        key = mine[0]["键"]
        have = {r["字形"] for r in mine}
        glyphs = []
        for g in STROKE_GLYPH_ORDER[nm]:
            if g == "㇀" or g in have:      # ㇀（提）不单列行，是撇的写法之一
                glyphs.append(g + STROKE_LABEL.get(g, ""))
        rows_out.append(("　".join(glyphs), STROKE_MEANING[nm], nm, key, mine[0]["名音"]))
    return rows_out


# ---------------------------------------------------------------- 取键说明
def key_reason(r):
    qk, basis = r["取键"], r["依据"].strip()
    if qk == "本音":
        note = "本音" if not basis else f"本音：{basis}"
    elif qk == "近似":
        note = f"近似：{basis}" if basis else f"近似：按「{r['名称']}」取键"
    elif qk == "方向":
        note = f"方向：{basis}" if basis else f"方向：按「{r['名称']}」取键"
    else:
        note = f"自定义：{basis}" if basis else "自定义"
    return note


ZONE_NAME = {"本音": "本音", "近似": "特殊", "方向": "特殊", "自定义": "特殊"}
KIND_NAME = {"偏僻块": "偏僻", "偏旁块": "偏旁", "整字块": "整字"}
KIND_TITLE = {"偏僻": "偏僻块", "偏旁": "偏旁块", "整字": "整字块"}


def make_item(r, kind):
    g, nm = r["字形"], r["名称"]
    name_py = r["名音"].split("；")[0]
    return {
        "glyph": g,
        "meaning": meaning_of(g, nm, kind),
        "name": nm, "key": r["键"],
        "name_py": name_py,
        "orig_py": name_py if g == nm else glyph_reading(g),
        "count": use.get(g, 0),
        "reason": key_reason(r),
        "noblock": r["作块"] != "是",
        "from_table": True,
        "examples": examples.get(g, []),
        "sort_py": strip_marks(r["名音"].split("；")[0]),
    }


rows = {"本音": {"偏僻": [], "偏旁": [], "整字": []}, "特殊": {"偏僻": [], "偏旁": [], "整字": []}}
shuangyin = [r for r in blocks if r["并收键"].strip()]

for r in blocks:
    kind = KIND_NAME.get(r["归类"])
    if kind is None:      # 笔画块 → 笔画区
        continue
    if r["并收键"].strip():   # 双音区
        continue
    zone = ZONE_NAME[r["取键"]]
    rows[zone][kind].append(make_item(r, kind))

# 整字块：本音区 → 常见块池（用字数多→少，只列前 TOP_N）；特殊取键区 → 全列（含 0 字）
listed_glyphs = {r["字形"] for r in blocks}
common_pool = rows["本音"]["整字"]
# 一级整取块（一级字里被当块用、但不在块表的）
for c, n in use.items():
    if levels.get(c) == 1 and c not in listed_glyphs:
        common_pool.append({
            "glyph": c, "meaning": f"「{c}」字本身", "name": c,
            "key": coder.py_key(c), "name_py": valid_py(tone_py(c)) or DASH,
            "orig_py": glyph_reading(c), "count": n,
            "reason": "一级整取（按本音取声母键）", "sort_py": strip_marks(valid_py(tone_py(c)) or ""),
        })
common_pool.sort(key=lambda x: (-x["count"], x["sort_py"], x["glyph"]))
TOP_N = 40
common_top = common_pool[:TOP_N]
# 同桌合并：前 40 里出现的 名称+键，块表里同 名称+键 的其他字形（如 衣 的 衣字底写法 𧘇）一并展示
_top_keys = {(x["name"], x["key"]) for x in common_top}
mates = [x for x in common_pool[TOP_N:] if x.get("from_table") and (x["name"], x["key"]) in _top_keys]
# 块表里登记、但用字数为 0 的整字块也列出
zero_listed = [x for x in common_pool[TOP_N:] if x.get("from_table") and x["count"] == 0 and x not in mates]
common_show = merge_rows(common_top + mates + zero_listed, "整字", "本音")

for z in rows:
    for k in ("偏僻", "偏旁"):
        rows[z][k].sort(key=lambda x: (x["key"], x["sort_py"], -x["count"], x["glyph"]))
    rows[z]["整字"].sort(key=lambda x: (x["key"], x["sort_py"], -x["count"], x["glyph"]))

# ---------------------------------------------------------------- 写文件
out = []
out.append("# 富贵码 · 块查询表\n")
out.append("> 纯查询表，给人查阅；数据只来自两本真源（`docs/09-块体系/块表.tsv`）+ 生成器实拆统计。**要改块，改块表再重跑脚本，不要手改本文件。**\n")
out.append("> **每张表从左往右读**：字形长什么样 → 它是什么意思 → 叫什么 → 按哪个键 → 读音 → 为什么按这个键 → 用得多不多。\n")
out.append("> · **字形**＝拆字时真正出现的字形；**意思**＝这个字形是什么偏旁 / 什么字。")
out.append("> · **名称**＝给这块起的叫法（取键按它的读音声母）；**名音**＝名称的带调拼音（块表「名音」列，唯一读音真源）。")
out.append("> · **字音**＝这块字形本身当字读时的带调拼音；「—」表示不是字或没有读音。")
out.append("> · **用字数**＝8105 字首选拆解提示里，该字形作为首块或尾块出现的字数（同字只算一次；不算它自己；中间块不计；不分级）。")
out.append("> · **取键说明**：本音＝按名称读音声母取键；近似＝按第一眼像的字取键；方向＝开口框按开口方向；自定义＝自己定义；一级整取＝一级字没进块表、按本音取声母键；字典行不作块＝块表「作块=否」，只供查阅。")
out.append("> · 分区：**本音区**＝取键为本音的块；**特殊取键区**＝取键为近似 / 方向 / 自定义的块。每区依次 偏僻块 → 偏旁块 → 整字块。")
out.append("> · 排序：笔画区＝固定顺序 横 竖 撇 捺 折 钩 点；偏僻块 / 偏旁块＝键 A→Z，同键按名音，再按用字数多→少；整字块＝用字数多→少。")
out.append("> · 合并行：同一张表里 **名称+键相同** 的字形放在第一列同一格（用全角空格隔开），像笔画区的竖＝丨　𠄌 那样；用字数相加。\n")

out.append("## 笔画区\n")
out.append("> 七类笔画按固定顺序排：**横 竖 撇 捺 折 钩 点**。第一列是拆字字形（同一笔画的各种写法放一起），第二列是意思，第三列是笔画名。")
out.append("> 乙 不是笔画块：它就是一个字，按本音 yǐ 取键 `Y`，不在本区。\n")
out.append("| 字形（各种写法） | 意思 | 名称 | 键 | 名音 |")
out.append("|---|---|---|---|---|")
for glyphs, meaning, nm, key, py_ in stroke_rows():
    out.append(f"| {esc(glyphs)} | {esc(meaning)} | {esc(nm)} | {key} | {py_} |")


def emit_pp(zone):
    rs = merge_rows(rows[zone]["偏僻"], "偏僻", zone)
    out.append(f"### 1. 偏僻块（{len(rs)}）\n")
    if not rs:
        out.append("（无）\n")
        return
    out.append("| 字形 | 意思 | 名称 | 键 | 名音 | 字音 | 用字数 | 取键说明 | 例字 |")
    out.append("|---|---|---|---|---|---|---|---|---|")
    for x in rs:
        ex = "、".join(x["examples"][:5])
        out.append(f"| {esc(x['glyph'])} | {esc(x['meaning'])} | {esc(x['name'])} | {esc(x['key'])} | {x['name_py']} | {x['orig_py']} | {x['count']} | {esc(x['reason'])} | {esc(ex)} |")
    out.append("")


def emit_frac(zone):
    rs = merge_rows(rows[zone]["偏旁"], "偏旁", zone)
    out.append(f"### 2. 偏旁块（{len(rs)}）\n")
    if not rs:
        out.append("（无）\n")
        return
    out.append("| 字形 | 意思 | 名称 | 键 | 名音 | 字音 | 用字数 | 取键说明 |")
    out.append("|---|---|---|---|---|---|---|---|")
    for x in rs:
        out.append(f"| {esc(x['glyph'])} | {esc(x['meaning'])} | {esc(x['name'])} | {esc(x['key'])} | {x['name_py']} | {x['orig_py']} | {x['count']} | {esc(x['reason'])} |")
    out.append("")


def emit_common(rs, title, intro=None):
    out.append(title)
    if intro:
        out.append(intro + "\n")
    out.append("| 字形 | 意思 | 名称 | 键 | 名音 | 字音 | 用字数 | 取键说明 |")
    out.append("|---|---|---|---|---|---|---|---|")
    for x in rs:
        out.append(f"| {esc(x['glyph'])} | {esc(x['meaning'])} | {esc(x['name'])} | {esc(x['key'])} | {x['name_py']} | {esc(x['orig_py'])} | {x['count']} | {esc(x['reason'])} |")
    out.append("")


out.append("\n## 一、本音区\n")
out.append("> 按名称读音的声母取键的块（取键=本音）。\n")
emit_pp("本音")
emit_frac("本音")
emit_common(common_show, f"### 3. 整字块（共 {len(common_pool)} 个；展示用字数前 {len(common_top)} 个 + 同桌合并字形 {len(mates)} 个 + 零次块 {len(zero_listed)} 个）\n",
            f"> 按用字数从多到少取前 {TOP_N}（同字数按名音排），同桌（名称+键相同）的字形并入同格；块表里登记但用字数为 0 的也列出。其余 {len(common_pool) - len(common_top) - len(mates) - len(zero_listed)} 个是常见字 / 一级整取块，按本音取声母键，不一一列出。")

out.append("\n## 二、特殊取键区\n")
out.append("> 不按名称读音取键的块：取键=近似（像某字）、方向（开口框按开口方向）、自定义。\n")
emit_pp("特殊")
emit_frac("特殊")
emit_common(rows["特殊"]["整字"], f"### 3. 整字块（{len(rows['特殊']['整字'])}）\n",
            "> 整字块里取键不是本音的块（如 豸→犬 `Q`、尢→尤 `Y`、毋→母 `M`、曰→日 `R`）；用字数为 0 的也列出。")

out.append("\n## 三、双音区\n")
out.append("> 块表「并收键」非空的多音两收块：主键用主读音、并收键用次读音，两个键都收。长 不算双音（只留 cháng→I）。\n")
out.append("| 字形 | 意思 | 名称 | 键 | 名音 | 说明 |")
out.append("|---|---|---|---|---|---|")
for r in shuangyin:
    g, nm = r["字形"], r["名称"]
    pys = r["名音"].split("；")
    main_py = pys[0] if pys else ""
    sec_py = pys[1] if len(pys) > 1 else ""
    out.append(f"| {esc(g)} | {esc(meaning_of(g, nm, '整字'))} | {esc(nm)} | {esc(r['键'])} | {main_py} | 多音两收·主键（{sec_py} 并行 → {esc(r['并收键'])}） |")
    out.append(f"| {esc(g)} | {esc(meaning_of(g, nm, '整字'))} | {esc(nm)} | {esc(r['并收键'])} | {sec_py} | 多音两收·并收键（主键 {esc(r['键'])}） |")
out.append("")

out_path = ROOT / "块查询表.md"
out_path.write_text("\n".join(out) + "\n", encoding="utf-8")
zsum = "；".join(f"{z}区 偏僻 {len(rows[z]['偏僻'])} / 偏旁 {len(rows[z]['偏旁'])} / 整字 {len(rows[z]['整字'])}" for z in ("本音", "特殊"))
print(f"笔画区 {len(STROKES)} 类；{zsum}；本音整字共 {len(common_pool)}；本音整字 前{len(common_top)}+同桌{len(mates)}+零次{len(zero_listed)}；双音 {len(shuangyin)} 块")