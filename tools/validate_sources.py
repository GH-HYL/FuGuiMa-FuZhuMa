# -*- coding: utf-8 -*-
"""富贵码 · 真源与产物一致性校验（只读，不改任何文件）

用法：
    python tools/validate_sources.py                 # 校验三张源表 + 生成器配置 + 码表/提示产物
    python tools/validate_sources.py --sources-only  # 只校验源表（apply_change 落盘后、重建之前用）
    python tools/validate_sources.py --check-rime    # 另核对 Rime lua/data/chaifen.txt 是否与一列提示一致

退出码：0 = 无错误（警告不影响）；1 = 有错误。
"""
from __future__ import annotations

import argparse
import collections
import re
import sys

import fugui_lib as L


def _load_build_codes():
    """延迟导入生成器，确保脚本从 tools/ 下任意位置运行都能找到同目录模块。"""
    import build_codes
    return build_codes


def validate(sources_only: bool = False, check_rime: bool = False):
    errors: list[str] = []
    warnings: list[str] = []

    def err(msg):
        errors.append(msg)

    def warn(msg):
        warnings.append(msg)

    # ---------------- 8105 字表 ----------------
    order = []
    level = {}
    try:
        rows18105 = L.load_8105_order()
        if len(rows18105) != 8105:
            err(f"8105.tsv 行数 {len(rows18105)} != 8105")
        seen = set()
        for lv, ch, lineno in rows18105:
            if len(ch) != 1:
                err(f"8105.tsv:{lineno} 字列不是单字：{ch!r}")
            if ch in seen:
                err(f"8105.tsv:{lineno} 重复字：{ch}")
            seen.add(ch)
            order.append(ch)
            level[ch] = lv
        cnt = collections.Counter(level.values())
        if (cnt.get(1), cnt.get(2), cnt.get(3)) != (3500, 3000, 1605):
            err(f"8105.tsv 等级分布 {dict(cnt)} != 一级3500/二级3000/三级1605")
    except Exception as e:
        err(f"8105.tsv 读取失败：{e}")
        return errors, warnings

    # ---------------- 四张源表 ----------------
    tables = {}
    for label, path, cols in (
        ("基础表", L.BASE_TSV, L.BASE_COLS),
        ("偏旁表", L.RAD_TSV, L.RAD_COLS),
        ("偏僻表", L.PP_TSV, L.PP_COLS),
        ("笔画字表", L.BIHUA_TSV, L.BIHUA_COLS),
    ):
        try:
            header, rows = L.read_tsv(path)
            if header != cols:
                err(f"{label}表头不符：{path.name} 实际 {header}，期望 {cols}")
            tables[label] = (header, rows)
        except Exception as e:
            err(f"{label}读取失败：{e}")
    if len(tables) != 4:
        return errors, warnings

    _, base_rows = tables["基础表"]
    _, rad_rows = tables["偏旁表"]
    _, pp_rows = tables["偏僻表"]
    _, bihua_rows = tables["笔画字表"]

    # 基础表
    base_keys = {}
    for i, r in enumerate(base_rows, 2):
        ch = r["基础字"]
        tag = f"基础表:{i}({ch})"
        if len(ch) != 1:
            err(f"{tag} 基础字须为单字")
        if ch in base_keys:
            err(f"{tag} 基础字重复")
        if ch not in level and ch not in ("丷", "⺍"):
            err(f"{tag} 不在 8105 字表内（仅 丷/⺍ 两个基础部件例外）")
        if not L.KEY_RE.fullmatch(r["块键"]):
            err(f"{tag} 块键非法：{r['块键']!r}")
        nm = r.get("名称", "").strip()
        if nm and len(nm) != 1:
            err(f"{tag} 名称须为单字（空=与基础字相同）：{r['名称']!r}")
        base_keys[ch] = r["块键"]
        if not L.CODE_RE.fullmatch(r["自身两码"]):
            err(f"{tag} 自身两码非法：{r['自身两码']!r}")
        prim, rev = r["自身两码"], r["自身反序"]
        if len(prim) == 1:
            if rev not in ("—", prim):
                err(f"{tag} 单码的自身反序应为 — 或同码，实际 {rev!r}")
        elif len(prim) == 2 and rev != prim[::-1]:
            err(f"{tag} 自身反序 {rev} != {prim[::-1]}")
        if r["类别"] not in ("成字部首", "整字单位", "基础部件"):
            err(f"{tag} 类别非法：{r['类别']!r}")
        if not r["状态"].startswith("✅"):
            err(f"{tag} 状态未标 ✅：{r['状态']!r}")
        if not r["自身拆法"].strip():
            err(f"{tag} 自身拆法为空")

    # 偏旁表
    rad_keys = collections.defaultdict(list)
    rad_names = set()
    for i, r in enumerate(rad_rows, 2):
        tag = f"偏旁表:{i}({r['偏旁']}/{r['名称']})"
        if not r["偏旁"]:
            err(f"{tag} 偏旁为空")
        if not L.KEY_RE.fullmatch(r["小鹤键"]):
            err(f"{tag} 小鹤键非法：{r['小鹤键']!r}")
        if r["首选"] not in ("是", "否"):
            err(f"{tag} 首选列应为 是/否：{r['首选']!r}")
        if not r["状态"].startswith("✅"):
            err(f"{tag} 状态未标 ✅：{r['状态']!r}")
        key = (r["偏旁"], r["名称"], r["小鹤键"], r["首选"])
        if key in rad_names:
            err(f"{tag} 重复行：{key}")
        rad_names.add(key)
        if r["首选"] == "是":
            rad_keys[r["偏旁"]].append(r["小鹤键"])
    for part, keys in rad_keys.items():
        if len(keys) > 1:
            err(f"偏旁 {part} 有多个首选=是 的行：{keys}")

    # 偏僻表
    pp_parts = {}
    for i, r in enumerate(pp_rows, 2):
        tag = f"偏僻表:{i}({r['部件']}/{r['名称']})"
        part = r["部件"]
        if not part:
            err(f"{tag} 部件为空")
        if part in pp_parts:
            err(f"{tag} 部件重复")
        pp_parts[part] = r["小鹤键"]
        if not L.KEY_RE.fullmatch(r["小鹤键"]):
            err(f"{tag} 小鹤键非法：{r['小鹤键']!r}")
        if not r["状态"].startswith("✅"):
            err(f"{tag} 状态未标 ✅：{r['状态']!r}")

    # 笔画字表：拆自身能拆出的只有笔画、拆不出字 → 辅助码=第一笔+第二笔笔画码（单笔字一位），两位码并收反序
    bihua_codes = {}
    for i, r in enumerate(bihua_rows, 2):
        tag = f"笔画字表:{i}({r['字']})"
        ch = r["字"]
        if len(ch) != 1:
            err(f"{tag} 字须为单字")
            continue
        if ch in bihua_codes:
            err(f"{tag} 字重复")
        if ch not in level:
            err(f"{tag} 不在 8105 字表内")
        elif r["等级"] != str(level[ch]):
            err(f"{tag} 等级 {r['等级']!r} != 8105 等级 {level[ch]}")
        s1, s2 = r["第一笔"].strip(), r["第二笔"].strip()
        if s1 not in L.STROKE_CLASS:
            err(f"{tag} 第一笔不是已知笔画名：{s1!r}")
        if s2 != "—" and s2 not in L.STROKE_CLASS:
            err(f"{tag} 第二笔不是已知笔画名：{s2!r}")
        want = L.STROKE_CLASS.get(s1, "") + (L.STROKE_CLASS.get(s2, "") if s2 != "—" else "")
        if r["笔画码"] != want:
            err(f"{tag} 笔画码 {r['笔画码']!r} != 第一笔+第二笔 算出的 {want!r}")
        if not L.CODE_RE.fullmatch(r["笔画码"]):
            err(f"{tag} 笔画码非法：{r['笔画码']!r}")
        strokes = [x.strip() for x in r["拆法"].split("、") if x.strip()]
        if not strokes:
            err(f"{tag} 拆法为空")
        elif strokes[0] != s1 or (s2 != "—" and (len(strokes) < 2 or strokes[1] != s2)):
            err(f"{tag} 拆法 {r['拆法']!r} 前两笔与 第一笔/第二笔 不一致")
        if not r["状态"].startswith("✅"):
            err(f"{tag} 状态未标 ✅：{r['状态']!r}")
        bihua_codes[ch] = r["笔画码"]
        if ch in base_keys:
            brow = next(b for b in base_rows if b["基础字"] == ch)
            if brow["自身两码"] != r["笔画码"]:
                err(f"{tag} 在基础表：自身两码 {brow['自身两码']} != 笔画码 {r['笔画码']}")
            want_rev = r["笔画码"][::-1] if len(r["笔画码"]) == 2 else "—"
            if brow["自身反序"] != want_rev:
                err(f"{tag} 在基础表：自身反序 {brow['自身反序']!r} != {want_rev!r}")

    # 跨表交集（提示即可：按 R7 基础表优先）
    both = sorted(set(base_keys) & set(rad_keys))
    if both:
        diff = [c for c in both if base_keys[c] not in rad_keys[c]]
        if diff:
            warn(f"基础表与偏旁表重复且键不同（基础表优先）：{'、'.join(diff[:20])}"
                 + ("…" if len(diff) > 20 else ""))
    if set(base_keys) & set(pp_parts):
        warn(f"基础表与偏僻表重复（基础表优先）：{'、'.join(sorted(set(base_keys) & set(pp_parts))[:20])}")

    # ---------------- 常见整取排除清单 ----------------
    no_block_common = set()
    if not L.NO_BLOCK_COMMON_TXT.exists():
        err(f"缺少 {L.NO_BLOCK_COMMON_TXT.relative_to(L.ROOT)}")
    else:
        try:
            for lineno, line in enumerate(L.NO_BLOCK_COMMON_TXT.read_text(encoding="utf-8").splitlines(), 1):
                s = line.strip()
                if not s or s.startswith("#"):
                    continue
                if len(s) != 1:
                    err(f"常见整取排除.txt:{lineno} 应为单个汉字：{s!r}")
                    continue
                no_block_common.add(s)
                if s not in level:
                    err(f"常见整取排除.txt:{lineno} {s} 不在 8105")
                elif level[s] != 1:
                    warn(f"常见整取排除.txt:{lineno} {s} 不是一级字（排除无效）")
                if s in base_keys:
                    warn(f"常见整取排除.txt:{lineno} {s} 已在基础表（排除无效）")
        except Exception as e:
            err(f"常见整取排除.txt 读取失败：{e}")

    # ---------------- 生成器人工配置 ----------------
    try:
        B = _load_build_codes()
        for name, d, allow_two in (
            ("OVERRIDES", B.OVERRIDES, True),
            ("EXTRA_CODES", B.EXTRA_CODES, True),
        ):
            for ch, codes in d.items():
                if ch not in level:
                    err(f"{name} 的 {ch} 不在 8105")
                seq = [codes] if isinstance(codes, str) else list(codes)
                for c in seq:
                    if not L.CODE_RE.fullmatch(c):
                        err(f"{name}[{ch}] 非法码：{c!r}")
        for ch, keys in B.MULTI_BLOCK_KEYS.items():
            if ch not in base_keys:
                err(f"MULTI_BLOCK_KEYS 的 {ch} 不在基础表")
            else:
                if not keys or keys[0] != base_keys[ch]:
                    err(f"MULTI_BLOCK_KEYS[{ch}] 首键 {keys[:1]} != 基础表块键 {base_keys[ch]}")
            for k in keys:
                if not L.KEY_RE.fullmatch(k):
                    err(f"MULTI_BLOCK_KEYS[{ch}] 非法键：{k!r}")
        for g in B.STROKE_GLYPH.values():
            if g not in B.STROKE_BLOCK:
                err(f"STROKE_GLYPH 字形 {g!r} 不在 STROKE_BLOCK 集合内")
        for ch in getattr(B, "NO_BLOCK_RAD", set()):
            if ch not in rad_keys:
                warn(f"NO_BLOCK_RAD 的 {ch} 不在偏旁表")
        for ch in getattr(B, "OVERRIDE_DISP", {}):
            if ch not in level:
                err(f"OVERRIDE_DISP 的 {ch} 不在 8105")
        for ch in getattr(B, "OVERRIDE_GLYPH", {}):
            if ch not in level:
                err(f"OVERRIDE_GLYPH 的 {ch} 不在 8105")
        # COMPONENT_EXPAND 允许基础表字（如 阜/黾）：作块时按展开拆，本字自身码仍走基础表
        for ch, parts in getattr(B, "COMPONENT_EXPAND", {}).items():
            if not parts:
                err(f"COMPONENT_EXPAND[{ch}] 为空")
            for p in parts:
                if p not in level:
                    err(f"COMPONENT_EXPAND[{ch}] 部件 {p} 不在 8105")
        for ch, pair in getattr(B, "EDGE_SPLIT", {}).items():
            if not isinstance(pair, (tuple, list)) or len(pair) != 2:
                err(f"EDGE_SPLIT[{ch}] 必须是 (首块位, 尾块位) 两个部件")
                continue
            for p in pair:
                if p not in level and p not in base_keys:
                    err(f"EDGE_SPLIT[{ch}] 部件 {p} 不在 8105/基础表")
        for ch in getattr(B, "OVERRIDES", {}):
            if ch in bihua_codes:
                err(f"OVERRIDES 的 {ch} 已在笔画字表（笔画字一律走笔画字表，OVERRIDES 不生效）")
        for ch in getattr(B, "EXTRA_CODES", {}):
            if ch in bihua_codes:
                err(f"EXTRA_CODES 的 {ch} 已在笔画字表（笔画字的码由笔画字表定，不再叠加附加码）")
    except Exception as e:
        err(f"生成器配置检查失败（导入 build_codes）：{e}")

    if sources_only:
        return errors, warnings

    # ---------------- 派生：码表 ----------------
    if not L.CODE_TABLE.exists():
        err(f"缺少码表产物：{L.CODE_TABLE.relative_to(L.ROOT)}")
        return errors, warnings
    table, nlines = L.parse_code_table(L.CODE_TABLE)
    for ch in order:
        if ch not in table or not table[ch]:
            err(f"码表缺字或无码：{ch}")
    for ch in table:
        if ch not in level:
            err(f"码表出现 8105 之外的字：{ch}")
    for ch, codes in table.items():
        for c in codes:
            if not L.CODE_RE.fullmatch(c):
                err(f"码表 {ch} 非法码：{c!r}")
        if len(set(codes)) != len(codes):
            err(f"码表 {ch} 有重复码：{codes}")
    for ch, code in bihua_codes.items():
        want_codes = [code] + ([code[::-1]] if len(code) == 2 and code[::-1] != code else [])
        if ch in table and table[ch] != want_codes:
            err(f"码表 {ch} 是笔画字应只出 {want_codes}，实际 {table[ch]}")

    # ---------------- 派生：三列 / 一列提示 ----------------
    hint_re = re.compile(r"^(.*) ([A-Z]{1,2}) (\S+)$")
    full = {}
    full_order = []
    if not L.HINTS_FULL.exists():
        err(f"缺少三列提示：{L.HINTS_FULL.relative_to(L.ROOT)}")
    else:
        for lineno, line in enumerate(L.HINTS_FULL.read_text(encoding="utf-8").splitlines(), 1):
            if not line or line.startswith("#"):
                continue
            if "\t" not in line:
                err(f"三列提示:{lineno} 缺 TAB：{line!r}")
                continue
            ch, rest = line.split("\t", 1)
            m = hint_re.match(rest)
            if len(ch) != 1 or not m:
                err(f"三列提示:{lineno} 格式非法：{line!r}")
                continue
            raw, code, disp = m.groups()
            full[ch] = (raw, code, disp)
            full_order.append(ch)
        if full_order != order:
            missing = [c for c in order if c not in full]
            extra = [c for c in full_order if c not in level]
            if missing:
                err(f"三列提示缺字 {len(missing)} 个：{''.join(missing[:20])}")
            if extra:
                err(f"三列提示多字 {len(extra)} 个：{''.join(extra[:20])}")
            if not missing and not extra and len(full_order) == len(order):
                err("三列提示顺序与 8105 不一致")
        for ch, (raw, code, disp) in full.items():
            if ch in table and table[ch] and code != table[ch][0]:
                err(f"三列提示 {ch} 键位 {code} != 码表首选 {table[ch][0]}")
            if not disp.strip():
                err(f"三列提示 {ch} 第三列为空")

    if not L.HINTS_1COL.exists():
        err(f"缺少一列提示：{L.HINTS_1COL.relative_to(L.ROOT)}")
    else:
        one = {}
        one_order = []
        for lineno, line in enumerate(L.HINTS_1COL.read_text(encoding="utf-8").splitlines(), 1):
            if not line or line.startswith("#"):
                continue
            if "\t" not in line:
                err(f"一列提示:{lineno} 缺 TAB：{line!r}")
                continue
            ch, val = line.split("\t", 1)
            if len(ch) != 1:
                err(f"一列提示:{lineno} 行首不是单字：{line!r}")
                continue
            if not val.strip() and val != " ":
                err(f"一列提示:{lineno} {ch} 名称为空（应至少保留一个空格占位）")
            one[ch] = val
            one_order.append(ch)
        if one_order != order:
            err("一列提示缺字/多字/顺序与 8105 不一致")
        for ch, val in one.items():
            if ch in full:
                disp = full[ch][2]
                if val != disp and not (not val.strip() and not disp.strip()):
                    err(f"一列提示 {ch} 与三列第 3 列不一致：{val!r} vs {disp!r}")
        if check_rime:
            rp = L.rime_chaifen()
            if not rp.exists():
                err(f"Rime 拆解提示不存在：{rp}")
            else:
                rime = {}
                for lineno, line in enumerate(rp.read_text(encoding="utf-8").splitlines(), 1):
                    if not line or line.startswith("#"):
                        continue
                    if "\t" not in line:
                        err(f"Rime chaifen.txt:{lineno} 缺 TAB：{line!r}")
                        continue
                    ch, val = line.split("\t", 1)
                    rime[ch] = val
                if len(rime) != len(one):
                    err(f"Rime chaifen.txt 条数 {len(rime)} != 一列提示 {len(one)}")
                diff = [ch for ch in one if rime.get(ch) != one[ch]]
                if diff:
                    err(f"Rime chaifen.txt 与一列提示不一致 {len(diff)} 字（如 {''.join(diff[:10])}）")

    return errors, warnings


def main(argv=None):
    ap = argparse.ArgumentParser(description="富贵码真源与产物一致性校验（只读）")
    ap.add_argument("--sources-only", action="store_true", help="只校验源表与生成器配置")
    ap.add_argument("--check-rime", action="store_true", help="另核对 Rime chaifen.txt 与一列提示一致")
    args = ap.parse_args(argv)
    errors, warnings = validate(sources_only=args.sources_only, check_rime=args.check_rime)
    for w in warnings:
        print(f"[警告] {w}")
    for e in errors:
        print(f"[错误] {e}")
    print(f"校验完成：错误 {len(errors)}，警告 {len(warnings)}"
          + ("（仅源表）" if args.sources_only else ""))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())