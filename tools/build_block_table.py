#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 docs/基础块表.md（纯查询表）。

版式（2026-12-25 第 70 批 · 用户定，重排）：
- 开头「笔画区」：七类笔画按固定顺序 横 → 竖 → 撇 → 捺 → 折 → 钩 → 点；一行一类，字形列放同一笔画的各种写法。
  乙 不是笔画块（它就是一个字，按本音 yǐ 取块键 Y），不进笔画区。
- 之后分两大类（靠大标题区分）：
  **特殊处理区**（不按名称读音取键：近似像某字 / 开口框按方向 / 自定义）与
  **原名区**（按名称读音声母取键，没做近似）；
  每区依次三张表：偏僻块 → 部首块 → 常见块。
- 末尾：**双音区**（一字两键，暂存待定）与 **待处理区**。
- 列语义固定：字形 → 名称 → 键 → 名称读音（带调）→ 原字形读音（带调）→ 次数 → 取键说明（→ 例字）。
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
# 七类笔画，固定这个顺序（第70批用户定：横 → 竖 → 撇 → 捺 → 折 → 钩 → 点）
STROKES = ["横", "竖", "撇", "捺", "折", "钩", "点"]
STROKE_PY = {"横": "héng", "竖": "shù", "撇": "piě", "捺": "nà", "折": "zhé", "钩": "gōu", "点": "diǎn"}
STROKE_GLYPH_ORDER = {
    "横": ["一"],
    "竖": ["丨"],
    "撇": ["丿", "㇀", "彡"],
    "捺": ["㇏"],
    "折": ["乛", "𠃍", "㇇", "⺄", "𠃊", "𠄌", "𠃋", "𡿨", "㇅", "𠃌", "ㄣ", "𠄎", "𤴔"],
    "钩": ["乚", "亅", "㇂"],
    "点": ["丶", "丷", "⺍"],
}
STROKE_LABEL = {"丷": "（两点）", "⺍": "（三点）", "亅": "（竖钩）", "㇂": "（斜钩）", "㇀": "（提）", "彡": "（三撇）"}


def stroke_rows():
    """返回 [(笔画名, 键, 读音, 字形串)]；字形按 STROKE_GLYPH_ORDER 排，同一笔画的各种写法一格放一起。"""
    rows = []
    for nm in STROKES:
        mine = [r for r in rad if r["名称"] == nm]
        key = mine[0]["小鹤键"] if mine else ""
        have = {("㇏" if (r["偏旁"] == "捺" and nm == "捺") else r["偏旁"]) for r in mine}  # 偏旁列的「捺」是占位名，实际字形是 ㇏
        glyphs = []
        for g in STROKE_GLYPH_ORDER[nm]:
            if g == "㇀" or g in have:      # ㇀（提）不在偏旁表，是撇的写法之一
                glyphs.append(g + STROKE_LABEL.get(g, ""))
        rows.append((nm, key, STROKE_PY[nm], "　".join(glyphs)))
    return rows


# ---------------------------------------------------------------- 分区判定 / 取键说明
box_order = ["凵", "冂", "⺆", "彐", "⺕", "匚", "匸", "彑", "㐄"]
direction_names = {"上", "下", "左", "右"}
special_approx = {
    "⻏": "近似：右耳刀按「耳」取键",
    "⻖": "近似：左耳刀按「耳」取键",
    "龺": "近似：像「十」取键",
    "覀": "近似：像「西」取键",
}


def rad_reason(r, key, orig_py, override_from=None):
    """部首块 → (取键说明, 区)  区：特殊 / 原名"""
    g, nm = r["偏旁"], r["名称"]
    if override_from is not None:      # 基础表键优先（巳/士）
        return f"本音（基础表键优先：基础表块键 {key}，偏旁表原记 {override_from}）", "原名"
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
        "glyph": comp, "name": nm, "key": r["小鹤键"],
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
        nm = g
        plain = bp["全拼"]
    nm_py = name_reading(nm, plain)
    orig_py = rad_orig_py(g, nm, nm_py)
    reason, z = rad_reason(r, key, orig_py, override_from)
    rows[z]["部首"].append({
        "glyph": g, "name": nm, "key": key,
        "name_py": nm_py, "sort_py": strip_marks(nm_py),
        "orig_py": orig_py,
        "count": use[g], "reason": reason,
    })
for z in rows:
    rows[z]["部首"].sort(key=lambda x: block_sort_key(x["key"], x["sort_py"], x["count"], x["glyph"]))

# 常见块（整字单位、不在偏旁表；双音 → 双音区，不在这里；键就是自己读音的声母 → 原名区）
shuangyin = set(B.MULTI_BLOCK_KEYS)
common_pool = []
for r in base:
    ch = r["基础字"]
    if r["类别"] != "整字单位" or ch in rad_glyphs or ch in shuangyin:
        continue
    if use.get(ch, 0) <= 0:
        continue
    py_plain = r["全拼"]
    nm_py = name_reading(ch, py_plain)
    common_pool.append({
        "ch": ch, "key": r["块键"], "py": nm_py,
        "count": use[ch], "note": "本音", "sort_py": strip_marks(nm_py),
    })
