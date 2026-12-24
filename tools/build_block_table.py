#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 docs/基本块对照表.md（纯查询表：常见 / 偏僻 / 部首，近似关联项排在一起）。"""
from pathlib import Path
from pypinyin import lazy_pinyin, pinyin, Style

ROOT = Path(__file__).resolve().parent.parent


def tsv(fn):
    lines = (ROOT / fn).read_text(encoding="utf-8").splitlines()
    head = lines[0].split("\t")
    return [dict(zip(head, l.split("\t"))) for l in lines[1:] if l.strip()]


def py(ch):
    r = lazy_pinyin(ch)
    return r[0] if r else ""


# 带声调拼音：多音字按表里的「全拼」选读音；例外人工定
TONE_OVERRIDE = {"毌": "guàn"}


def tone_py(ch, plain=None):
    if ch in TONE_OVERRIDE:
        return TONE_OVERRIDE[ch]
    tones = pinyin(ch, style=Style.TONE, heteronym=True)[0]
    if plain:
        plains = pinyin(ch, style=Style.NORMAL, heteronym=True)[0]
        if plain in plains:
            return tones[plains.index(plain)]
    return tones[0] if tones else ""


def esc(x):
    return x.replace("|", "\\|").strip()


base = tsv("docs/07-基础拆解字/基础拆解字表.tsv")
rad = tsv("docs/06-偏旁命名/偏旁命名表.tsv")
pp = tsv("docs/06-偏旁命名/偏僻部件表.tsv")
base_by = {r["基础字"]: r for r in base}
rad_glyphs = {r["偏旁"] for r in rad}

# 8105 等级（1 一级常用 / 2 二级 / 3 三级）
levels = {}
for _ln in (ROOT / "tools/data/8105.tsv").read_text(encoding="utf-8").splitlines()[1:]:
    if _ln.strip():
        _lv, _ch = _ln.split("\t")[:2]
        levels[_ch] = int(_lv)

# 生僻字标音表（tools/data/生僻字标音.tsv）：字 -> 带调拼音
pin_tsv = ROOT / "tools/data/生僻字标音.tsv"
pin_map = {}
if pin_tsv.exists():
    for _ln in pin_tsv.read_text(encoding="utf-8").splitlines()[1:]:
        _p = _ln.split("\t")
        if len(_p) >= 2 and _p[0].strip() and _p[1].strip():
            pin_map[_p[0].strip()] = _p[1].strip()


def pp_is_char(r):
    """偏僻表的部件本身是不是一个正常能写的字。"""
    c, way = r["部件"], r["方式"].strip()
    return (c in levels) or (not way.startswith("近似"))


def pp_char_pinyin(r):
    c = r["部件"]
    if c in pin_map:
        return pin_map[c]
    if pp_is_char(r):
        return tone_py(c, r["全拼"])
    return "—"

out = [
    "# 富贵码 · 基本块对照表\n",
    "> 纯查询表：块 → 键，分三类不重复收录；相近/同族的块排在一起。同一字多音或别名并行时并列多行（标首选/备选）。\n",
    "> **真正参与拆分的基础块 = 常见基本块 + 偏僻基本块 + 已入基础表的基础部件。** 部首基本块（偏旁部首表）只是辅助查询用的字典，大部分偏旁并不当实际拆分块，平时拆字用不到它们；其中 **丷（两点）、⺍（三点）第 64 批已独立入基础表**（类别 基础部件，都叫「点」→ D），已在第三类里标注。\n",
    "> 备注：**近似取值** = 不按本音，按第一眼像的字取键；**特殊命名** = 本音不同、按笔画名、开口框按方向或咱们改叫别的名；**本音使用** = 按该块/偏旁名自己的读音声母取键。\n",
    "> **读音 / 拼音**：`读音` 是源表里的无声调全拼（查键/排序用）；`拼音` 是该块本身作为汉字时的带声调读音（常见基本块全标；偏僻基本块只标能成字的块，读法取自 `tools/data/生僻字标音.tsv`；不能成字的部件写 —）。部首基本块不设拼音列。\n",
]

# 一、常见基本块：整字单位，排除已在部首表出现的字；按读音排序
common = sorted((r for r in base if r["类别"] == "整字单位" and r["基础字"] not in rad_glyphs),
                key=lambda r: (r["全拼"], r["块键"], r["基础字"]))
common_note = {
    "孑": "近似取值：当块近似「子」取 Z",
    "孓": "近似取值：当块近似「子」取 Z",
    "乜": "近似取值：当块近似「也」取 Y",
    "戍": "近似取值：作块近似「戊」取 W",
    "戌": "近似取值：作块近似「戊」取 W",
}
out.append(f"## 一、常见基本块（{len(common)}）\n")
out.append("| 块 | 键 | 读音 | 拼音 | 备注 |\n|---|---|---|---|---|")
for r in common:
    out.append(f"| {esc(r['基础字'])} | {esc(r['块键'])} | {esc(r['全拼'])} | {esc(tone_py(r['基础字'], r['全拼']))} | {common_note.get(r['基础字'], '本音使用')} |")

