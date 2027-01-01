#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 派生码表/ 里各键位组的富贵码码表，导出成第三方输入法客户端可直接导入的格式。

产物（仓库根目录 客户端码表/ 下，按客户端分目录，文件名带客户端名、版本、键位组）：
  客户端码表/码圈/码圈-富贵码-v<版本>-<组简称>.tsv
      UTF-8 TSV，无表头：一行「字<TAB>小写码」，同字多码写多行（保持原表优先级）。
      对应 码圈输入法 的「自定义辅助码文件」；整份文件 ≤ 4 MiB。
  客户端码表/清风/清风-富贵码-v<版本>-<组简称>.txt
      小写纯数据：一行「字=小写码」，同字多码写多行（保持原表优先级）。
      与 Release 包里 aux_code/fuguima-<组>.txt 同内容，对应 清风 WindInput 的 aux_code 目录。

真源：派生码表/富贵码-v<版本>-<组>.txt（由 tools/convert_code_table_to_all_pinyin_layouts.ps1 生成）。
升级版本后重跑本脚本即可：python tools/export_client_aux_tables.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DERIVED_DIR = ROOT / "派生码表"
OUT_DIR = ROOT / "客户端码表"

# 与 convert_code_table_to_all_pinyin_layouts.ps1 的声母组顺序/简称一致。
# (组 key, 组简称, 用来识别派生文件名主干的特征词)
GROUPS = [
    ("xiaohe", "小鹤组", ["小鹤"]),
    ("quanpin", "全拼", ["全拼"]),
    ("znabc", "智能ABC", ["智能ABC"]),
    ("ziguang", "紫光", ["紫光"]),
    ("pyjj", "拼音加加", ["拼音加加"]),
    ("daniu", "大牛", ["大牛"]),
    ("shoudao", "首道", ["首道"]),
    ("luanxu17", "乱序17", ["乱序17"]),
    ("hanxinlong", "汉心龙", ["汉心龙"]),
]

CODE_RE = re.compile(r"^[A-Za-z]{1,2}$")
MAQUAN_LIMIT = 4 * 1024 * 1024  # 码圈：自定义辅助码文件最大 4 MiB


def version_key(v: str) -> tuple:
    return tuple(int(x) for x in v.replace("v", "").split("."))


def find_latest_version() -> str:
    vers = []
    for p in DERIVED_DIR.glob("富贵码-v*-*.txt"):
        m = re.match(r"^富贵码-v(\d+(?:\.\d+)*)-.+\.txt$", p.name)
        if m:
            vers.append(m.group(1))
    if not vers:
        raise SystemExit(f"派生码表里没找到 富贵码-v*-*.txt：{DERIVED_DIR}")
    return max(vers, key=version_key)


def group_of(stem: str) -> tuple[str, str]:
    for key, short, needles in GROUPS:
        if any(n in stem for n in needles):
            return key, short
    raise SystemExit(f"认不出这个派生文件属于哪个声母组：{stem}")


def read_table(path: Path) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    for i, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise SystemExit(f"{path.name}:{i} 不是 字=码 行：{raw!r}")
        ch, code = line.split("=", 1)
        if len(ch) != 1:
            raise SystemExit(f"{path.name}:{i} 左侧不是单字：{raw!r}")
        if not CODE_RE.match(code):
            raise SystemExit(f"{path.name}:{i} 码不是 1~2 位字母：{raw!r}")
        rows.append((ch, code.upper()))
    if not rows:
        raise SystemExit(f"{path.name} 没有数据行")
    return rows


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))  # UTF-8 无 BOM


def main() -> int:
    ver = find_latest_version()
    prefix = f"富贵码-v{ver}-"
    derived = sorted(p for p in DERIVED_DIR.glob(prefix + "*.txt"))
    if not derived:
        raise SystemExit(f"派生码表里没有 v{ver} 的码表")

    seen: set[str] = set()
    report: list[str] = []
    for src in derived:
        key, short = group_of(src.name[len(prefix):-4])
        if key in seen:
            raise SystemExit(f"声母组重复：{key}（{src.name}）")
        seen.add(key)
        rows = read_table(src)

        # 码圈：字<TAB>小写码，同字多码写多行
        mq_lines = [f"{ch}\t{code.lower()}" for ch, code in rows]
        mq_text = "\n".join(mq_lines) + "\n"
        mq_out = OUT_DIR / "码圈" / f"码圈-富贵码-v{ver}-{short}.tsv"
        mq_bytes = len(mq_text.encode("utf-8"))
        if mq_bytes > MAQUAN_LIMIT:
            raise SystemExit(f"码圈文件超过 4 MiB：{mq_out.name} {mq_bytes} 字节")
        write_text(mq_out, mq_text)

        # 清风：字=小写码（与 Release 里 aux_code/fuguima-<组key>.txt 同内容）
        qf_lines = [f"{ch}={code.lower()}" for ch, code in rows]
        qf_text = "\n".join(qf_lines) + "\n"
        qf_out = OUT_DIR / "清风" / f"清风-富贵码-v{ver}-{short}.txt"
        write_text(qf_out, qf_text)

        chars = len({ch for ch, _ in rows})
        report.append(
            f"  {short:<6} 源 {src.name}  行 {len(rows)}  字 {chars}"
            f"  → {mq_out.relative_to(ROOT)} ({mq_bytes/1024:.0f}KB) | {qf_out.relative_to(ROOT)}"
        )

    missing = [f"{short}({key})" for key, short, _ in GROUPS if key not in seen]
    if missing:
        raise SystemExit("派生码表里缺这些声母组：" + "、".join(missing))

    print(f"客户端码表导出完成：v{ver}，{len(seen)} 个声母组 × 2 个客户端 → {OUT_DIR}")
    print("\n".join(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
