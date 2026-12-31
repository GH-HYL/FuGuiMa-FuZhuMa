# -*- coding: utf-8 -*-
"""富贵码 · 拆解提示导出/同步（三列归档 → 第一列＋第三列给 Rime）

何时用：拆解提示三列有变化、或需要核对/同步 Rime 的 lua/data/chaifen.txt 时用
（--write-onecol / --sync-rime / --deploy）；它只做三列→一列→Rime 的核对与复制，不生成提示本体。

用法：
    python tools/export_decomposition_hints_to_rime.py                      # 只核对：三列 → 一列 → Rime（不改文件）
    python tools/export_decomposition_hints_to_rime.py --write-onecol       # 一列文件缺失/不一致时，按三列重写
    python tools/export_decomposition_hints_to_rime.py --sync-rime          # 把一列写入 %APPDATA%/Rime/lua/data/chaifen.txt
    python tools/export_decomposition_hints_to_rime.py --sync-rime --deploy # 同步后调 WeaselDeployer /deploy
    python tools/export_decomposition_hints_to_rime.py --rime-dir D:/Rime --sync-rime

说明：
- 三列完整版（字<TAB>字形 键位 名称）只作工具区归档：tools/chaifen/富贵码-拆解提示-三列.txt
- 一列版（字<TAB>字形 名称，即三列的第 1 列＋第 3 列）给 Rime：tools/chaifen/富贵码-拆解提示-一列.txt
- Rime 的 lua/data/chaifen.txt 只能由本脚本从一列版复制，不手改。
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

import fuguima_shared_config_and_tsv_io as L

HINT_RE = re.compile(r"^(.*) ([A-Z]{1,2}(?:/[A-Z]{1,2})*) (\S+)$")
DEFAULT_DEPLOYER = Path(r"C:\Program Files\Rime\weasel-0.18.0\WeaselDeployer.exe")

HEADER_1COL = [
    "# 富贵码 · 拆解提示（Rime super_replacer 用；显示第一列＋第三列：字形 名称）",
    "# 格式：字<TAB>字形 名称（如 打→扌丁 手丁、是→旦龰 旦足；名称不是一级常用字时紧贴名音，如 剑→佥刂 佥qiān刀）；有两套码的字两套都写，中间用 / 隔开（如 齿→止人/止凵 止人/止上）；三列完整版见 tools/chaifen/富贵码-拆解提示-三列.txt",
]


def read_hint_pairs(path: Path):
    """读拆解提示为有序 [(字, 值)]；自动忽略注释行与空行。"""
    pairs = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        if "\t" not in line:
            raise ValueError(f"{path}:{lineno} 缺 TAB：{line!r}")
        ch, val = line.split("\t", 1)
        if len(ch) != 1:
            raise ValueError(f"{path}:{lineno} 首列不是单个汉字：{line!r}")
        pairs.append((ch, val))
    return pairs


def derive_onecol_from_full():
    """从三列归档推导一列：取第 1 列字形 + 第 3 列咱们的汉字名称（中间一个空格；两套码用 / 隔开）。"""
    expected = []
    for ch, full_val in read_hint_pairs(L.HINTS_FULL):
        m = HINT_RE.match(full_val)
        if not m:
            raise ValueError(f"三列提示 {ch} 格式无法解析：{full_val!r}")
        raw = m.group(1)  # 两套码已在同一列用 / 隔开（扌丁/扌木），原样取用
        disp = m.group(3)
        expected.append((ch, raw + " " + (disp if disp.strip() else " ")))
    return expected


def compare_pairs(a, b):
    """比较有序 [(字, 值)]；返回 (order_diff, value_diffs)。"""
    da, db = dict(a), dict(b)
    order_diff = [k for k in da if k not in db] + [k for k in db if k not in da]
    diffs = []
    for k in da:
        if k in db and db[k] != da[k]:
            diffs.append((k, da[k], db[k]))
    if not order_diff and [k for k, _ in a] != [k for k, _ in b]:
        order_diff = ["<顺序>"]
    return order_diff, diffs


def main(argv=None):
    ap = argparse.ArgumentParser(description="富贵码拆解提示：三列归档 → 一列 → Rime")
    ap.add_argument("--rime-dir", type=Path, default=None, help="Rime 用户目录（默认 %%APPDATA%%/Rime）")
    ap.add_argument("--write-onecol", action="store_true", help="按三列重写工具区一列文件")
    ap.add_argument("--sync-rime", action="store_true", help="把一列文件写入 Rime lua/data/chaifen.txt")
    ap.add_argument("--deploy", action="store_true", help="同步后运行 WeaselDeployer /deploy")
    ap.add_argument("--deployer", type=Path, default=DEFAULT_DEPLOYER, help="WeaselDeployer.exe 路径")
    args = ap.parse_args(argv)

    if not L.HINTS_FULL.exists():
        print(f"[错误] 缺少三列提示：{L.HINTS_FULL}")
        return 1
    try:
        expected = derive_onecol_from_full()
        if len(expected) != 8105:
            print(f"[错误] 三列提示数据行 {len(expected)} != 8105")
            return 1
        # 检查键重复/空字形
        keys = [k for k, _ in expected]
        if len(set(keys)) != len(keys):
            print("[错误] 三列提示有重复字")
            return 1
    except Exception as e:
        print(f"[错误] 读取三列提示失败：{e}")
        return 1

    # 1) 工具区一列文件
    if not L.HINTS_1COL.exists() or args.write_onecol:
        newline = L.detect_newline(L.HINTS_FULL)
        text = newline.join(HEADER_1COL + [f"{ch}\t{val}" for ch, val in expected]) + newline
        L.atomic_write_text(L.HINTS_1COL, text)
        print(f"已写出工具区一列提示：{L.HINTS_1COL.relative_to(L.ROOT)}（{len(expected)} 条）")
    else:
        try:
            actual = read_hint_pairs(L.HINTS_1COL)
        except Exception as e:
            print(f"[错误] 读取一列提示失败：{e}")
            return 1
        order_diff, diffs = compare_pairs(expected, actual)
        if order_diff or diffs:
            print(f"[错误] 一列提示与三列第 1 列＋第 3 列不一致：缺/多/顺序 {len(order_diff)}，值不同 {len(diffs)}")
            for item in diffs[:8]:
                print("   ", item)
            print("如需按三列重建：python tools/export_decomposition_hints_to_rime.py --write-onecol")
            return 1
        print(f"工具区一列提示核对通过（{len(expected)} 条）")

    # 2) Rime chaifen.txt
    rime_dir = args.rime_dir or L.rime_dir()
    rime_path = rime_dir / "lua" / "data" / "chaifen.txt"
    want = read_hint_pairs(L.HINTS_1COL)
    need_sync = True
    if rime_path.exists():
        try:
            have = read_hint_pairs(rime_path)
            order_diff, diffs = compare_pairs(have, want)
            if not order_diff and not diffs:
                need_sync = False
                print(f"Rime 拆解提示已是最新：{rime_path}")
            else:
                print(f"Rime 拆解提示与一列版不一致：缺/多/顺序 {len(order_diff)}，值不同 {len(diffs)}")
                for item in diffs[:5]:
                    print("   旧:", item[1], "→ 新:", item[2], f"（{item[0]}）")
        except Exception as e:
            print(f"[警告] Rime chaifen.txt 解析失败，将整份覆盖：{e}")
    else:
        print(f"Rime 拆解提示尚不存在：{rime_path}")

    if need_sync:
        if not args.sync_rime:
            print("未写 Rime（只检查）。要同步请加 --sync-rime")
            return 0
        if not rime_path.parent.exists():
            print(f"[错误] Rime 目录不存在：{rime_path.parent}")
            return 1
        L.atomic_write_bytes(rime_path, L.HINTS_1COL.read_bytes())
        # 写后回读核对
        order_diff, diffs = compare_pairs(want, read_hint_pairs(rime_path))
        if order_diff or diffs:
            print("[错误] 写后核对失败，请检查 Rime 文件")
            return 1
        print(f"已同步 Rime 拆解提示：{rime_path}（{len(want)} 条，第一列字形＋第三列名称）")
        print("提醒：只写本机 Rime，不在 Rime 仓库 git commit / git push（按现行口径）。")

    if args.deploy:
        exe = args.deployer
        if not exe.exists():
            print(f"[错误] 找不到 WeaselDeployer：{exe}")
            return 1
        print(f"正在部署：{exe} /deploy")
        r = subprocess.run([str(exe), "/deploy"], timeout=180)
        if r.returncode != 0:
            print(f"[错误] 部署失败，退出码 {r.returncode}")
            return 1
        print("部署完成（exit 0）。")

    return 0


if __name__ == "__main__":
    sys.exit(main())