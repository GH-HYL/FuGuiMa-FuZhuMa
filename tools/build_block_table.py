#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 docs/基本块对照表.md（纯查询表：常见 / 偏僻 / 部首，近似关联项排在一起）。"""
import re
from pathlib import Path
from pypinyin import lazy_pinyin

ROOT = Path(__file__).resolve().parent.parent


def tsv(fn):
    lines = (ROOT / fn).read_text(encoding="utf-8").splitlines()
    head = lines[0].split("\t")
    return [dict(zip(head, l.split("\t"))) for l in lines[1:] if l.strip()]


def py(ch):
    r = lazy_pinyin(ch)
    return r[0] if r else ""


def esc(x):
    return x.replace("|", "\\|").strip()


def clean(s):
    """查询表只留规则/叫法/例字，不留日期、批次、旧码沿革。"""
    s = s.strip()
    s = re.sub(r"（[^）]*(19|20)\d{2}-\d{2}-\d{2}[^）]*）", "", s)
    s = re.sub(r"(19|20)\d{2}-\d{2}-\d{2}[^；，。）]*", "", s)
    s = re.sub(r"第\s*\d+\s*批[^：:；，。]*[：:，]?", "", s)
    s = re.sub(r"用户定[：:，]?", "", s)
    s = re.sub(r"(已定|定)[：:]", "", s)
    s = re.sub(r"（[^）]*(旧|作废|批|定)[^）]*）", "", s)
    s = re.sub(r"；?旧\s*[^；。]*作废", "", s)
    s = re.sub(r"^[；，：\s]+|[；，\s]+$", "", s)
    return s


base = tsv("docs/07-基础拆解字/基础拆解字表.tsv")
rad = tsv("docs/06-偏旁命名/偏旁命名表.tsv")
pp = tsv("docs/06-偏旁命名/偏僻部件表.tsv")

out = [
    "# 富贵码 · 基本块对照表\n",
    "> 纯查询表：块 → 键，分三类不重复收录；相近/同族的块排在一起。\n",
    "> 备注：**近似取值** = 不按本音，按第一眼像的字取键；**特殊命名** = 本音不是这个、或有本音但咱们改叫别的名（如开口框叫上下左右）；**本音使用** = 按该块/偏旁名自己的读音声母取键。\n",
]

# 一、常见基本块：按读音排序，同音相邻
common = sorted((r for r in base if r["类别"] == "整字单位"),
                key=lambda r: (r["全拼"], r["块键"], r["基础字"]))
out.append(f"## 一、常见基本块（{len(common)}）\n")
out.append("| 块 | 键 | 读音 | 备注 |\n|---|---|---|---|")
for r in common:
    out.append(f"| {esc(r['基础字'])} | {esc(r['块键'])} | {esc(r['全拼'])} | 本音使用 |")

# 二、偏僻基本块：同叫法/同族相邻
pp_family = {"草": 0, "足": 1, "右": 2, "叉": 3}
pp.sort(key=lambda r: (pp_family.get(r["名称"], 9), py(r["名称"]), py(r["部件"]), r["小鹤键"]))
out.append(f"\n## 二、偏僻基本块（{len(pp)}）\n")
out.append("| 部件 | 叫法 | 键 | 读音 | 备注 |\n|---|---|---|---|---|")
for r in pp:
    way = r["方式"].strip()
    basis = clean(r["依据（像什么）"])
    comp, name = r["部件"], r["名称"]
    if way.startswith("近似"):
        note = f"近似取值：{basis}"
        gp = py(comp)
        if gp and gp != py(name):
            note += f"；特殊命名：本音 {gp}，改叫「{name}」"
    elif ("本音" in way) or ("读音" in way):
        note = f"本音使用：{basis}"
    else:
        note = f"特殊命名（自己定义自己）：{basis}"
    if r["例字"].strip():
        note += f"；例字：{r['例字'].strip()}"
    out.append(f"| {esc(comp)} | {esc(name)} | {esc(r['小鹤键'])} | {esc(r['全拼'])} | {esc(note)} |")

# 三、部首基本块：方框/草/水/人/手/心/足走/口 这些近似族排一起，其余按名称读音
box_order = ["凵", "冂", "⺆", "彐", "⺕", "ユ", "匚", "匸", "彑", "㐄"]
family_groups = [
    ("box", box_order),
    ("grass", ["艹", "艸", "廾", "卄", "卌", "䒑", "龷", "艹"]),
    ("water", ["水", "氵", "氺", "冫", "灬"]),
    ("people", ["人", "亻", "入", "彳"]),
    ("hand", ["手", "扌", "龵"]),
    ("heart", ["心", "忄", "㣺", "⺗"]),
    ("foot", ["足", "⻊", "𧾷", "走", "辶", "辵"]),
    ("mouth", ["口", "囗"]),
]


def rad_sort_key(r):
    g, nm = r["偏旁"], r["名称"]
    for i, (_, members) in enumerate(family_groups):
        if g in members:
            return (i, members.index(g), "")
    return (len(family_groups), py(nm), py(g))


rad.sort(key=rad_sort_key)
stroke_names = {"横", "竖", "撇", "捺", "折"}
direction_names = {"上", "下", "左", "右"}
out.append(f"\n## 三、部首基本块（{len(rad)}）\n")
out.append("| 偏旁 | 名称 | 键 | 读音 | 备注 |\n|---|---|---|---|---|")
for r in rad:
    g, nm = r["偏旁"], r["名称"]
    body = clean(re.sub(r"^#\d+\s*", "", r["备注"].strip()))
    gp, np_ = py(g), py(nm)
    has_own = bool(gp) and gp != g and g.isalpha() and not ("⺀" <= g <= "⿿")
    if nm in stroke_names:
        note = f"特殊命名（笔画名）：叫「{nm}」"
    elif nm in direction_names and g in box_order:
        note = f"特殊命名（开口框按方向）：叫「{nm}」"
    elif has_own and gp != np_:
        note = f"近似取值：按「{nm}」取键（原字形读 {gp}）"
    else:
        note = "本音使用"
    out.append(f"| {esc(g)} | {esc(nm)} | {esc(r['小鹤键'])} | {esc(r['全拼'])} | {esc(note)} |")

(ROOT / "docs/基本块对照表.md").write_text("\n".join(out) + "\n", encoding="utf-8")
print(f"常见 {len(common)} / 偏僻 {len(pp)} / 部首 {len(rad)}")