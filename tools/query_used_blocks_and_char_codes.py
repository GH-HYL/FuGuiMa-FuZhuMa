#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""富贵码 · 实际拆解块查询（只读）

何时用：拆字/查码时用——查某个部件实际被哪些拆解块包含（按 --has 查、--list 看用量排行），
或查某个单字的码与拆解（--char）；只读，不改任何表。
查的是「拆字时真正用到的块」（来自 tools/chaifen/富贵码-拆解提示-三列.txt 的 8105 条拆解），
不是只查块表——很多一级整取块不在块表里但实际在拆字里当块用。

用法：
  python tools/query_used_blocks_and_char_codes.py --has 扌         # 实际用块里，IDS 含「扌」的块（含该块自身=扌）
  python tools/query_used_blocks_and_char_codes.py --has 手         # 换成部件「手」同理
  python tools/query_used_blocks_and_char_codes.py --list --top 30  # 实际用块按用字数 Top N
  python tools/query_used_blocks_and_char_codes.py --char 势         # 查单个字的码与拆解
"""
from __future__ import annotations

import argparse
import collections
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fuguima_shared_config_and_tsv_io as L


def load_ids() -> dict[str, str]:
    p = L.DATA / "ids.txt"
    out: dict[str, str] = {}
    if not p.exists():
        return out
    for line in p.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if len(parts) >= 3 and parts[1]:
            out.setdefault(parts[1], parts[2])
    return out


def load_hints():
    """解析三列拆解提示 → (rows[字]=(字形,码,名称), blocks[块]=用字数, where[块]=[例字])"""
    p = L.HINTS_FULL
    rows: dict[str, tuple[str, str, str]] = {}
    blocks: collections.Counter[str] = collections.Counter()
    where: dict[str, list[str]] = collections.defaultdict(list)
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        ch, rest = line.split("\t", 1)
        m = re.match(r"\s*(\S*)\s+([A-Z]{1,2}(?:/[A-Z]{1,2})*)\s+(.*)$", rest)
        if not m:
            continue
        # 有两套码时每一列用 / 并排，字形列只取首选一套（斜杠前）来统计用字块
        comps, code, names = m.group(1).split("/", 1)[0], m.group(2), m.group(3)
        rows[ch] = (comps, code, names)
        for b in comps:
            blocks[b] += 1
            where[b].append(ch)
    return rows, blocks, where


def load_table() -> dict[str, list[str]]:
    out: dict[str, list[str]] = collections.defaultdict(list)
    if not L.CODE_TABLE.exists():
        return out
    for line in L.CODE_TABLE.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        ch, code = s.split("=", 1)
        out[ch].append(code)
    return out


def cmd_has(args):
    ids = load_ids()
    _, blocks, where = load_hints()
    target = args.has
    if not ids:
        print("[警告] tools/data/ids.txt 不存在或为空，只能按「块本身等于该部件」匹配。")
    hits = []
    for b, n in blocks.items():
        form = ids.get(b, "")
        if b == target or target in form:
            hits.append((b, form, n, "".join(where[b][:8])))
    hits.sort(key=lambda x: -x[2])
    print(f"实际拆解块（共 {len(blocks)} 个）中，IDS 含「{target}」的块：{len(hits)} 个")
    if not hits:
        return 0
    print("| 块 | IDS | 用字数 | 例字 |")
    print("|---|---|---:|---|")
    for b, form, n, ex in hits:
        print(f"| {b} | {form} | {n} | {ex} |")
    return 0


def cmd_list(args):
    _, blocks, where = load_hints()
    items = blocks.most_common(args.top if args.top > 0 else None)
    print(f"实际拆解块共 {len(blocks)} 个（用字数降序，Top {len(items)}）：")
    print("| 块 | 用字数 | 例字 |")
    print("|---|---:|---|")
    for b, n in items:
        print(f"| {b} | {n} | {''.join(where[b][:8])} |")
    return 0


def cmd_char(args):
    rows, _, _ = load_hints()
    tab = load_table()
    ch = args.char
    if ch not in rows:
        print(f"[错误] {ch!r} 不在拆解提示里（应为单个 8105 汉字）")
        return 1
    comps, code, names = rows[ch]
    print(f"{ch}：码 {' '.join(tab.get(ch, [])) or '—'}；拆法 {comps}（{names}）")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="富贵码 · 实际拆解块查询（只读）")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--has", metavar="部件", help="列出实际用块里 IDS 含该部件（或块本身=该部件）的块")
    g.add_argument("--list", action="store_true", help="列出实际用块（按用字数降序）")
    g.add_argument("--char", metavar="字", help="查单个字的码与拆法")
    ap.add_argument("--top", type=int, default=30, help="配合 --list：只显示前 N 个（默认 30，0=全部）")
    args = ap.parse_args(argv)
    if args.has:
        return cmd_has(args)
    if args.list:
        return cmd_list(args)
    return cmd_char(args)


if __name__ == "__main__":
    sys.exit(main())
