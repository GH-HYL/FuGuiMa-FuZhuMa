# -*- coding: utf-8 -*-
"""富贵码 · 一键重建与变更差异审计

何时用：改完源表/生成器后必跑的总入口（字块调整九步流程第⑤步）：
固定顺序串起「校验源表 → 生成码表/提示 → 生成拆字查询表 → 全量校验 → 对比 git 差异」；
加 --eval 重算阶段 5 评测，加 --check-determinism 复核两次生成逐字节一致。

用法：
    python tools/rebuild_all_outputs_and_show_git_diff.py                # 校验源表 → 生成码表/提示 → 全量校验 → 对比 HEAD 差异
    python tools/rebuild_all_outputs_and_show_git_diff.py --eval         # 另重算阶段 5 评测报告（改码/改笔画后必跑）
    python tools/rebuild_all_outputs_and_show_git_diff.py --baseline main
    python tools/rebuild_all_outputs_and_show_git_diff.py --check-determinism   # 连跑两次生成并核对产物字节一致
    python tools/rebuild_all_outputs_and_show_git_diff.py --diff-out tools/reports/差异.md

顺序固定，任何一步失败立即停（不拿有错的产物继续）：
1. validate_source_tables_and_generated_outputs.py --sources-only
3. tools/build_code_table_and_decomposition_hints.py
4. tools/build_lookup_table_markdown.py
5. validate_source_tables_and_generated_outputs.py（源表+派生全量）
6. 与 git baseline（默认 HEAD）比较码表/三列提示差异并打印
"""
from __future__ import annotations

import argparse
import collections
import subprocess
import sys
from pathlib import Path

import fuguima_shared_config_and_tsv_io as L
import validate_source_tables_and_generated_outputs

PY = sys.executable


def run_step(label, cmd):
    print(f"\n== {label} ==")
    print("$", " ".join(str(x) for x in cmd))
    r = subprocess.run(cmd, cwd=str(L.ROOT))
    if r.returncode != 0:
        raise SystemExit(f"{label} 失败（退出码 {r.returncode}）")


def git_show_text(ref: str, relpath: str):
    r = subprocess.run(
        ["git", "show", f"{ref}:{relpath}"],
        cwd=str(L.ROOT), capture_output=True,
    )
    if r.returncode != 0:
        return None
    return r.stdout.decode("utf-8")


def load_code_map_from_text(text: str):
    if text is None:
        return None
    m, n = L.parse_code_table_text(text)
    return m, n


