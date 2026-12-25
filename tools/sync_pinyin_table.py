#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""富贵码 · 生僻字标音表自动同步（tools/data/生僻字标音.tsv）

范围（都是「能是一个字的块」，且不是 8105 一级常用字）：
1. 基础拆解字表里当块名称（「名称」列，空＝基础字本身）是 8105 二/三级字的；
2. 偏僻部件表里当块名称（「名称」列）是成字块（在 8105 内，或 方式 不是「近似…」）且非一级的。
提示第三列注音是按「当块名称」拼的（如 豸 名称为 犬 → 注 犬，不注 豸），所以这里也按名称取。

规则：
- 表里已有的读音原样保留（人工改过不会被覆盖）；
- 缺的字用 pypinyin 带声调读音补齐（多音字例外写在 MANUAL_TONE）；
- 排序固定（拼音、字），产物字节稳定。

用法：python tools/sync_pinyin_table.py   （重建时由 rebuild.py 自动先跑）
"""
from __future__ import annotations

from pathlib import Path

from pypinyin import pinyin, Style

import fugui_lib as L

HEADER = ["字", "拼音", "备注"]
# pypinyin 首读音与表内取的读音不一致的多音字：人工定读音
MANUAL_TONE = {
    "艮": "gèn",
    "尢": "wāng",
}


def load_levels():
    return {ch: lv for lv, ch, _ in L.load_8105_order()}


def needed_chars():
    """返回 {字: 来源备注}（只收非一级常用字的成字块）。"""
    levels = load_levels()
    out = {}
    _, pp_rows = L.read_tsv(L.PP_TSV)
    for r in pp_rows:
        glyph, nm, way = r["部件"], (r.get("名称") or "").strip() or r["部件"], r["方式"].strip()
        is_char = (glyph in levels) or (not way.startswith("近似"))
        if is_char and levels.get(nm) != 1:
            out.setdefault(nm, "偏僻表")
    _, base_rows = L.read_tsv(L.BASE_TSV)
    for r in base_rows:
        nm = (r.get("名称") or "").strip() or r["基础字"]
        if nm in levels and levels[nm] != 1:
            out.setdefault(nm, "基础表")
    return out


def tone_of(ch: str) -> str:
    if ch in MANUAL_TONE:
        return MANUAL_TONE[ch]
    readings = pinyin(ch, style=Style.TONE, heteronym=True)[0]
    return readings[0] if readings else ""


def main():
    needed = needed_chars()
    existing = {}
    if L.PINYIN_TSV.exists():
        header, rows = L.read_tsv(L.PINYIN_TSV)
        if header != HEADER:
            raise SystemExit(f"[错误] {L.PINYIN_TSV} 表头应为 {HEADER}，实际 {header}")
        for r in rows:
            ch, py = r["字"].strip(), r["拼音"].strip()
            if len(ch) != 1 or not py:
                raise SystemExit(f"[错误] 标音表行非法：{r}")
            existing[ch] = dict(r)

    rows = []
    added = []
    for ch, src in needed.items():
        if ch in existing:
            rows.append(existing.pop(ch))
        else:
            py = tone_of(ch)
            if not py:
                raise SystemExit(f"[错误] 无法生成读音：{ch}（{src}）")
            rows.append({"字": ch, "拼音": py, "备注": f"{src}·自动"})
            added.append(f"{ch}{py}")
    # 旧表里已不在范围的字保留，避免丢人工记录
    rows.extend(existing.values())
    rows.sort(key=lambda r: (r["拼音"], r["字"]))
    L.write_tsv_atomic(L.PINYIN_TSV, HEADER, rows, newline="\n")
    print(f"生僻字标音表：{len(rows)} 条（新增 {len(added)}：{'、'.join(added) if added else '无'}）")


if __name__ == "__main__":
    main()