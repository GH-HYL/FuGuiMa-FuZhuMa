#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 docs/基础块表.md（纯查询表）。

版式（2026-12-25 第 65 批 · 用户定）：
- 开头「笔画区」：笔画特殊展示——第一列是笔画名（横竖撇捺折勾点），字形列一个单元格放同一笔画的所有写法；
- 之后分两大类（靠大标题区分）：
  **特殊处理区**（不按块名读音取键：近似像某字 / 改叫 / 笔画名 / 方向）与
  **原名区**（按块名读音声母取键，没做近似）；
  每区依次三张表：偏僻块 → 部首块 → 常见块。
- 末尾：**双音区**（一字两键，暂存待定）与 **待处理区**。
- 准入：只收 8105 字实际拆字结果里出现过的块（按生成器真拆解统计出现次数，0 次的块不列；笔画区除外）。
"""
from collections import Counter
from pathlib import Path
import sys

from pypinyin import lazy_pinyin, pinyin, Style

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_codes as B  # 真源读取 + 实际用块统计都走生成器

# 带声调拼音：多音字按表里的「全拼」选读音；例外人工定
TONE_OVERRIDE = {"毌": "guàn"}


def py(ch):
    r = lazy_pinyin(ch)
    return r[0] if r else ""


def tone_py(ch, plain=None):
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
            gl = [blocks[0][0]] + ([blocks[-1][0]] if len(blocks) > 1 else [])
        for g in gl:
            if g.strip():
                use[g] += 1
    return use, coder


use, coder = compute_usage()

# ---------------------------------------------------------------- 笔画区
STROKES = ["横", "竖", "撇", "点", "捺", "折", "勾"]
STROKE_EXTRA = {"撇": ["㇀（提）"], "折": ["㇂（斜钩）"]}
STROKE_LABEL = {"丷": "（两点）", "⺍": "（三点）", "亅": "（竖钩）", "彡": "（三撇）"}


def stroke_rows():
    rows = []
    for nm in STROKES:
        mine = [r for r in rad if r["名称"] == nm]
        key = mine[0]["小鹤键"] if mine else ""
        glyphs = []
        for r in mine:
            g = r["偏旁"]
            if g == nm and nm == "捺":  # 偏旁列的「捺」是占位名，实际字形是 ㇏
                g = "㇏"
            glyphs.append(g + STROKE_LABEL.get(g, ""))
        glyphs += [x for x in STROKE_EXTRA.get(nm, []) if x not in glyphs]
        rows.append((nm, key, "　".join(glyphs)))
    return rows


# ---------------------------------------------------------------- 分区判定
box_order = ["凵", "冂", "⺆", "彐", "⺕", "匚", "匸", "彑", "㐄"]
direction_names = {"上", "下", "左", "右"}
special_approx = {
    "⻏": "近似取值：右耳刀按近似字叫「耳」",
    "⻖": "近似取值：左耳刀按近似字叫「耳」",
    "龺": "近似取值：按近似字「十」取键",
    "覀": "近似取值：像「西」就叫西",
}


def rad_zone_note(r):
    """部首块：返回 (备注, 区)   区：特殊 / 原名"""
    g, nm, key = r["偏旁"], r["名称"], r["小鹤键"]
    bp = base_by.get(g)
    if bp and bp["块键"] != key:
        return "本音使用（基础表键优先）", "原名"
    if g in special_approx:
        return special_approx[g], "特殊"
    if g == nm:                     # 字就是它自己（如 长/么）：按表里选定的读音 → 本音
        return "本音使用", "原名"
    if nm in direction_names and g in box_order:
        return f"特殊命名（开口框按方向）：叫「{nm}」", "特殊"
    gp = py(g)
    if gp and gp != g and gp.isascii() and exp_key(gp) != key:
        return f"近似取值：按「{nm}」取键（原字形读 {gp}）", "特殊"
    return "本音使用", "原名"


def pp_is_char(r):
    c, way = r["部件"], r["方式"].strip()
    return (c in levels) or (not way.startswith("近似"))


def pp_pinyin(r):
    c = r["部件"]
    if c in pin_map:
        return pin_map[c]
    if pp_is_char(r):
        return tone_py(c, r["全拼"])
    return "—"


def pp_zone_note(r):
    """偏僻块：返回 (备注, 区)"""
    way = r["方式"].strip()
    basis = r["依据（像什么）"].strip()
    comp, name = r["部件"], r["名称"]
    if comp in ("凹", "凸"):
        return f"本音使用（自己定义自己）：{basis}", "原名"
    if way.startswith("近似（本音就是五）"):
        return f"本音使用：{basis}", "原名"
    if comp == "㐄":
        return "特殊命名（开口框按方向）：朝右开口→「右」", "特殊"
    if way.startswith("近似"):
        note = f"近似取值：{basis}"
        gp = py(comp)
        if gp and gp != comp and gp != py(name):
            note += f"；特殊命名：改叫「{name}」"
        return note, "特殊"
    return f"本音使用：{basis}", "原名"


# ---------------------------------------------------------------- 拼表
rows = {"特殊": {"偏僻": [], "部首": [], "常见": []},
        "原名": {"偏僻": [], "部首": [], "常见": []}}

# 偏僻块
pp_family = {"草": 0, "足": 1, "右": 2, "叉": 3}
for r in sorted(pp, key=lambda r: (pp_family.get(r["名称"], 9), py(r["名称"]), py(r["部件"]), r["小鹤键"])):
    comp = r["部件"]
    if use.get(comp, 0) <= 0:
        continue
    note, z = pp_zone_note(r)
    if r["例字"].strip():
        note += f"；例字：{r['例字'].strip()}"
    rows[z]["偏僻"].append((comp, r["名称"], r["小鹤键"], r["全拼"], pp_pinyin(r), note))

# 部首块（去掉笔画名行；只用实际出现过的）
family_groups = [
    ("box", box_order),
    ("grass", ["艹", "艸", "廾", "卄", "䒑", "龷", "艹"]),
    ("water", ["水", "氵", "氺", "冫", "灬"]),
    ("people", ["人", "亻", "入", "彳"]),
    ("hand", ["手", "扌", "龵"]),
    ("heart", ["心", "忄", "㣺", "⺗"]),
    ("foot", ["足", "⻊", "𧾷", "走", "辶", "辵"]),
    ("mouth", ["口", "囗"]),
    ("show", ["示", "礻"]),
    ("food", ["食", "饣", "飠"]),
    ("jade", ["玉", "王", "⺩"]),
    ("cloth", ["衣", "衤"]),
    ("silk", ["糸", "纟", "糹"]),
]


def rad_sort_key(r):
    g, nm = r["偏旁"], r["名称"]
    k = py(nm)
    for i, (_, members) in enumerate(family_groups):
        if g in members:
            return (i, k, g)
    return (len(family_groups), k, g)


for r in sorted(rad, key=rad_sort_key):
    g, nm = r["偏旁"], r["名称"]
    if nm in STROKES:      # 笔画 → 笔画区，不进部首块
        continue
    if use.get(g, 0) <= 0:
        continue
    note, z = rad_zone_note(r)
    key = r["小鹤键"]
    bp = base_by.get(g)
    if bp and bp["块键"] != key:
        key = bp["块键"]
        nm = g
        r = dict(r, 全拼=bp["全拼"])
    rows[z]["部首"].append((g, nm, key, r["全拼"], note))

# 常见块（整字单位、不在偏旁表；双音 → 双音区，不在这里；键就是自己读音的声母 → 原名区）
shuangyin = set(B.MULTI_BLOCK_KEYS)
common_all = [r for r in base if r["类别"] == "整字单位" and r["基础字"] not in rad_glyphs]
common_used = []
for r in common_all:
    ch = r["基础字"]
    if use.get(ch, 0) <= 0 or ch in shuangyin:
        continue
    common_used.append(r)
    rows["原名"]["常见"].append((ch, r["块键"], r["全拼"], tone_py(ch, r["全拼"]), use[ch], "本音使用"))

# 一级整取块（一级字里被当块用的；不在三张表的）
listed = {r["基础字"] for r in base} | {r["部件"] for r in pp} | rad_glyphs
lv1_whole = [c for c in use if levels.get(c) == 1 and c not in listed]
common_pool = [(r["基础字"], r["块键"], r["全拼"], tone_py(r["基础字"], r["全拼"]), use[r["基础字"]], "本音使用")
               for r in common_used]
for c in lv1_whole:
    common_pool.append((c, coder.py_key(c), py(c), tone_py(c), use[c], "一级整取（按本音取声母键）"))
common_pool.sort(key=lambda x: (-x[4], x[2], x[0]))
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
    ("𧘇", "衣", "Y", "只在 衣、辰 的拆字里出现（衣字底写法）；待讨论：是否单列成块"),
]

# ---------------------------------------------------------------- 写文件
out = []
out.append("# 富贵码 · 基础块表\n")
out.append("> 纯查询表：**只收 8105 字实际拆字结果里当块用过的块**（脚本按生成器实际拆解统计出现次数；出现 0 次的不列）。")
out.append("> 版式：先「笔画区」（笔画特殊展示），后面两大类靠标题区分——**特殊处理区**（不按块名读音取键：近似像某字 / 改叫 / 笔画名 / 方向）与 **原名区**（按块名读音声母取键，没做近似）；每区依次三张表：偏僻块 → 部首块 → 常见块。末尾另有 **双音区**（一字两键，暂存待定）与 **待处理区**。")
out.append("> 备注里：**近似取值** = 不按本音、按第一眼像的字取键；**特殊命名** = 按笔画名 / 开口框按方向 / 咱们改叫别的名；**本音使用** = 按该块名自己的读音声母取键。\n")

out.append("## 笔画区\n")
out.append("> 笔画特殊展示：第一列是笔画名（不列字块），第三列一格放同一笔画的各种写法（原字形）。\n")
out.append("| 笔画 | 键 | 字形 |\n|---|---|---|")
for nm, key, glyphs in stroke_rows():
    out.append(f"| {nm} | {key} | {esc(glyphs)} |")

out.append("\n## 一、特殊处理区\n")
out.append("> 不按块名读音取键的块：近似像某字、咱们改叫别的名、按笔画名/开口框方向叫的。\n")


def emit_pp(zone):
    rs = rows[zone]["偏僻"]
    out.append(f"### 1. 偏僻块（{len(rs)}）\n")
    if not rs:
        out.append("（无）\n")
        return
    out.append("| 部件 | 叫法 | 键 | 读音 | 拼音 | 备注 |\n|---|---|---|---|---|---|")
    for c, nm, k, rd, pn, note in rs:
        out.append(f"| {esc(c)} | {esc(nm)} | {esc(k)} | {esc(rd)} | {esc(pn)} | {esc(note)} |")
    out.append("")


def emit_rad(zone):
    rs = rows[zone]["部首"]
    out.append(f"### 2. 部首块（{len(rs)}）\n")
    if not rs:
        out.append("（无）\n")
        return
    out.append("| 偏旁 | 名称 | 键 | 读音 | 备注 |\n|---|---|---|---|---|")
    for g, nm, k, rd, note in rs:
        out.append(f"| {esc(g)} | {esc(nm)} | {esc(k)} | {esc(rd)} | {esc(note)} |")
    out.append("")


def emit_common(zone):
    rs = rows[zone]["常见"]
    out.append(f"### 3. 常见块（{len(rs)}）\n")
    if not rs:
        out.append("（无）\n")
        return
    out.append("| 块 | 键 | 读音 | 拼音 | 次数 | 备注 |\n|---|---|---|---|---|---|")
    for ch, k, rd, pn, n, note in rs:
        out.append(f"| {esc(ch)} | {esc(k)} | {esc(rd)} | {esc(pn)} | {n} | {esc(note)} |")
    out.append("")


emit_pp("特殊")
emit_rad("特殊")
emit_common("特殊")

out.append("## 二、原名区\n")
out.append("> 按块名读音的声母取键（没做近似）的块。\n")
emit_pp("原名")
emit_rad("原名")

out.append(f"### 3. 常见块（共 {len(common_pool)} 个，只展示前 {len(common_top)} 个）\n")
out.append(f"> 这里只展示 {len(common_top)} 个：按 8105 拆字里当块出现次数取前 {TOP_N}。其余 {len(common_pool) - len(common_top)} 个都是常见字/一级整取块，按块名读音取声母键，不一一列出。\n")
out.append("| 块 | 键 | 读音 | 拼音 | 次数 | 备注 |\n|---|---|---|---|---|---|")
for ch, k, rd, pn, n, note in common_top:
    out.append(f"| {esc(ch)} | {esc(k)} | {esc(rd)} | {esc(pn)} | {n} | {esc(note)} |")

out.append("\n## 三、双音区（暂存，待定）\n")
out.append("> 一字两键的多音块：先单独放在这里，后面再看怎么处理。长 按第 65 批不算双音（只留 cháng→I）。\n")
out.append("| 块 | 键 | 拼音 | 备注 |\n|---|---|---|---|")
for ch, k, pn, note in SHUANGYIN_ROWS:
    out.append(f"| {esc(ch)} | {esc(k)} | {esc(pn)} | {esc(note)} |")

out.append("\n## 四、待处理区\n")
out.append("> 还没定归属的零散块，后面再讨论。\n")
out.append("| 部件 | 叫法 | 键 | 备注 |\n|---|---|---|---|")
for c, nm, k, note in DAICHULI_ROWS:
    out.append(f"| {esc(c)} | {esc(nm)} | {esc(k)} | {esc(note)} |")

out_path = ROOT / "docs/基础块表.md"
out_path.write_text("\n".join(out) + "\n", encoding="utf-8")
print(f"特殊处理区 偏僻 {len(rows['特殊']['偏僻'])} / 部首 {len(rows['特殊']['部首'])} / 常见 {len(rows['特殊']['常见'])}；"
      f"原名区 偏僻 {len(rows['原名']['偏僻'])} / 部首 {len(rows['原名']['部首'])} / 常见 共{len(common_pool)}（列 {len(common_top)}）；"
      f"双音 {len(SHUANGYIN_ROWS) // 2} 块；待处理 {len(DAICHULI_ROWS)}")