# 一级整取块（一级字里被当块用的；不在三张表的）
listed = {r["基础字"] for r in base} | {r["部件"] for r in pp} | rad_glyphs
for c in use:
    if levels.get(c) == 1 and c not in listed:
        py_plain = py(c)
        common_pool.append({
            "ch": c, "key": coder.py_key(c), "py": valid_py(tone_py(c)) or DASH,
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
out.append("> 纯查询表：**只收 8105 字实际拆字结果里当块用过的块**（脚本按生成器实际拆解统计出现次数；出现 0 次的不列，笔画区除外）。\n")
out.append("> **每张表从左往右读**：块长什么样 → 叫什么 → 按哪个键 → 读音 → 为什么按这个键 → 用得多不多。\n")
out.append("> · **名称**＝咱们给这块起的叫法（取键就按它的读音声母）；**名称读音**＝名称的带调拼音。")
out.append("> · **原字形读音**＝这块字形本身当字读时的带调拼音；「—」表示不是字或没有读音。")
out.append("> · **次数**＝8105 字拆字结果里当块出现的次数（首块、中间块、尾块都算）。")
out.append("> · **取键说明**：近似＝按第一眼像的字取键；开口框按方向；自定义＝自己定义自己；本音＝按名称读音声母取键；一级整取＝常见字不在三张表、按本音取声母键。")
out.append("> · 分区：**特殊处理区**＝不按名称读音取键的块；**原名区**＝按名称读音声母取键的块。每区依次 偏僻块 → 部首块 → 常见块。")
out.append("> · 排序：笔画区＝固定顺序 横 竖 撇 捺 折 钩 点；偏僻块 / 部首块＝键 A→Z，同键按名称读音，再按次数多→少；常见块＝次数多→少。\n")

out.append("## 笔画区\n")
out.append("> 七类笔画按固定顺序排：**横 竖 撇 捺 折 钩 点**。第一列是笔画名，最后一列一格放同一笔画的各种写法（原字形）。")
out.append("> 乙 不是笔画块：它就是一个字，按本音 yǐ 取块键 `Y`，不在本区。\n")
out.append("| 笔画 | 键 | 读音 | 字形（各种写法） |\n|---|---|---|---|")
for nm, key, py_, glyphs in stroke_rows():
    out.append(f"| {nm} | {key} | {py_} | {esc(glyphs)} |")

out.append("\n## 一、特殊处理区\n")
out.append("> 不按名称读音取键的块：近似像某字、开口框按方向、自定义。\n")


def emit_pp(zone):
    rs = rows[zone]["偏僻"]
    out.append(f"### 1. 偏僻块（{len(rs)}）\n")
    if not rs:
        out.append("（无）\n")
        return
    out.append("| 部件 | 名称 | 键 | 名称读音 | 原字形读音 | 次数 | 取键说明 | 例字 |")
    out.append("|---|---|---|---|---|---|---|---|")
    for x in rs:
        out.append(f"| {esc(x['glyph'])} | {esc(x['name'])} | {esc(x['key'])} | {x['name_py']} | {x['orig_py']} | {x['count']} | {esc(x['reason'])} | {esc(x['examples'])} |")
    out.append("")


def emit_rad(zone):
    rs = rows[zone]["部首"]
    out.append(f"### 2. 部首块（{len(rs)}）\n")
    if not rs:
        out.append("（无）\n")
        return
    out.append("| 偏旁 | 名称 | 键 | 名称读音 | 原字形读音 | 次数 | 取键说明 |")
    out.append("|---|---|---|---|---|---|---|")
    for x in rs:
        out.append(f"| {esc(x['glyph'])} | {esc(x['name'])} | {esc(x['key'])} | {x['name_py']} | {x['orig_py']} | {x['count']} | {esc(x['reason'])} |")
    out.append("")


def emit_common(rs, with_intro=None):
    if with_intro:
        out.append(with_intro + "\n")
    out.append("| 块 | 键 | 读音 | 次数 | 说明 |")
    out.append("|---|---|---|---|---|")
    for x in rs:
        out.append(f"| {esc(x['ch'])} | {esc(x['key'])} | {x['py']} | {x['count']} | {esc(x['note'])} |")
    out.append("")


emit_pp("特殊")
emit_rad("特殊")
out.append("### 3. 常见块（0）\n")
out.append("（无）\n")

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
out.append("> 一字两键的多音块：先单独放在这里，后面再看怎么处理。长 按第 65 批不算双音（只留 cháng→I）。\n")
out.append("| 块 | 键 | 读音 | 说明 |\n|---|---|---|---|")
for ch, k, pn, note in SHUANGYIN_ROWS:
    out.append(f"| {esc(ch)} | {esc(k)} | {pn} | {esc(note)} |")

out.append("\n## 四、待处理区\n")
out.append("> 还没定归属的零散块，后面再讨论。\n")
out.append("| 部件 | 名称 | 键 | 名称读音 | 说明 |\n|---|---|---|---|---|")
for c, nm, k, pn, note in DAICHULI_ROWS:
    out.append(f"| {esc(c)} | {esc(nm)} | {esc(k)} | {pn} | {esc(note)} |")

out_path = ROOT / "docs/基础块表.md"
out_path.write_text("\n".join(out) + "\n", encoding="utf-8")
print(f"笔画区 {len(STROKES)} 类；特殊处理区 偏僻 {len(rows['特殊']['偏僻'])} / 部首 {len(rows['特殊']['部首'])}；"
      f"原名区 偏僻 {len(rows['原名']['偏僻'])} / 部首 {len(rows['原名']['部首'])} / 常见 共{len(common_pool)}（列 {len(common_top)}）；"
      f"双音 {len(SHUANGYIN_ROWS) // 2} 块；待处理 {len(DAICHULI_ROWS)}")