#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""富贵码 · 同音同码里的「骨架形近」重码对（只读统计）

何时用：排查同音同码重码族里是否混着「整个结构很像、只差一个组件」的形近字（如 赢/嬴、颖/颍、班/斑），
结果只供人工判断哪些字值得补第二套判断码；只读统计，不改码表。

背景：同音同码重码族里，有一类字是「整个结构很像、只差一个组件」，
比如 赢 / 嬴（都是 亡口月?凡 的架子，中间只差 贝 / 女，首选码同为 WF）。
这类重码是形状本身造成的，不是取码漏了信息。

客观口径（全部满足才算，避免把「换偏旁」的普通形声字算进来）：
1. 同一同音同码族：无声调音节相同 + 首选码（码表首行码）相同，且族内 ≥2 字；
2. 结构骨架相同：`tools/data/ids.txt` 的第一套 IDS 树，运算符与层级位置完全一致；
3. 只差一个叶子：叶子序列等长，且恰好 1 个位置不同；
4. 其余相同的叶子至少 min-shared 个（默认 2）：
   - 即整字至少 3 个组件里，除差异位外还有 ≥2 个组件完全相同；
   - 排除「艹+乙 / 艹+以」「木+乔 / 马+乔」这种只共用一个偏旁的两块形声字。
   `--min-shared 1` 会放宽到所有同骨架一叶之差的配对，数量会大很多，主要都是普通形声字。

用法：
  python tools/find_shape_twin_pairs_in_same_sound_same_code_groups.py
  python tools/find_shape_twin_pairs_in_same_sound_same_code_groups.py --min-shared 1
  python tools/find_shape_twin_pairs_in_same_sound_same_code_groups.py --tsv tools/reports/find_shape_twin_pairs_in_same_sound_same_code_groups.tsv
