#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 基础块表.md（仓库根目录，纯查询表；给人查阅）。

版式（用户定）：
- 开头「笔画区」：七类笔画按固定顺序 横 → 竖 → 撇 → 捺 → 折 → 钩 → 点；一行一类，字形列放同一笔画的各种写法。
  乙 不是笔画块（它就是一个字，按本音 yǐ 取块键 Y），不进笔画区。
- 之后分两大类（靠大标题区分）：
  **特殊处理区**（不按名称读音取键：近似像某字 / 开口框按方向 / 自定义）与
  **原名区**（按名称读音声母取键，没做近似）；
  每区依次三张表：偏僻块 → 部首块 → 常见块。
- 末尾：**双音区**（一字两键，暂存待定）与 **待处理区**。
- 列语义固定：组件（拆字真正出现的字形）→ 意思（是什么偏旁/什么字）→ 名称 → 键 → 名称读音（带调）→ 原字形读音（带调）→ 次数 → 取键说明（→ 例字）。
  「名称」即原来的第二列；取键按名称读音的声母。
  所有读音一律带声调拼音；「名称读音」是名称的读音，「原字形读音」是字形本身当字读时的音，不混用。
- 排序：笔画区按固定顺序；偏僻块 / 部首块 按 键 A→Z → 名称读音 → 次数多→少 → 字形；
  常见块 按 次数多→少 → 读音 → 字形。