# 二、偏僻基本块：同叫法/同族相邻
pp_family = {"草": 0, "足": 1, "右": 2, "叉": 3}
pp.sort(key=lambda r: (pp_family.get(r["名称"], 9), py(r["名称"]), py(r["部件"]), r["小鹤键"]))
out.append(f"\n## 二、偏僻基本块（{len(pp)}）\n")
out.append("| 部件 | 叫法 | 键 | 读音 | 拼音 | 备注 |\n|---|---|---|---|---|---|")
for r in pp:
    way = r["方式"].strip()
    basis = r["依据（像什么）"].strip()
    comp, name = r["部件"], r["名称"]
    if comp in ("凹", "凸"):
        note = f"本音使用（自己定义自己）：{basis}"
    elif way.startswith("近似（本音就是五）"):
        note = f"本音使用：{basis}"
    elif comp == "㐄":
        note = "特殊命名（开口框按方向）：朝右开口→「右」"
    elif way.startswith("近似"):
        note = f"近似取值：{basis}"
        gp = py(comp)
        if gp and gp != comp and gp != py(name):
            note += f"；特殊命名：改叫「{name}」"
    else:
        note = f"本音使用：{basis}"
    if r["例字"].strip():
        note += f"；例字：{r['例字'].strip()}"
    out.append(f"| {esc(comp)} | {esc(name)} | {esc(r['小鹤键'])} | {esc(r['全拼'])} | {esc(pp_char_pinyin(r))} | {esc(note)} |")

# 三、部首基本块：同族排一起；同字并行排一起；基础表键优先
box_order = ["凵", "冂", "⺆", "彐", "⺕", "匚", "匸", "彑", "㐄"]
family_groups = [
    ("box", box_order),
    ("grass", ["艹", "艸", "廾", "卄", "卌", "䒑", "龷", "艹"]),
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
parallel_glyphs = {"灬", "癶", "巛", "罒", "镸", "長", "长"}


def rad_sort_key(r):
    g, nm = r["偏旁"], r["名称"]
    base_key = py(g) if g in parallel_glyphs else py(nm)
    for i, (_, members) in enumerate(family_groups):
        if g in members:
            return (i, base_key, g, 0 if r["首选"] == "是" else 1)
    return (len(family_groups), base_key, g, 0 if r["首选"] == "是" else 1)


rad.sort(key=rad_sort_key)
stroke_names = {"横", "竖", "撇", "捺", "折"}
direction_names = {"上", "下", "左", "右"}
special_approx = {
    "⻏": "近似取值：右耳刀按近似字叫「耳」",
    "⻖": "近似取值：左耳刀按近似字叫「耳」",
    "龺": "近似取值：按近似字「十」取键",
    "覀": "近似取值：像「西」就叫西",
}
out.append(f"\n## 三、部首基本块（辅助查询，{len(rad)}）\n")
out.append("> 下面是偏旁部首的命名/键位查询，只作辅助；实际拆字以第一、二类的常见和偏僻基本块为准。例外：丷/⺍ 已入基础表（基础部件，都叫「点」→ D），见本类中标注。\n")
out.append("")
out.append("| 偏旁 | 名称 | 键 | 读音 | 备注 |\n|---|---|---|---|---|")
for r in rad:
    g, nm = r["偏旁"], r["名称"]
    key = r["小鹤键"]
    bp = base_by.get(g)
    if bp and bp["块键"] != key and g not in parallel_glyphs:
        key = bp["块键"]
        nm = g
        r["全拼"] = bp["全拼"]
        note = "本音使用（基础表键优先）"
    elif bp and bp.get("类别") == "基础部件":
        note = f"基础部件（已入基础表）：叫「{nm}」→ {key}"
    elif g == "𦍌":
        note = "第 64 批（用户定）：不像羊、不近似成羊；取消基础块资格，待部首表精简时本行删除（9 个 𦍌 字头字按两点 丷 拆）"
    elif nm in stroke_names:
        note = f"特殊命名（笔画名）：叫「{nm}」"
    elif nm in direction_names and g in box_order:
        note = f"特殊命名（开口框按方向）：叫「{nm}」"
    elif g in special_approx:
        note = special_approx[g]
    elif g == "镸":
        note = "本音使用（多音/别名并行）"
    else:
        gp, np_ = py(g), py(nm)
        if gp and gp != g and g.isalpha() and not ("⺀" <= g <= "⿿") and gp != np_:
            note = f"近似取值：按「{nm}」取键（原字形读 {gp}）"
        else:
            note = "本音使用"
    if g in parallel_glyphs:
        note += "；首选" if r["首选"] == "是" else "；备选"
    out.append(f"| {esc(g)} | {esc(nm)} | {esc(key)} | {esc(r['全拼'])} | {esc(note)} |")

(ROOT / "docs/基本块对照表.md").write_text("\n".join(out) + "\n", encoding="utf-8")
print(f"常见 {len(common)} / 偏僻 {len(pp)} / 部首 {len(rad)}")