"""
from __future__ import annotations

import argparse
import collections
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate_code_table_and_write_eval_report import load_8105, load_scheme, norm_syl, DEFAULT_FUGUI
from fuguima_shared_config_and_tsv_io import DATA

IDS_PATH = DATA / "ids.txt"
IDEOGRAPHIC_DESC = "⿰⿱⿲⿳⿴⿵⿶⿷⿸⿹⿺⿻"


def parse_ids(s: str):
    """把 IDS 字符串解析成嵌套元组；解析失败返回 None。"""
    i = 0

    def rec():
        nonlocal i
        if i >= len(s):
            return None
        ch = s[i]
        if ch in IDEOGRAPHIC_DESC:
            i += 1
            n = 3 if ch in "⿲⿳" else 2
            subs = [rec() for _ in range(n)]
            if any(x is None for x in subs):
                return None
            return (ch, subs)
        i += 1
        if ch in "?？":
            return None
        return ch

    tree = rec()
    if tree is None or i != len(s):
        return None
    return tree


def shape_and_leaves(tree):
    """返回 (骨架签名, 叶子序列)。骨架签名保留运算符与嵌套位置，忽略叶子取值。"""
    if isinstance(tree, str):
        return ("L",), [tree]
    shapes = []
    leaves = []
    for child in tree[1]:
        s, l = shape_and_leaves(child)
        shapes.append(s)
        leaves.extend(l)
    return (tree[0], tuple(shapes)), leaves


def load_ids():
    """读 ids.txt 第一套拆法：字 -> IDS 字符串（去掉 [G]/[TJK] 等来源标签）。"""
    raw = {}
    for line in IDS_PATH.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        ch = parts[1].strip()
        if ch not in raw:
            raw[ch] = parts[2].strip().split("[")[0]
    return raw


def main():
    ap = argparse.ArgumentParser(description="同音同码里的骨架形近重码对（只读）")
    ap.add_argument("--min-shared", type=int, default=2,
                    help="差异位之外至少要有几个相同叶子（默认 2）")
    ap.add_argument("--tsv", default="", help="可选：把结果写到 TSV 路径")
    args = ap.parse_args()

    from pypinyin import lazy_pinyin

    rows = load_8105()
    order = [ch for lv, ch, idx in rows]
    level = {ch: lv for lv, ch, idx in rows}
    syl = {ch: norm_syl(lazy_pinyin(ch)[0]) for ch in order}
    primary, _ = load_scheme(DEFAULT_FUGUI)

    raw_ids = load_ids()
    roots = {}      # 字 -> 骨架签名
    leaves = {}     # 字 -> 叶子序列
    parse_fail = []
    for ch in order:
        tree = parse_ids(raw_ids.get(ch, ""))
        if tree is None:
            parse_fail.append(ch)
            continue
        roots[ch], leaves[ch] = shape_and_leaves(tree)

    # 同音同码族
    coll = collections.defaultdict(list)
    for ch in order:
        code = primary.get(ch)
        if code:
            coll[(syl[ch], code)].append(ch)
    families = {k: v for k, v in coll.items() if len(v) >= 2}
    fam_of = {ch: k for k, v in families.items() for ch in v}
    total_pairs = sum(len(v) * (len(v) - 1) // 2 for v in families.values())

    # 全 8105 按骨架分组，只平衡子序列接近的字
    by_shape = collections.defaultdict(list)
    for ch in order:
        if ch in roots:
            by_shape[roots[ch]].append(ch)

    hits = []
    for chars in by_shape.values():
        for i in range(len(chars)):
            for j in range(i + 1, len(chars)):
                a, b = chars[i], chars[j]
                if a not in fam_of or b not in fam_of or fam_of[a] != fam_of[b]:
                    continue
                la, lb = leaves[a], leaves[b]
                if len(la) != len(lb):
                    continue
                diff_pos = [k for k, (x, y) in enumerate(zip(la, lb)) if x != y]
                if len(diff_pos) != 1:
                    continue
                if len(la) - 1 < args.min_shared:
                    continue
                k = diff_pos[0]
                hits.append((a, b, fam_of[a], la, lb, k))

    hits.sort(key=lambda h: (h[2][0], h[2][1], h[0], h[1]))
    hit_chars = sorted({c for h in hits for c in h[:2]}, key=order.index)
    hit_fams = {h[2] for h in hits}

    print("== 同音同码 · 骨架形近重码（只读）==")
    print(f"数据：8105 字 {len(order)}；IDS 解析失败 {len(parse_fail)}"
          + (f"（{''.join(parse_fail[:10])}）" if parse_fail else ""))
    print(f"同音同码重码族 {len(families)} 个 / 同族字对 {total_pairs} 对")
    print(f"命中口径：同骨架、恰好 1 个叶子不同、其余相同叶子 ≥ {args.min_shared} 个")
    print(f"命中 {len(hits)} 对 / 涉及 {len(hit_chars)} 字 / {len(hit_fams)} 个重码族")
    lv_cnt = collections.Counter(level[c] for c in hit_chars)
    print(f"涉及字等级：一级 {lv_cnt.get(1, 0)}、二级 {lv_cnt.get(2, 0)}、三级 {lv_cnt.get(3, 0)}")
    print()
    print("字对\t音节\t首选码\t等级\t差异位置\t拆法")
    for a, b, (sy, code), la, lb, k in hits:
        print(f"{a}{b}\t{sy}\t{code.upper()}\t{level[a]}/{level[b]}\t第{k + 1}位\t"
              f"{''.join(la)} → {''.join(lb)}")

    if args.tsv:
        out = Path(args.tsv)
        out.parent.mkdir(parents=True, exist_ok=True)
        lines = ["字A\t字B\t音节\t首选码\t等级A\t等级B\t差异位置\t拆法A\t拆法B"]
        for a, b, (sy, code), la, lb, k in hits:
            lines.append(f"{a}\t{b}\t{sy}\t{code.upper()}\t{level[a]}\t{level[b]}\t{k + 1}\t"
                         f"{''.join(la)}\t{''.join(lb)}")
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"\n写出 {out}")


if __name__ == "__main__":
    main()