def load_hints_from_text(text: str):
    if text is None:
        return None
    out = {}
    order = []
    for line in text.splitlines():
        if not line or line.startswith("#"):
            continue
        if "\t" in line:
            ch, val = line.split("\t", 1)
            out[ch] = val
            order.append(ch)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="富贵码一键重建 + 差异审计")
    ap.add_argument("--baseline", default="HEAD", help="用于比较差异的 git ref（默认 HEAD）")
    ap.add_argument("--eval", action="store_true", help="重建后重算阶段 5 评测报告")
    ap.add_argument("--check-determinism", action="store_true", help="连跑两次生成并确认产物一致")
    ap.add_argument("--diff-out", type=Path, default=None, help="把差异报告另存为 Markdown")
    args = ap.parse_args(argv)

    # 0) 源表预检
    errors, warnings = validate_source_tables_and_generated_outputs.validate(sources_only=True)
    for w in warnings:
        print(f"[警告] {w}")
    if errors:
        for e in errors:
            print(f"[错误] {e}")
        print("源表预检未通过，已停止（未重新生成）。")
        return 1
    print("源表预检通过。")

    # 1) 记住 baseline 的派生文件（用于差异）
    old_code_raw = git_show_text(args.baseline, "码表/富贵码-v0.10.txt")
    old_code = load_code_map_from_text(old_code_raw) if old_code_raw else None
    old_hint_raw = git_show_text(args.baseline, "tools/chaifen/富贵码-拆解提示-三列.txt")
    if old_hint_raw is None:
        old_hint_raw = git_show_text(args.baseline, "码表/富贵码-拆解提示.txt")
    old_hint = load_hints_from_text(old_hint_raw) if old_hint_raw else None

    # 2) 重建
    run_step("生成码表与拆解提示", [PY, str(L.ROOT / "tools" / "build_code_table_and_decomposition_hints.py")])
    run_step("重建拆字查询表", [PY, str(L.ROOT / "tools" / "build_lookup_table_markdown.py")])

    outputs = [L.CODE_TABLE, L.DISPUTE_MD, L.HINTS_FULL, L.HINTS_1COL, L.ROOT / "用户手册-拆字查询表.md"]
    if args.check_determinism:
        before = {p: L.sha256_path(p) for p in outputs if p.exists()}
        run_step("确定性复跑 build_code_table_and_decomposition_hints.py", [PY, str(L.ROOT / "tools" / "build_code_table_and_decomposition_hints.py")])
        run_step("确定性复跑 build_lookup_table_markdown.py", [PY, str(L.ROOT / "tools" / "build_lookup_table_markdown.py")])
        after = {p: L.sha256_path(p) for p in outputs if p.exists()}
        bad = [p for p in before if before[p] != after.get(p)]
        if bad:
            print("[错误] 两次生成产物不一致：" + "、".join(str(p.relative_to(L.ROOT)) for p in bad))
            return 1
        print("确定性检查通过：两次生成产物逐字节一致。")

    # 3) 全量校验
    print("\n== 全量校验 ==")
    errors, warnings = validate_source_tables_and_generated_outputs.validate(sources_only=False, check_rime=False)
    for w in warnings:
        print(f"[警告] {w}")
    for e in errors:
        print(f"[错误] {e}")
    print(f"校验完成：错误 {len(errors)}，警告 {len(warnings)}")
    if errors:
        print("产物校验未通过，请修正后重跑。")
        return 1

    # 4) 差异报告
    report = []
    report.append("## 码表差异（对比 " + args.baseline + "）\n")
    new_map, new_n = L.parse_code_table(L.CODE_TABLE)
    if old_code is None:
        report.append(f"- 基线无码表可比；当前码表 {new_n} 行，覆盖 {len(new_map)} 字。\n")
    else:
        om, on = old_code
        added = [c for c in new_map if c not in om]
        removed = [c for c in om if c not in new_map]
        prim_changed = []
        multi_changed = []
        for ch in new_map:
            if ch in om and om[ch] != new_map[ch]:
                if om[ch][0] != new_map[ch][0]:
                    prim_changed.append((ch, om[ch][0], new_map[ch][0]))
                else:
                    multi_changed.append((ch, om[ch], new_map[ch]))
        single_old = sum(1 for v in om.values() if len(v[0]) == 1)
        single_new = sum(1 for v in new_map.values() if len(v[0]) == 1)
        report.append(f"- 码行：{on} → {new_n}（{new_n - on:+d}）")
        report.append(f"- 覆盖字：{len(om)} → {len(new_map)}（新增 {len(added)}，缺失 {len(removed)}）")
        report.append(f"- 首选码变化：{len(prim_changed)} 字；仅附加码变化：{len(multi_changed)} 字；单字母码：{single_old} → {single_new}")
        if prim_changed:
            report.append("- 首选码变化明细（字：旧 → 新）：")
            for ch, o, n in prim_changed:
                report.append(f"  - {ch}：`{o}` → `{n}`")
        if multi_changed:
            report.append("- 附加码变化明细（字：旧 → 新）：")
            for ch, o, n in multi_changed[:80]:
                report.append(f"  - {ch}：`{'/'.join(o)}` → `{'/'.join(n)}`")
            if len(multi_changed) > 80:
                report.append(f"  - ……另 {len(multi_changed) - 80} 字见码表 diff")
        if not prim_changed and not multi_changed:
            report.append("- 码表零变化。")
        report.append("")

    report.append("## 拆解提示三列差异\n")
    new_hint_full = load_hints_from_text(L.HINTS_FULL.read_text(encoding="utf-8"))
    if old_hint is None:
        report.append(f"- 基线无三列提示可比；当前 {len(new_hint_full)} 条。\n")
    else:
        h_changed = [(ch, old_hint[ch], new_hint_full[ch]) for ch in new_hint_full
                     if ch in old_hint and old_hint[ch] != new_hint_full[ch]]
        h_added = [ch for ch in new_hint_full if ch not in old_hint]
        h_removed = [ch for ch in old_hint if ch not in new_hint_full]
        report.append(f"- 条数：{len(old_hint)} → {len(new_hint_full)}；变化 {len(h_changed)}，新增 {len(h_added)}，缺失 {len(h_removed)}")
        for ch, o, n in h_changed[:120]:
            report.append(f"  - {ch}：`{o}` → `{n}`")
        if len(h_changed) > 120:
            report.append(f"  - ……另 {len(h_changed) - 120} 条见文件 diff")
        report.append("")

    text = "\n".join(report)
    print("\n== 差异报告 ==")
    print(text)
    if args.diff_out:
        out = args.diff_out if args.diff_out.is_absolute() else L.ROOT / args.diff_out
        L.atomic_write_text(out, text)
        print(f"差异报告已写出：{out}")

    if args.eval:
        run_step("重算阶段 5 评测", [PY, str(L.ROOT / "tools" / "evaluate_code_table_and_write_eval_report.py")])

    print("\n完成。建议顺序：")
    print("  1) 看上面差异是否全部符合预期；")
    print("  2) git diff + git commit（富贵码仓库）；")
    print("  3) python tools/export_decomposition_hints_to_rime.py --sync-rime --deploy")
    print("  4) 同步 Rime（只写本机，不在 Rime 仓库 commit / push）")
    return 0


if __name__ == "__main__":
    sys.exit(main())