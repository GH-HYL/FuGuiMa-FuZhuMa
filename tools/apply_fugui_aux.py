# -*- coding: utf-8 -*-
"""富贵码 · 万象词库辅码替换（把墨奇辅码换成富贵码）

何时用：码表（码表/富贵码-v0.10.txt）更新后，把 Rime 用户目录里万象 PRO 词库的辅码列
重写成富贵码（只改 8105 字表内有富贵码的字；其余字保留原样）。只改辅码，不改拼音、权重、排序。

用法（在富贵码仓库根目录）：
    python tools/apply_fugui_aux.py
    python tools/apply_fugui_aux.py --rime-dir D:/Rime
    python tools/apply_fugui_aux.py --table 码表/富贵码-v0.10.txt --dicts dicts/zi.pro.dict.yaml ...

规则：
- 每行 `词<TAB>拼音;辅码 ...<TAB>权重`；按字逐个替换，字与音节数不一致的行跳过不动。
- 富贵码一字多码（首选/反序/判断码）以逗号连接写入，如 辨 -> `biàn;xx,xd,dx`，与万象原多码写法一致。
- 没有富贵码的字（8105 之外）保留原墨奇辅码。
- 只改辅码，不改拼音、权重、排序；脚本可重复执行（幂等）。
- 默认读仓库 `码表/富贵码-v0.10.txt`，默认写 `%APPDATA%/Rime/dicts/`（可用 --rime-dir 或 RIME_DIR 改）。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import fuguima_shared_config_and_tsv_io as L

DEFAULT_DICTS = [
    "dicts/zi.pro.dict.yaml",
    "dicts/jichu.pro.dict.yaml",
    "dicts/jichu.trim.dict.yaml",
    "dicts/cuoyin.pro.dict.yaml",
    "dicts/duoyin.pro.dict.yaml",
    "dicts/diming.pro.dict.yaml",
    "dicts/mingren.pro.dict.yaml",
    "dicts/yiren.pro.dict.yaml",
]


def load_table(path):
    codes = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#") or "=" not in line:
            continue
        ch, code = line.split("=", 1)
        ch, code = ch.strip(), code.strip().lower()
        if len(ch) == 1 and code:
            lst = codes.setdefault(ch, [])
            if code not in lst:
                lst.append(code)
    return codes


def convert_file(path, codes):
    p = Path(path)
    changed = 0
    total = 0
    out = []
    with p.open("r", encoding="utf-8", newline="") as f:
        for line in f:
            if not line.strip() or line.lstrip().startswith("#") or "\t" not in line:
                out.append(line)
                continue
            nl = "\r\n" if line.endswith("\r\n") else ("\n" if line.endswith("\n") else "")
            body = line[:-len(nl)] if nl else line
            parts = body.split("\t")
            if len(parts) < 2:
                out.append(line)
                continue
            word, py = parts[0], parts[1]
            toks = py.split()
            if len(toks) != len(word):
                out.append(line)
                continue
            total += 1
            new_toks = []
            changed_here = False
            for ch, tok in zip(word, toks):
                if ch in codes and ";" in tok:
                    py_part = tok.split(";", 1)[0]
                    new_tok = py_part + ";" + ",".join(codes[ch])
                    if new_tok != tok:
                        changed_here = True
                    new_toks.append(new_tok)
                else:
                    new_toks.append(tok)
            if changed_here:
                changed += 1
                parts[1] = " ".join(new_toks)
                out.append("\t".join(parts) + nl)
            else:
                out.append(line)
    p.write_text("".join(out), encoding="utf-8", newline="")
    return total, changed


def main(argv=None):
    ap = argparse.ArgumentParser(description="富贵码：把万象词库辅码从墨奇码替换为富贵码")
    ap.add_argument("--table", type=Path, default=L.CODE_TABLE, help="富贵码码表（默认 码表/富贵码-v0.10.txt）")
    ap.add_argument("--rime-dir", type=Path, default=None, help="Rime 用户目录（默认 %%APPDATA%%/Rime）")
    ap.add_argument("--dicts", nargs="*", default=None, help="要改写的词库（默认 8 本万象词库）")
    args = ap.parse_args(argv)

    rime_dir = args.rime_dir or L.rime_dir()
    codes = load_table(args.table)
    print(f"富贵码表 {len(codes)} 字；多码字 {sum(1 for v in codes.values() if len(v) > 1)}（{args.table}）")
    names = args.dicts if args.dicts else DEFAULT_DICTS
    for rel in names:
        p = Path(rel)
        if not p.is_absolute():
            p = rime_dir / p
        if not p.exists():
            print("跳过（不存在）", p)
            continue
        total, changed = convert_file(p, codes)
        print(f"{p}: 有效词条 {total}，改写 {changed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())