- 准入：只收 8105 字实际拆字结果里出现过的块（按生成器真拆解统计出现次数，0 次的块不列；笔画区除外）。
"""
import re
import unicodedata
from collections import Counter
from pathlib import Path
import sys

from pypinyin import lazy_pinyin, pinyin, Style

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_codes as B  # 真源读取 + 实际用块统计都走生成器

# 带声调拼音：多音字按表里的「全拼」选读音；例外人工定
TONE_OVERRIDE = {"毌": "guàn", "子": "zǐ", "了": "liǎo", "的": "dí"}
PY_RE = re.compile(r"^[a-zāáǎàōóǒòēéěèīíǐìūúǔùǖǘǚǜüńňǹḿ]+$")


def py(ch):
    r = lazy_pinyin(ch)
    return r[0] if r else ""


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
    """带调拼音 → 无声调 ASCII（ü → u），用于排序 / 声母比较。"""
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if not unicodedata.combining(c)).replace("ü", "u").lower()


def toned_from(ch, raw):
    """表里的「全拼」列有带调的也有不带调的 → 统一转成带声调拼音；转不出 → —。"""
    s = (raw or "").strip()
    if s and not s.isascii():          # 已带调（草 cǎo）
        return s if valid_py(s) else DASH
    if s:                              # 不带调（草 cao）→ 按原拼选定读音再加调
        r = valid_py(tone_py(ch, s))
        if r:
            return r
    return valid_py(tone_py(ch)) or DASH


def name_reading(ch, raw):
    """名称读音（带调）：生僻字标音表优先，其次 全拼 列 / pypinyin。"""
    return pin_map.get(ch) or toned_from(ch, raw)


def exp_key(pinyin_str):
    """拼音 → 小鹤键（zh/ch/sh 用 V/I/U，其余取首字母大写）。"""
    p = (pinyin_str or "").strip().lower()
    if not p:
        return ""
    if p.startswith("zh"):
        return "V"
    if p.startswith("ch"):
        return "I"
    if p.startswith("sh"):
        return "U"
    return p[0].upper()


def esc(x):
    return str(x).replace("|", "\\|").strip()


DASH = "—"

# 组件的白话意思（第二列）：说清这是什么偏旁 / 什么字；没有收录的字形回退成「X」字本身
MEANING = {
    # 特殊处理区 · 偏僻块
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
    # 特殊处理区 · 部首块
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
    # 原名区及附形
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


def meaning_of(glyph, name):
    """第二列「意思」：优先用白话说明；没有收录的字形回退成「X」字本身。"""
    if glyph in MEANING:
        return MEANING[glyph]
    return f"「{name}」字本身"


# 合并行时的意思（同 名称+键 的多个组件放同一单元格）；没列出的自动合并
GROUP_MEANING = {
    ("偏僻", "特殊", "草", "C"): "草字头族：共字头 / 草字头异形 / 一横三竖（“草”）",
    ("偏僻", "特殊", "右", "Y"): "开口朝右的框 / 右字头（“右”）",
    ("偏僻", "特殊", "足", "Z"): "足字底 / 捷字右旁（“足”）",
    ("部首", "原名", "耳", "E"): "软耳刀（左 ⻖ / 右 ⻏）、硬耳刀（“耳”）",
    ("部首", "特殊", "文", "W"): "文字头、反文旁、折文、敲字旁、折文变体（“文”）",
    ("部首", "特殊", "下", "X"): "朝下开口的框（含附形，“下”）",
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
    """同 名称+键 的组件合并进第一列同一单元格（像笔画区竖=丨　𠄌 那样）。"""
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
        origs = list(dict.fromkeys(i["orig_py"] for i in its if i["orig_py"] != DASH))
        y["orig_py"] = "；".join(origs) if origs else DASH
        reasons = list(dict.fromkeys(i["reason"] for i in its))
        y["reason"] = "；".join(reasons)
        if "examples" in y:
            exs = []
            for i in its:
                e = i.get("examples", "")
                if e and e not in exs:
                    exs.append(e)
            y["examples"] = "　".join(exs)
    return merged


# ---------------------------------------------------------------- 数据载入
base = B.read_tsv(B.BASE_TSV)
rad = B.read_tsv(B.RAD_TSV)
pp = B.read_tsv(B.PP_TSV)
base_by = {r["基础字"]: r for r in base}
rad_glyphs = {r["偏旁"] for r in rad}

levels = {}
for _ln in (ROOT / "tools/data/8105.tsv").read_text(encoding="utf-8").splitlines()[1:]:
    if _ln.strip():
        _lv, _ch = _ln.split("\t")[:2]
        levels[_ch] = int(_lv)

pin_map = {}
_pin_tsv = ROOT / "tools/data/生僻字标音.tsv"
if _pin_tsv.exists():
    for _ln in _pin_tsv.read_text(encoding="utf-8").splitlines()[1:]:
        _p = _ln.split("\t")
        if len(_p) >= 2 and _p[0].strip() and _p[1].strip():
            pin_map[_p[0].strip()] = _p[1].strip()


def compute_usage():
    """8105 字实际拆字里每块出现次数（用生成器真字形；拆解提示里非 BMP 字形会被空格屏蔽，不能直接数提示文本）。"""
    order, level = B.load_8105()
    forms = B.load_ids()
    base_keys, base_self, _, rad_keys, pp_keys = B.load_tables()
    lv1 = {c for c in order if level[c] == 1}
    coder = B.Coder(forms, base_keys, rad_keys, pp_keys, lv1, B.load_no_block_common())
    hint_raw = {}
    for line in B.OUT_HINTS_FULL.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        ch, rest = line.split("\t", 1)
        hint_raw[ch] = rest.split(" ")[0]
    use = Counter()
    for ch in order:
        if ch in B.OVERRIDES:
            gl = list(B.OVERRIDE_GLYPH.get(ch) or B.OVERRIDE_DISP.get(ch, ch))
        elif ch in base_self:
            gl = list(hint_raw.get(ch, ""))
        else:
            blocks, _, _ = coder.analyse(ch)
            if not blocks:
                continue
            blocks = B.trim_stroke_tail(blocks)
            gl = [b[0] for b in blocks]      # 连中间块一起算（中间块也真当块用，如 唐=广+肀+口 的 肀）
        for g in gl:
            if g.strip():
                use[g] += 1
    return use, coder


use, coder = compute_usage()

# ---------------------------------------------------------------- 笔画区
# 七类笔画，固定这个顺序：横 → 竖 → 撇 → 捺 → 折 → 钩 → 点
STROKES = ["横", "竖", "撇", "捺", "折", "钩", "点"]
STROKE_PY = {"横": "héng", "竖": "shù", "撇": "piě", "捺": "nà", "折": "zhé", "钩": "gōu", "点": "diǎn"}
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
    """返回 [(组件, 意思, 名称, 键, 读音)]；组件按 STROKE_GLYPH_ORDER 排，同一笔画的各种写法一格放一起。"""
    rows = []
    for nm in STROKES:
        mine = [r for r in rad if r["名称"] == nm]
        key = mine[0]["小鹤键"] if mine else ""
        have = {("㇏" if (r["偏旁"] == "捺" and nm == "捺") else r["偏旁"]) for r in mine}  # 偏旁列的「捺」是占位名，实际字形是 ㇏
        glyphs = []
        for g in STROKE_GLYPH_ORDER[nm]:
            if g == "㇀" or g in have:      # ㇀（提）不在偏旁表，是撇的写法之一
                glyphs.append(g + STROKE_LABEL.get(g, ""))
        rows.append(("　".join(glyphs), STROKE_MEANING[nm], nm, key, STROKE_PY[nm]))
    return rows


# ---------------------------------------------------------------- 分区判定 / 取键说明
box_order = ["凵", "冂", "⺆", "彐", "⺕", "匚", "匸", "彑", "㐄"]
direction_names = {"上", "下", "左", "右"}
special_approx = {
    "龺": "近似：像「十」取键",
    "覀": "近似：像「西」取键",
    "襾": "近似：像「西」取键",
}
# 耳刀类本身就是按名称「耳」取键，不属于近似/特殊处理
ear_normal = {"阝", "卩", "⻏", "⻖"}


def rad_reason(r, key, orig_py, override_from=None):
    """部首块 → (取键说明, 区)  区：特殊 / 原名"""
    g, nm = r["偏旁"], r["名称"]
    if override_from is not None:      # 基础表键优先（巳/士）
        return f"本音（基础表键优先：基础表块键 {key}，偏旁表原记 {override_from}）", "原名"
    if nm == "耳" and g in ear_normal:
        return "本音", "原名"
    if g in special_approx:
        return special_approx[g], "特殊"
    if nm in direction_names and g in box_order:
        return f"开口框按方向：开口朝{nm} → 叫「{nm}」", "特殊"
    gp = strip_marks(orig_py) if orig_py != DASH else ""
    if gp and exp_key(gp) != key:
        return f"近似：按「{nm}」取键", "特殊"
    return "本音", "原名"


def pp_is_char(r):
    c, way = r["部件"], r["方式"].strip()
    return (c in levels) or (not way.startswith("近似"))


def pp_pinyin(r):
    """偏僻块的原字形读音（带调）；不是字或读不出 → —。"""
    c = r["部件"]
    if c in pin_map:
        return pin_map[c]
    if pp_is_char(r):
        return valid_py(tone_py(c, r["全拼"])) or DASH
    return DASH


def pp_reason(r, nm_plain):
    """偏僻块 → (取键说明, 区)"""
    way = r["方式"].strip()
    basis = r["依据（像什么）"].strip()
    comp, name = r["部件"], r["名称"]
    if comp == "㐄":
        return "开口框按方向：朝右开口 → 叫「右」", "特殊"
    if way.startswith("近似（本音就是五）"):
        return f"本音：{basis}", "原名"
    if way.startswith("近似"):
        note = f"近似：{basis}"
        gp = py(comp)
        if gp and gp != comp and gp != nm_plain:
            note += f"；改叫「{name}」"
        return note, "特殊"
    if way.startswith("自定义"):
        return f"自定义：{basis}", "原名"
    return f"本音：{basis}", "原名"


def rad_orig_py(g, nm, nm_py):
    """部首块的原字形读音（带调）；名称就是字形本身时与名称读音一致；读不出 → —。"""
    if g == nm:
        return nm_py
    if g in pin_map:
        return pin_map[g]
    return valid_py(tone_py(g)) or DASH


def block_sort_key(key, name_plain, count, glyph):
    """偏僻块 / 部首块统一行序：键 A→Z → 名称读音 → 次数多→少 → 字形。"""
    return (key, name_plain, -count, glyph)


# ---------------------------------------------------------------- 拼表
rows = {"特殊": {"偏僻": [], "部首": []}, "原名": {"偏僻": [], "部首": []}}

# 偏僻块
for r in pp:
    comp = r["部件"]
    if use.get(comp, 0) <= 0:
        continue
    nm = r["名称"]
    nm_py = name_reading(nm, r["全拼"])
    note, z = pp_reason(r, strip_marks(nm_py))
    rows[z]["偏僻"].append({
        "glyph": comp, "meaning": meaning_of(comp, nm), "name": nm, "key": r["小鹤键"],
        "name_py": nm_py, "sort_py": strip_marks(nm_py),
        "orig_py": pp_pinyin(r),
        "count": use[comp], "reason": note,
        "examples": r["例字"].strip(),
    })
for z in rows:
    rows[z]["偏僻"].sort(key=lambda x: block_sort_key(x["key"], x["sort_py"], x["count"], x["glyph"]))

# 部首块（去掉笔画名行；只用实际出现过的）
for r in rad:
    g, nm = r["偏旁"], r["名称"]
    if nm in STROKES:      # 笔画 → 笔画区，不进部首块
        continue
    if use.get(g, 0) <= 0:
        continue
    key = r["小鹤键"]
    plain = r["全拼"]
    override_from = None
    bp = base_by.get(g)
    if bp and bp["块键"] != key:
        override_from = key
        key = bp["块键"]
        nm = (bp.get("名称") or "").strip() or g
        plain = bp["全拼"] if nm == g else None
    nm_py = name_reading(nm, plain)
    orig_py = rad_orig_py(g, nm, nm_py)
    reason, z = rad_reason(r, key, orig_py, override_from)
    rows[z]["部首"].append({
        "glyph": g, "meaning": meaning_of(g, nm), "name": nm, "key": key,
        "name_py": nm_py, "sort_py": strip_marks(nm_py),
        "orig_py": orig_py,
        "count": use[g], "reason": reason,
    })

# 纯偏旁形附形（8105 拆字里用不到、次数为 0）仍列部首块：
# 有同名同键同区主行的并进同一格；没有主形的单列，次数记 0。
for r in rad:
    g, nm = r["偏旁"], r["名称"]
    if nm in STROKES or use.get(g, 0) > 0:
        continue
    key = r["小鹤键"]
    plain = r["全拼"]
    override_from = None
    bp = base_by.get(g)
    if bp and bp["块键"] != key:
        override_from = key
        key = bp["块键"]
        nm = (bp.get("名称") or "").strip() or g
        plain = bp["全拼"] if nm == g else None
    nm_py = name_reading(nm, plain)
    orig_py = rad_orig_py(g, nm, nm_py)
    reason, z = rad_reason(r, key, orig_py, override_from)
    item = {
        "glyph": g, "meaning": meaning_of(g, nm), "name": nm, "key": key,
        "name_py": nm_py, "sort_py": strip_marks(nm_py),
        "orig_py": orig_py, "count": 0, "reason": reason,
    }
    rows[z]["部首"].append(item)

for z in rows:
    rows[z]["部首"].sort(key=lambda x: block_sort_key(x["key"], x["sort_py"], x["count"], x["glyph"]))

# 常见块（整字单位、不在偏旁表；双音 → 双音区，不在这里）
# 当块名称≠基础字（近似名/别名，如 豸→犬 Q）或块键≠本字读音声母 → 归特殊处理区，即使 0 次也列出（保证 特殊处理区 查得到）
shuangyin = set(B.MULTI_BLOCK_KEYS)
common_pool = []
common_special = []
for r in base:
    ch = r["基础字"]
    if r["类别"] != "整字单位" or ch in rad_glyphs or ch in shuangyin:
        continue
    py_plain = strip_marks(r["全拼"])
    nm = (r.get("名称") or "").strip() or ch      # 当块名称（近似名/别名）；空＝基础字本身
    is_special = (nm != ch) or (r["块键"] != exp_key(py_plain))
    if use.get(ch, 0) <= 0 and not is_special:
        continue
    nm_py = name_reading(nm, r["全拼"] if nm == ch else None)
    orig_py = toned_from(ch, r["全拼"])
    item = {
        "ch": ch, "meaning": f"「{ch}」字本身" + ("" if nm == ch else f"（近似叫「{nm}」）"), "name": nm,
        "key": r["块键"], "py": nm_py, "orig_py": orig_py, "count": use.get(ch, 0),
        "note": "本音" if (not is_special or nm == ch) else f"近似：按「{nm}」取键",
        "sort_py": strip_marks(nm_py),
    }
    (common_special if is_special else common_pool).append(item)
common_pool.sort(key=lambda x: (-x["count"], x["sort_py"], x["ch"]))
common_special.sort(key=lambda x: block_sort_key(x["key"], x["sort_py"], x["count"], x["ch"]))
# 一级整取块（一级字里被当块用的；不在三张表的）
listed = {r["基础字"] for r in base} | {r["部件"] for r in pp} | rad_glyphs
for c in use:
    if levels.get(c) == 1 and c not in listed:
        py_plain = py(c)
        common_pool.append({
            "ch": c, "meaning": f"「{c}」字本身", "name": c,
            "key": coder.py_key(c), "py": valid_py(tone_py(c)) or DASH, "orig_py": valid_py(tone_py(c)) or DASH,
            "count": use[c], "note": "一级整取（按本音取声母键）", "sort_py": py_plain,
        })
common_pool.sort(key=lambda x: (-x["count"], x["sort_py"], x["ch"]))
TOP_N = 40
common_top = common_pool[:TOP_N]

# 双音区（一字两键，暂存）
SHUANGYIN_ROWS = [
    ("曾", "C", "céng", "多音两收·首选（zēng 并行 → Z）"),
    ("曾", "Z", "zēng", "多音两收·并行"),
    ("重", "V", "zhòng", "多音两收·首选（chóng 并行 → I）"),
    ("重", "I", "chóng", "多音两收·并行"),
    ("乐", "L", "lè", "多音两收·首选（yuè 并行 → Y）"),
    ("乐", "Y", "yuè", "多音两收·并行"),
]
DAICHULI_ROWS = [
    ("𧘇", "衣", "Y", "yī", "只在 衣、辰 的拆字里出现（衣字底写法）；待讨论：是否单列成块"),
]

# ---------------------------------------------------------------- 写文件
out = []
out.append("# 富贵码 · 基础块表\n")
out.append("> 纯查询表：**只收 8105 字实际拆字结果里当块用过的块**（脚本按生成器实际拆解统计出现次数；纯偏旁形附形即使 0 次也列出——有同键主形并入同格，无主形单列并记 0 次；笔画区除外）。\n")
out.append("> **每张表从左往右读**：组件长什么样 → 它是什么意思 → 叫什么 → 按哪个键 → 读音 → 为什么按这个键 → 用得多不多。\n")
out.append("> · **组件**＝拆字时真正出现的字形；**意思**＝这个组件是什么偏旁/什么字。")
out.append("> · **名称**＝咱们给这块起的叫法（取键就按它的读音声母）；**名称读音**＝名称的带调拼音。")
out.append("> · **原字形读音**＝这块字形本身当字读时的带调拼音；「—」表示不是字或没有读音。")
out.append("> · **次数**＝8105 字拆字结果里当块出现的次数（首块、中间块、尾块都算）。")
out.append("> · **取键说明**：近似＝按第一眼像的字取键；开口框按方向；自定义＝自己定义自己；本音＝按名称读音声母取键；一级整取＝常见字不在三张表、按本音取声母键。")
out.append("> · 分区：**特殊处理区**＝不按名称读音取键的块；**原名区**＝按名称读音声母取键的块。每区依次 偏僻块 → 部首块 → 常见块。")
out.append("> · 部首块只收本身不是完整字的偏旁形；本身就是一个完整字的块（如 寸/白/大/耳/父/虫/口/木/日/月/水/火/手）一律归常见块（基础块），不列部首块。")
out.append("> · 排序：笔画区＝固定顺序 横 竖 撇 捺 折 钩 点；偏僻块 / 部首块＝键 A→Z，同键按名称读音，再按次数多→少；常见块＝次数多→少。")
out.append("> · 合并行：同一张表里 **名称+键相同** 的组件放在第一列同一格（用全角空格隔开），像笔画区的竖＝丨　𠄌 那样；次数相加。\n")

out.append("## 笔画区\n")
out.append("> 七类笔画按固定顺序排：**横 竖 撇 捺 折 钩 点**。第一列是拆字组件（同一笔画的各种写法放一起），第二列是意思，第三列是笔画名。")
out.append("> 乙 不是笔画块：它就是一个字，按本音 yǐ 取块键 `Y`，不在本区。\n")
out.append("| 组件（各种写法） | 意思 | 名称 | 键 | 名称读音 |\n|---|---|---|---|---|")
for glyphs, meaning, nm, key, py_ in stroke_rows():
    out.append(f"| {esc(glyphs)} | {esc(meaning)} | {esc(nm)} | {key} | {py_} |")

out.append("\n## 一、特殊处理区\n")
out.append("> 不按名称读音取键的块：近似像某字、开口框按方向、自定义。\n")


def emit_pp(zone):
    rs = merge_rows(rows[zone]["偏僻"], "偏僻", zone)
    out.append(f"### 1. 偏僻块（{len(rs)}）\n")
    if not rs:
        out.append("（无）\n")
        return
    out.append("| 组件 | 意思 | 名称 | 键 | 名称读音 | 原字形读音 | 次数 | 取键说明 | 例字 |")
    out.append("|---|---|---|---|---|---|---|---|---|")
    for x in rs:
        out.append(f"| {esc(x['glyph'])} | {esc(x['meaning'])} | {esc(x['name'])} | {esc(x['key'])} | {x['name_py']} | {x['orig_py']} | {x['count']} | {esc(x['reason'])} | {esc(x['examples'])} |")
    out.append("")


def emit_rad(zone):
    rs = merge_rows(rows[zone]["部首"], "部首", zone)
    out.append(f"### 2. 部首块（{len(rs)}）\n")
    if not rs:
        out.append("（无）\n")
        return
    out.append("| 组件 | 意思 | 名称 | 键 | 名称读音 | 原字形读音 | 次数 | 取键说明 |")
    out.append("|---|---|---|---|---|---|---|---|")
    for x in rs:
        out.append(f"| {esc(x['glyph'])} | {esc(x['meaning'])} | {esc(x['name'])} | {esc(x['key'])} | {x['name_py']} | {x['orig_py']} | {x['count']} | {esc(x['reason'])} |")
    out.append("")


def emit_common(rs, with_intro=None):
    if with_intro:
        out.append(with_intro + "\n")
    out.append("| 组件 | 意思 | 名称 | 键 | 名称读音 | 原字形读音 | 次数 | 说明 |")
    out.append("|---|---|---|---|---|---|---|---|")
    for x in rs:
        out.append(f"| {esc(x.get('glyph', x['ch']))} | {esc(x['meaning'])} | {esc(x['name'])} | {esc(x['key'])} | {x['py']} | {x.get('orig_py', DASH)} | {x['count']} | {esc(x['note'])} |")
    out.append("")


emit_pp("特殊")
emit_rad("特殊")
emit_common(
    common_special,
    f"### 3. 常见块（{len(common_special)}）\n\n"
    "> 基础表（整字单位）里带当块名称（近似名/别名）或块键不按本字读音声母的块（如 豸→犬 `Q`、尢→尤 `Y`、毋→母 `M`、曰→日 `R`）；次数为 0 的也列出。",
)

out.append("## 二、原名区\n")
out.append("> 按名称读音的声母取键（没做近似）的块。\n")
emit_pp("原名")
emit_rad("原名")
emit_common(
    common_top,
    f"### 3. 常见块（共 {len(common_pool)} 个，只展示前 {len(common_top)} 个）\n\n"
    f"> 按 8105 拆字里当块出现的次数从多到少取前 {TOP_N}（同次数按读音排）。其余 {len(common_pool) - len(common_top)} 个都是常见字 / 一级整取块，按本音取声母键，不一一列出。",
)

out.append("## 三、双音区（暂存，待定）\n")
out.append("> 一字两键的多音块：先单独放在这里，后面再看怎么处理。长 不算双音（只留 cháng→I）。\n")
out.append("| 组件 | 意思 | 名称 | 键 | 名称读音 | 说明 |\n|---|---|---|---|---|---|")
for ch, k, pn, note in SHUANGYIN_ROWS:
    out.append(f"| {esc(ch)} | 「{esc(ch)}」字本身 | {esc(ch)} | {esc(k)} | {pn} | {esc(note)} |")

out.append("\n## 四、待处理区\n")
out.append("> 还没定归属的零散块，后面再讨论。\n")
out.append("| 组件 | 意思 | 名称 | 键 | 名称读音 | 说明 |\n|---|---|---|---|---|---|")
for c, nm, k, pn, note in DAICHULI_ROWS:
    out.append(f"| {esc(c)} | {esc(MEANING.get(c, f'「{nm}」字本身'))} | {esc(nm)} | {esc(k)} | {pn} | {esc(note)} |")

out_path = ROOT / "基础块表.md"
out_path.write_text("\n".join(out) + "\n", encoding="utf-8")
print(f"笔画区 {len(STROKES)} 类；特殊处理区 偏僻 {len(rows['特殊']['偏僻'])} / 部首 {len(rows['特殊']['部首'])} / 常见 {len(common_special)}；"
      f"原名区 偏僻 {len(rows['原名']['偏僻'])} / 部首 {len(rows['原名']['部首'])} / 常见 共{len(common_pool)}（列 {len(common_top)}）；"
      f"双音 {len(SHUANGYIN_ROWS) // 2} 块；待处理 {len(DAICHULI_ROWS)}")