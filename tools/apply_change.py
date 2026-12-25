# -*- coding: utf-8 -*-
"""富贵码 · 字块变更单执行器（唯一允许改源表/排除清单的入口）

用法：
    python tools/apply_change.py tools/changes/第XX批-示例.json --dry-run
    python tools/apply_change.py tools/changes/第XX批-示例.json

变更单（JSON）格式：
{
  "batch": "58",
  "title": "一句话说明这批改什么",
  "reason": "依据（规则卡条款 / 用户裁决原话与日期）",
  "operations": [
    {"op": "base_update", "char": "乙", "fields": {"块键": "Y", "自身两码": "Y", "自身反序": "—"}},
    {"op": "base_remove", "char": "某个基础字"},
    {"op": "base_add", "row": {"基础字": "…", "全拼": "…", "块键": "…", "名称": "（当块名称，近似名/别名时填，空＝同基础字）", "类别": "整字单位", "自身拆法": "…", "自身两码": "…", "自身反序": "…", "状态": "✅ 已定", "备注": "…"}},
    {"op": "rad_update", "match": {"偏旁": "丶", "名称": "捺"}, "fields": {"名称": "点", "小鹤键": "D", "备注": "…"}},
    {"op": "rad_add", "row": {…9 列…}},
    {"op": "rad_remove", "match": {"偏旁": "乚", "名称": "折"}},
    {"op": "pp_update", "match": {"部件": "某"}, "fields": {…}},
    {"op": "pp_add", "row": {…9 列…}},
    {"op": "pp_remove", "match": {"部件": "某"}},
    {"op": "bihua_update", "char": "某", "fields": {"第一笔": "横", "第二笔": "竖", "笔画码": "HU", "拆法": "横、竖", "备注": "…"}},
    {"op": "bihua_add", "row": {"字": "…", "等级": "1", "第一笔": "横", "第二笔": "竖", "笔画码": "HU", "拆法": "横、竖", "状态": "✅ 已定", "备注": "…"}},
    {"op": "bihua_remove", "char": "某"},
    {"op": "common_exclude_add", "char": "奈"},
    {"op": "common_exclude_remove", "char": "奈"}
  ]
}

行为：
- 逐个操作在内存中执行；任何一步失败（匹配 0 行 / 匹配多行 / 新增重复 / 字段非法）整张变更单不落盘。
- 全部改成后先写临时结果，再跑 validate_sources.py --sources-only；校验不过自动回滚全部文件。
- 只负责真源表；改完必须自行运行 `python tools/rebuild.py` 生成派生文件并看差异。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import fugui_lib as L
import validate_sources


# 表规格：label, 路径, 列, 主键列, op 前缀
SPECS = {
    "base": ("基础表", L.BASE_TSV, L.BASE_COLS, "基础字"),
    "rad": ("偏旁表", L.RAD_TSV, L.RAD_COLS, None),
    "pp": ("偏僻表", L.PP_TSV, L.PP_COLS, None),
    "bihua": ("笔画字表", L.BIHUA_TSV, L.BIHUA_COLS, "字"),
}


def _match_rows(rows, match: dict, label: str):
    if not isinstance(match, dict) or not match:
        raise ValueError(f"{label} 操作缺少非空 match 对象")
    hits = []
    for i, row in enumerate(rows):
        if all(row.get(k) == str(v) for k, v in match.items()):
            hits.append(i)
    if len(hits) != 1:
        raise ValueError(f"{label} match={match} 匹配到 {len(hits)} 行（必须恰好 1 行）")
    return hits[0]


def _full_row(row: dict, cols, label: str) -> dict:
    if not isinstance(row, dict):
        raise ValueError(f"{label} 的 row 必须是对象")
    unknown = set(row) - set(cols)
    if unknown:
        raise ValueError(f"{label} 的 row 有未知列：{sorted(unknown)}")
    missing = set(cols[:-1]) - set(row)
    if missing:
        raise ValueError(f"{label} 的 row 缺少列：{sorted(missing)}")
    out = {c: str(row.get(c, "")) for c in cols}
    return out


def _apply_ops(doc, tables, exclude_lines, exclude_newline):
    """在内存里执行全部操作。tables: label -> (header, rows)；返回操作摘要列表。"""
    ops = doc.get("operations")
    if not isinstance(ops, list) or not ops:
        raise ValueError("变更单 operations 必须是非空数组")
    log = []
    for n, op in enumerate(ops, 1):
        kind = op.get("op")
        if kind not in (
            "base_add", "base_update", "base_remove",
            "rad_add", "rad_update", "rad_remove",
            "pp_add", "pp_update", "pp_remove",
            "bihua_add", "bihua_update", "bihua_remove",
            "common_exclude_add", "common_exclude_remove",
        ):
            raise ValueError(f"第 {n} 个操作 op 不支持：{kind!r}")

        if kind.startswith("common_exclude_"):
            ch = op.get("char")
            if not isinstance(ch, str) or len(ch) != 1:
                raise ValueError(f"第 {n} 个操作 char 必须是单个汉字")
            exists = ch in [x.strip() for x in exclude_lines if x.strip() and not x.strip().startswith("#")]
            if kind == "common_exclude_add":
                if exists:
                    raise ValueError(f"第 {n} 个操作：{ch} 已在常见整取排除清单")
                exclude_lines.append(ch)
                log.append(f"常见整取排除 + {ch}")
            else:
                if not exists:
                    raise ValueError(f"第 {n} 个操作：{ch} 不在常见整取排除清单")
                exclude_lines[:] = [x for x in exclude_lines if x.strip() != ch]
                log.append(f"常见整取排除 - {ch}")
            continue

        prefix, action = kind.split("_", 1)
        label, path, cols, key_col = SPECS[prefix]
        header, rows = tables[label]
        if header != cols:
            raise ValueError(f"{label}表头不符，拒绝修改")

        if action == "add":
            row = _full_row(op.get("row"), cols, kind)
            ident = row.get(key_col) if key_col else row
            if key_col:
                if any(r.get(key_col) == row[key_col] for r in rows):
                    raise ValueError(f"{kind}：{key_col}={row[key_col]!r} 已存在")
            else:
                # 偏旁/偏僻表用整行前两列做重复检查
                k = (row[cols[0]], row[cols[1]])
                if any((r[cols[0]], r[cols[1]]) == k for r in rows):
                    raise ValueError(f"{kind}：{cols[0]}+{cols[1]}={k} 已存在")
            rows.append(row)
            log.append(f"{label} + {row[cols[0]]}/{row[cols[1]]}（{row.get('小鹤键') or row.get('块键') or row.get('笔画码')}）")
            continue

        if action == "update":
            fields = op.get("fields")
            if not isinstance(fields, dict) or not fields:
                raise ValueError(f"{kind} 缺少非空 fields")
            bad = set(fields) & ({key_col} if key_col else set())
            if bad:
                raise ValueError(f"{kind} 不允许改主键列：{sorted(bad)}")
            unknown = set(fields) - set(cols)
            if unknown:
                raise ValueError(f"{kind} 的 fields 有未知列：{sorted(unknown)}")
            if key_col:
                ch = op.get("char")
                if not isinstance(ch, str) or len(ch) != 1:
                    raise ValueError(f"{kind} 的 char 必须是单个汉字")
                hits = [i for i, r in enumerate(rows) if r.get(key_col) == ch]
                if len(hits) != 1:
                    raise ValueError(f"{kind}：{key_col}={ch!r} 匹配到 {len(hits)} 行（必须恰好 1 行）")
                idx = hits[0]
            else:
                idx = _match_rows(rows, op.get("match"), kind)
            old = dict(rows[idx])
            for k, v in fields.items():
                if isinstance(v, (list, dict, type(None))):
                    raise ValueError(f"{kind} 字段 {k} 的值必须是字符串/数字")
                rows[idx][k] = str(v)
            if rows[idx] == old:
                raise ValueError(f"{kind}：字段值没有变化")
            changed = "、".join(f"{k}:{old[k]}→{rows[idx][k]}" for k in fields)
            log.append(f"{label} ~ {rows[idx][cols[0]]}/{rows[idx][cols[1]]}：{changed}")
            continue

        if action == "remove":
            if key_col:
                ch = op.get("char")
                if not isinstance(ch, str) or len(ch) != 1:
                    raise ValueError(f"{kind} 的 char 必须是单个汉字")
                hits = [i for i, r in enumerate(rows) if r.get(key_col) == ch]
                if len(hits) != 1:
                    raise ValueError(f"{kind}：{key_col}={ch!r} 匹配到 {len(hits)} 行（必须恰好 1 行）")
                idx = hits[0]
            else:
                idx = _match_rows(rows, op.get("match"), kind)
            removed = rows.pop(idx)
            log.append(f"{label} - {removed[cols[0]]}/{removed[cols[1]]}")
            continue

    return log


def _parse_code_table(path: Path):
    """读现有码表 → (table[字]=[码...], 数据行数)"""
    table = {}
    rows = 0
    if not path.exists():
        return table, rows
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        ch, code = s.split("=", 1)
        table.setdefault(ch, []).append(code)
        rows += 1
    return table, rows


def _parse_hint_blocks(path: Path):
    """读三列拆解提示 → blocks[字]=组件串（如 势→执力）"""
    out = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        ch, rest = line.split("\t", 1)
        parts = rest.split()
        if len(parts) >= 3:
            out[ch] = parts[0]
        elif len(parts) >= 1:
            out[ch] = "" if rest.startswith((" ", "\t")) else parts[0]
    return out


def _simulate_table():
    """按当前源表（apply_change 已在内存改好或尚未写盘时调用的临时副本）重算码表与拆法。"""
    import build_codes as B

    order, level = B.load_8105()
    forms = B.load_ids()
    base_keys, base_self, _, rad_keys, pp_keys = B.load_tables()
    bihua_codes, _ = B.load_bihua()
    lv1 = {c for c in order if level[c] == 1}
    coder = B.Coder(forms, base_keys, rad_keys, pp_keys, lv1, B.load_no_block_common())
    table = {}
    blocks = {}
    for ch in order:
        if ch in bihua_codes:
            table[ch] = list(bihua_codes[ch])
            continue
        if ch in B.OVERRIDES:
            codes = []
            for c in B.OVERRIDES[ch]:
                codes.append(c)
                if len(c) == 2 and c[::-1] != c and c[::-1] not in codes:
                    codes.append(c[::-1])
            for extra in B.EXTRA_CODES.get(ch, []):
                for c in (extra, extra[::-1] if len(extra) == 2 else None):
                    if c and c not in codes:
                        codes.append(c)
            table[ch] = codes
            continue
        if ch in base_self:
            codes = list(base_self[ch])
            for extra in B.EXTRA_CODES.get(ch, []):
                for c in (extra, extra[::-1] if len(extra) == 2 else None):
                    if c and c not in codes:
                        codes.append(c)
            table[ch] = codes
            continue
        bl, _unknown, _status = coder.analyse(ch)
        if bl:
            bl = B.trim_stroke_tail(bl)
            codes = B.make_codes(bl)
            for extra in B.EXTRA_CODES.get(ch, []):
                for c in (extra, extra[::-1] if len(extra) == 2 else None):
                    if c and c not in codes:
                        codes.append(c)
            table[ch] = codes
            blocks[ch] = "".join(b[0] for b in bl)
    return table, blocks


def _preview_impact(tables, exclude_lines):
    """dry-run 影响预览：把改后的三表 / 排除清单写到临时目录，用生成器重算，对比当前码表与拆解提示。

    只读当前仓库文件，不写仓库任何文件；失败只提示，不影响变更单执行。
    """
    import tempfile

    try:
        file_table, old_rows = _parse_code_table(L.CODE_TABLE)
        import build_codes as B
        old_sim_table, old_blocks = _simulate_table()
        old_table = old_sim_table if not file_table else {**old_sim_table, **file_table}
        if not old_table:
            print("[警告] 没读到现有码表，跳过影响预览。")
            return
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            saved = (B.BASE_TSV, B.RAD_TSV, B.PP_TSV, B.BIHUA_TSV, B.NO_BLOCK_COMMON_TXT)
            try:
                for label, (path, bconst) in {
                    "基础表": (L.BASE_TSV, "BASE_TSV"),
                    "偏旁表": (L.RAD_TSV, "RAD_TSV"),
                    "偏僻表": (L.PP_TSV, "PP_TSV"),
                    "笔画字表": (L.BIHUA_TSV, "BIHUA_TSV"),
                }.items():
                    header, rows = tables[label]
                    newline = L.detect_newline(path)
                    dst = tmp / path.name
                    dst.write_bytes(L.format_tsv(header, rows, newline).encode("utf-8"))
                    setattr(B, bconst, dst)
                ex = tmp / L.NO_BLOCK_COMMON_TXT.name
                ex.write_text("\n".join(exclude_lines) + "\n", encoding="utf-8")
                B.NO_BLOCK_COMMON_TXT = ex
                new_table, new_blocks = _simulate_table()
            finally:
                B.BASE_TSV, B.RAD_TSV, B.PP_TSV, B.BIHUA_TSV, B.NO_BLOCK_COMMON_TXT = saved
        new_rows = sum(len(v) for v in new_table.values())
        missing = [c for c in old_table if c not in new_table]
        code_changed = [c for c in new_table if old_table.get(c) != new_table[c]]
        blocks_changed = [c for c in new_table if c in new_blocks and c in old_blocks and old_blocks[c] != new_blocks[c]]
        old_single = [c for c, v in old_table.items() if len(v[0]) == 1]
        new_single = [c for c, v in new_table.items() if v and len(v[0]) == 1]
        print("--- 影响预览（内存模拟，不落盘）---")
        print(f"码表数据行：{old_rows} → {new_rows}（{new_rows - old_rows:+d}）")
        print(f"首选码变化：{len(code_changed)} 字" + ("：" + "、".join(f"{c} {old_table[c][0]}→{new_table[c][0]}" for c in code_changed[:30]) + ("…" if len(code_changed) > 30 else "") if code_changed else ""))
        extra_blocks = [c for c in blocks_changed if old_table.get(c) != new_table.get(c)]
        same_code_blocks = [c for c in blocks_changed if old_table.get(c) == new_table.get(c)]
        print(f"拆法变化：{len(blocks_changed)} 字（码变 {len(extra_blocks)}、码不变但拆法变 {len(same_code_blocks)}"
              + ("：" + "、".join(f"{c} {old_blocks[c]}→{new_blocks[c]}" for c in same_code_blocks[:20]) if same_code_blocks else "")
              + "）")
        print("单码（1 位码）字：", "、".join(old_single) if old_single else "—", " ⇒ ", "、".join(new_single) if new_single else "—")
        if missing:
            print(f"[警告] 将有 {len(missing)} 字无码（需补基础表/偏僻表）：" + "、".join(missing[:20]))
        if not code_changed and not blocks_changed and old_rows == new_rows:
            print("预览结果：码表与拆解提示均无变化。")
        print("（验收时码表 diff 与拆解提示 diff 两份都要看）")
    except Exception as e:  # 预览失败不影响后续流程
        print(f"[警告] 影响预览失败（不影响变更单本身）：{e}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="富贵码字块变更单执行器")
    ap.add_argument("ticket", help="变更单 JSON 路径")
    ap.add_argument("--dry-run", action="store_true", help="只演练并打印，不写文件")
    args = ap.parse_args(argv)

    ticket_path = Path(args.ticket)
    try:
        doc = json.loads(ticket_path.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"[错误] 读取变更单失败：{e}")
        return 1
    for k in ("batch", "title", "reason", "operations"):
        if not doc.get(k):
            print(f"[错误] 变更单缺少字段：{k}")
            return 1

    # 读入源表（内存副本）
    tables = {}
    newline = {}
    try:
        for label, path, cols, _ in SPECS.values():
            header, rows = L.read_tsv(path)
            tables[label] = (header, rows)
            newline[label] = L.detect_newline(path)
        exclude_text = L.NO_BLOCK_COMMON_TXT.read_text(encoding="utf-8")
        exclude_newline = L.detect_newline(L.NO_BLOCK_COMMON_TXT)
        exclude_lines = exclude_text.splitlines()
    except Exception as e:
        print(f"[错误] 读源表失败：{e}")
        return 1

    try:
        log = _apply_ops(doc, tables, exclude_lines, exclude_newline)
    except Exception as e:
        print(f"[错误] 变更单执行失败，未写任何文件：{e}")
        return 1

    print(f"变更单 第{str(doc['batch']).strip()}批 · {doc['title']}")
    print(f"依据：{doc['reason']}")
    for line in log:
        print("  ·", line)
    if args.dry_run:
        _preview_impact(tables, exclude_lines)
        print("dry-run：未写入任何文件。")
        return 0

    # 渲染全部新内容
    pending: list[tuple[Path, bytes]] = []
    for label, path, cols, _ in SPECS.values():
        header, rows = tables[label]
        data = L.format_tsv(header, rows, newline[label]).encode("utf-8")
        if data != path.read_bytes():
            pending.append((path, data))
    ex_data = (exclude_newline.join(exclude_lines) + exclude_newline).encode("utf-8")
    if ex_data != L.NO_BLOCK_COMMON_TXT.read_bytes():
        pending.append((L.NO_BLOCK_COMMON_TXT, ex_data))

    originals = {p: p.read_bytes() for p, _ in pending}
    try:
        for p, data in pending:
            L.atomic_write_bytes(p, data)
        errors, warnings = validate_sources.validate(sources_only=True)
        for w in warnings:
            print(f"[警告] {w}")
        if errors:
            for e in errors:
                print(f"[错误] {e}")
            raise RuntimeError(f"源表校验未通过（{len(errors)} 个错误），已回滚")
    except Exception as e:
        for p, data in originals.items():
            L.atomic_write_bytes(p, data)
        print(f"[错误] {e}；所有文件已恢复原状。")
        return 1

    print(f"已写入 {len(pending)} 个源文件，源表校验通过。")
    print("下一步：python tools/rebuild.py（重建码表/提示并看差异）")
    return 0


if __name__ == "__main__":
    sys.exit(main())