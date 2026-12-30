# -*- coding: utf-8 -*-
"""富贵码 · 真源与产物一致性校验（只读，不改任何文件）

何时用：改完两本真源表/生成器后跑（rebuild_all_outputs_and_show_git_diff.py 会自动先调 --sources-only、
生成后再调全量校验）；--check-rime 另核对 Rime 的 lua/data/chaifen.txt 是否与一列提示一致；只读校验。

真源：
- docs/09-块体系/块表.tsv —— 一个字形一行（块的身份）
- docs/09-块体系/字表.tsv —— 一个字一行（字的自身码）
- docs/09-块体系/单字补码清单.tsv —— 一个字一行（字级补码）

用法：
    python tools/validate_source_tables_and_generated_outputs.py                 # 校验两本真源 + 生成器配置 + 码表/提示产物
    python tools/validate_source_tables_and_generated_outputs.py --sources-only  # 只校验真源表与生成器配置
    python tools/validate_source_tables_and_generated_outputs.py --check-rime    # 另核对 Rime lua/data/chaifen.txt 是否与一列提示一致

退出码：0 = 无错误（警告不影响）；1 = 有错误。
"""
from __future__ import annotations

import argparse
import collections
import re
import sys
import unicodedata

import fuguima_shared_config_and_tsv_io as L


def _load_build_code_table_and_decomposition_hints():
    """延迟导入生成器，确保脚本从 tools/ 下任意位置运行都能找到同目录模块。"""
    import build_code_table_and_decomposition_hints
    return build_code_table_and_decomposition_hints


# 七类笔画码 → 笔画块名称（单字）；笔画字提示第三列只写这一列名字，与码字母一一对应
BIHUA_SEVEN_NAME = {"H": "横", "U": "竖", "P": "撇", "N": "捺", "D": "点", "V": "折", "G": "钩"}


# 带调拼音（名音列）：只允许带声调的拼音字母；必须至少含一个带调字母
PINYIN_RE = re.compile(r"^[a-zāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜüńňǹḿ]+$")
TONE_MARKS = set("āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜńňǹḿ")
STROKE_NAMES = ["横", "竖", "撇", "捺", "折", "钩", "点"]
DIRECTION_NAMES = {"上", "下", "左", "右"}


def strip_marks(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if not unicodedata.combining(c)).replace("ü", "u").lower()


def exp_key(pinyin_str: str) -> str:
    """带调拼音 → 富贵码键（zh→V / ch→I / sh→U，其余首字母大写）。"""
    p = strip_marks(pinyin_str)
    if not p:
        return ""
    if p.startswith("zh"):
        return "V"
    if p.startswith("ch"):
        return "I"
    if p.startswith("sh"):
        return "U"
    return p[0].upper()


def check_pinyin(s: str) -> bool:
    return bool(s) and bool(PINYIN_RE.fullmatch(s)) and any(ch in TONE_MARKS for ch in s)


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

    # ---------------- 两本真源 ----------------
    tables = {}
    for label, path, cols in (
        ("块表", L.BLOCK_TSV, L.BLOCK_COLS),
        ("字表", L.CHAR_TSV, L.CHAR_COLS),
    ):
        try:
            header, rows = L.read_tsv(path)
            if header != cols:
                err(f"{label}表头不符：{path.name} 实际 {header}，期望 {cols}")
            tables[label] = (header, rows)
        except Exception as e:
            err(f"{label}读取失败：{e}")
    if len(tables) != 2:
        return errors, warnings

    _, block_rows = tables["块表"]
    _, char_rows = tables["字表"]

    # ---------------- 块表 ----------------
    block_by_glyph = {}
    name_to = {}          # 名称 → 键（同名必须同键）
    block_keys = {}       # 作块=是 的块表字形 → 键（给生成器配置检查用）
    for i, r in enumerate(block_rows, 2):
        g, nm = r["字形"], r["名称"]
        tag = f"块表:{i}({g}/{nm})"
        if not g or g != g.strip() or any(c.isspace() for c in g):
            err(f"{tag} 字形为空或含空白：{g!r}")
        if g in block_by_glyph:
            err(f"{tag} 字形重复")
        block_by_glyph[g] = r
        if not nm:
            err(f"{tag} 名称必填（空＝同字已取消）")
        elif len(nm) != 1:
            err(f"{tag} 名称须为单字：{nm!r}")
        if not L.KEY_RE.fullmatch(r["键"]):
            err(f"{tag} 键非法：{r['键']!r}")
        bsk = r["并收键"]
        if bsk and (not L.KEY_RE.fullmatch(bsk) or bsk == r["键"]):
            err(f"{tag} 并收键非法：{bsk!r}")
        pys = [p.strip() for p in r["名音"].split("；") if p.strip()]
        if not pys:
            err(f"{tag} 名音为空")
        for p in pys:
            if not check_pinyin(p):
                err(f"{tag} 名音不是带调拼音：{p!r}")
        if bsk and len(pys) != 2:
            err(f"{tag} 有并收键时名音须写两个读音（主；次）：{r['名音']!r}")
        if not bsk and len(pys) > 2:
            err(f"{tag} 名音多于一个读音但没写并收键：{r['名音']!r}")
        if r["取键"] not in L.BLOCK_QUJIAN:
            err(f"{tag} 取键非法：{r['取键']!r}")
        if r["归类"] not in L.BLOCK_GUILEI:
            err(f"{tag} 归类非法：{r['归类']!r}")
        if r["作块"] not in L.BLOCK_ZUOKUAI:
            err(f"{tag} 作块列应为 是/否：{r['作块']!r}")
        if r["状态"] not in L.BLOCK_STATUS:
            err(f"{tag} 状态非法：{r['状态']!r}")
        if r["状态"] == "✅ 已审":
            pass
        # 取键与键的对应
        if pys:
            main_py = pys[0]
            want_key = exp_key(main_py)
            if r["键"] != want_key:
                err(f"{tag} 键 {r['键']} != 名音主读 {main_py} 的声母键 {want_key}")
            if bsk and len(pys) == 2 and bsk != exp_key(pys[1]):
                err(f"{tag} 并收键 {bsk} != 名音次读 {pys[1]} 的声母键 {exp_key(pys[1])}")
        if bsk and r["取键"] != "本音":
            err(f"{tag} 有并收键的应取键=本音：{r['取键']!r}")
        if bsk and r["归类"] != "整字块":
            err(f"{tag} 有并收键的应为整字块：{r['归类']!r}")
        if r["取键"] in ("近似", "方向", "自定义") and not r["依据"].strip():
            err(f"{tag} 取键={r['取键']} 时依据不能为空")
        if r["取键"] == "方向" and nm not in DIRECTION_NAMES:
            err(f"{tag} 取键=方向 名称应为 上/下/左/右：{nm!r}")
        if r["双码根名称"].strip():
            parts = [p.strip() for p in re.split(r"[·・]", r["双码根名称"]) if p.strip()]
            if not r["双码方式"].strip():
                err(f"{tag} 非双码块不应填 双码根名称：{r['双码根名称']!r}")
            elif not parts or len(parts) > 2 or any(len(p) != 1 for p in parts):
                err(f"{tag} 双码根名称应为单个名称字或「首 · 尾」：{r['双码根名称']!r}")
        if r["归类"] == "笔画块":
            if nm not in STROKE_NAMES:
                err(f"{tag} 笔画块名称应为七类笔画名：{nm!r}")
            if bsk:
                err(f"{tag} 笔画块不该有并收键")
        if nm:
            # 同名必须同键；名音允许不同（多音名称按字形实际叫法写，如 爪 zhǎo / 爪字头 zhuǎ）
            cur = name_to.get(nm)
            if cur and cur != r["键"]:
                err(f"{tag} 同名「{nm}」键不一致：{cur} vs {r['键']}")
            name_to.setdefault(nm, r["键"])
        if r["作块"] == "是":
            block_keys[g] = r["键"]

    # ---------------- 字表 ----------------
    char_by = {}
    bihua_codes = {}
    for i, r in enumerate(char_rows, 2):
        ch = r["字"]
        tag = f"字表:{i}({ch})"
        if len(ch) != 1:
            err(f"{tag} 字须为单字")
            continue
        if ch in char_by:
            err(f"{tag} 字重复")
        char_by[ch] = r
        if ch not in level and ch not in ("丷", "⺍"):
            err(f"{tag} 不在 8105 字表内（仅 丷/⺍ 两个基础部件例外）")
        elif ch in level and r["等级"] != str(level[ch]):
            err(f"{tag} 等级 {r['等级']!r} != 8105 等级 {level[ch]}")
        if r["规则"] not in L.CHAR_RULE:
            err(f"{tag} 规则非法：{r['规则']!r}")
        if r["状态"] not in L.BLOCK_STATUS:
            err(f"{tag} 状态非法：{r['状态']!r}")
        prim, rev = r["自身两码"], r["自身反序"]
        if not L.CODE_RE.fullmatch(prim):
            err(f"{tag} 自身两码非法：{prim!r}")
        if len(prim) == 1:
            if rev != "—":
                err(f"{tag} 单码的自身反序应为 —，实际 {rev!r}")
        elif len(prim) == 2 and rev != prim[::-1]:
            err(f"{tag} 自身反序 {rev!r} != {prim[::-1]!r}")
        if r["规则"] == "笔画":
            s1, s2 = r["第一笔"].strip(), r["第二笔"].strip()
            if s1 not in L.STROKE_CLASS:
                err(f"{tag} 第一笔不是已知笔画名：{s1!r}")
            if s2 != "—" and s2 not in L.STROKE_CLASS:
                err(f"{tag} 第二笔不是已知笔画名：{s2!r}")
            want = L.STROKE_CLASS.get(s1, "") + (L.STROKE_CLASS.get(s2, "") if s2 != "—" else "")
            if prim != want:
                err(f"{tag} 自身两码 {prim!r} != 第一笔+第二笔 算出的 {want!r}")
            strokes = [x.strip() for x in r["笔顺"].split("、") if x.strip()]
            if not strokes:
                err(f"{tag} 笔顺为空")
            elif strokes[0] != s1 or (s2 != "—" and (len(strokes) < 2 or strokes[1] != s2)):
                err(f"{tag} 笔顺 {r['笔顺']!r} 前两笔与 第一笔/第二笔 不一致")
            if r["自身拆法"].strip():
                err(f"{tag} 规则=笔画 的自身拆法应为空：{r['自身拆法']!r}")
            bihua_codes[ch] = prim
        else:  # 自身拆法
            if not r["自身拆法"].strip():
                err(f"{tag} 自身拆法为空")
            for col in ("第一笔", "第二笔", "笔顺"):
                if r[col].strip():
                    err(f"{tag} 规则=自身拆法 时 {col} 列应为空：{r[col]!r}")

    # 自拆字若有笔画行同码（老口径检查）：不再需要；两表合一后无交叉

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
                if s in block_keys:
                    warn(f"常见整取排除.txt:{lineno} {s} 已在块表（排除无效）")
        except Exception as e:
            err(f"常见整取排除.txt 读取失败：{e}")

    # ---------------- 生成器人工配置 ----------------
    try:
        B = _load_build_code_table_and_decomposition_hints()
        for name, d in (("OVERRIDES", B.OVERRIDES),):
            for ch, codes in d.items():
                if ch not in level:
                    err(f"{name} 的 {ch} 不在 8105")
                seq = [codes] if isinstance(codes, str) else list(codes)
                for c in seq:
                    if not L.CODE_RE.fullmatch(c):
                        err(f"{name}[{ch}] 非法码：{c!r}")
        for g in B.STROKE_GLYPH.values():
            if g not in B.STROKE_BLOCK:
                err(f"STROKE_GLYPH 字形 {g!r} 不在 STROKE_BLOCK 集合内")
        for ch in getattr(B, "OVERRIDE_DISP", {}):
            if ch not in level:
                err(f"OVERRIDE_DISP 的 {ch} 不在 8105")
        for ch in getattr(B, "OVERRIDE_GLYPH", {}):
            if ch not in level:
                err(f"OVERRIDE_GLYPH 的 {ch} 不在 8105")
        for ch, parts in getattr(B, "COMPONENT_EXPAND", {}).items():
            if not parts:
                err(f"COMPONENT_EXPAND[{ch}] 为空")
            for p in parts:
                if p not in level and p not in block_keys:
                    err(f"COMPONENT_EXPAND[{ch}] 部件 {p} 不在 8105/块表（作块=是）")
        for ch, pair in getattr(B, "EDGE_SPLIT", {}).items():
            if not isinstance(pair, (tuple, list)) or len(pair) != 2:
                err(f"EDGE_SPLIT[{ch}] 必须是 (首块位, 尾块位) 两个部件")
                continue
            for p in pair:
                if p not in level and p not in block_keys:
                    err(f"EDGE_SPLIT[{ch}] 部件 {p} 不在 8105/块表")
        for ch in getattr(B, "OVERRIDES", {}):
            if ch in bihua_codes:
                err(f"OVERRIDES 的 {ch} 已在字表笔画行（笔画字一律走笔画规则，OVERRIDES 不生效）")
    except Exception as e:
        err(f"生成器配置检查失败（导入 build_code_table_and_decomposition_hints）：{e}")

    # ---------------- 单字补码清单（字级真源） ----------------
    extra_rows = []
    try:
        header, rows = L.read_tsv(L.CHAR_EXTRA_TSV)
        if header != L.CHAR_EXTRA_COLS:
            err(f"单字补码清单表头不符：实际 {header}，期望 {L.CHAR_EXTRA_COLS}")
        if not rows:
            err("单字补码清单为空")
        seen_extra = set()
        for i, r in enumerate(rows, 2):
            ch = r["字"]
            tag = f"单字补码清单:{i}({ch})"
            extra_rows.append(r)
            if len(ch) != 1:
                err(f"{tag} 字须为单字：{ch!r}")
            elif ch in seen_extra:
                err(f"{tag} 字重复")
            seen_extra.add(ch)
            if ch not in level:
                err(f"{tag} 字不在 8105")
            if ch in bihua_codes:
                err(f"{tag} 是字表笔画字（笔画字不叠补码）")
            if not check_pinyin(r["本音"]):
                err(f"{tag} 本音不是带调拼音：{r['本音']!r}")
            if not L.CODE_RE.fullmatch(r["默认码"]):
                err(f"{tag} 默认码非法：{r['默认码']!r}")
            if not L.CODE_RE.fullmatch(r["补码"]):
                err(f"{tag} 补码非法：{r['补码']!r}")
            if r["默认码"] == r["补码"]:
                err(f"{tag} 补码与默认码相同：{r['补码']!r}")
            if len(r["默认码"]) == 2 and r["补码"] == r["默认码"][::-1]:
                err(f"{tag} 补码不能是默认码反序：默认 {r['默认码']} / 补 {r['补码']}")
            for col in ("默认拆法", "补拆法", "补原字形", "说明"):
                if not r[col].strip():
                    err(f"{tag} {col} 为空")
    except Exception as e:
        err(f"单字补码清单读取失败：{e}")

    # ---------------- 双码清单（块级展示清单） ----------------
    dual_tsv = L.ROOT / "docs" / "09-块体系" / "双码清单.tsv"
    dual_cols = ["字形", "本音", "本音键", "双码方式", "双码根", "双码键", "理由"]
    if not dual_tsv.exists():
        err(f"缺少 {dual_tsv.relative_to(L.ROOT)}")
    else:
        try:
            header, rows = L.read_tsv(dual_tsv)
            if header != dual_cols:
                err(f"双码清单表头不符：实际 {header}，期望 {dual_cols}")
            if not rows:
                err("双码清单为空")
            seen_dual = set()
            for i, r in enumerate(rows, 2):
                g = r["字形"]
                tag = f"双码清单:{i}({g})"
                if len(g) != 1 and not g:
                    err(f"{tag} 字形为空")
                if g in seen_dual:
                    err(f"{tag} 字形重复")
                seen_dual.add(g)
                if not check_pinyin(r["本音"]):
                    err(f"{tag} 本音不是带调拼音：{r['本音']!r}")
                if not L.KEY_RE.fullmatch(r["本音键"]):
                    err(f"{tag} 本音键非法：{r['本音键']!r}")
                if r["双码方式"] not in ("简化", "近似"):
                    err(f"{tag} 双码方式非法：{r['双码方式']!r}")
                if not r["双码根"].strip() or not r["双码键"].strip() or not r["理由"].strip():
                    err(f"{tag} 双码根/双码键/理由不能为空")
                br = block_by_glyph.get(g)
                if not br:
                    err(f"{tag} 字形不在块表")
                elif not br["双码方式"].strip():
                    err(f"{tag} 字形在块表不是双码块")
                elif br["双码方式"] != r["双码方式"]:
                    err(f"{tag} 双码方式与块表不一致：{r['双码方式']!r} vs {br['双码方式']!r}")
            dual_block = {g for g, br in block_by_glyph.items() if br["双码方式"].strip()}
            missing = sorted(dual_block - seen_dual)
            extra_g = sorted(seen_dual - dual_block)
            if missing:
                err(f"双码清单缺块表双码字形：{''.join(missing)}")
            if extra_g:
                err(f"双码清单多出非双码字形：{''.join(extra_g)}")
        except Exception as e:
            err(f"双码清单读取失败：{e}")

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

    # 单字补码清单 ↔ 码表：默认码 = 码表首选；补码（及反序）都在码表里
    for r in extra_rows:
        ch, dflt, extra = r["字"], r["默认码"], r["补码"]
        if ch not in table:
            continue
        if table[ch][0] != dflt:
            err(f"单字补码清单 {ch} 默认码 {dflt} != 码表首选 {table[ch][0]}")
        if extra not in table[ch]:
            err(f"单字补码清单 {ch} 补码 {extra} 不在码表 {table[ch]}")
        rev = extra[::-1]
        if len(extra) == 2 and rev != extra and rev not in table[ch]:
            err(f"单字补码清单 {ch} 补码反序 {rev} 不在码表 {table[ch]}")

    # ---------------- 派生：三列 / 一列提示 ----------------
    hint_re = re.compile(r"^(.*) ([A-Z]{1,2}(?:/[A-Z]{1,2})*) (\S+)$")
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
            # 三列，空格分开；有两套码的字每一列都用 / 并排写两套：口人/冂大 KR/XD 口人/下大
            m = hint_re.match(rest)
            if len(ch) != 1 or not m:
                err(f"三列提示:{lineno} 格式非法：{line!r}")
                continue
            raw_c, code_c, disp_c = m.groups()
            raws, codes_c, disps = raw_c.split("/"), code_c.split("/"), disp_c.split("/")
            if not (len(raws) == len(codes_c) == len(disps)):
                err(f"三列提示:{lineno} 三列斜杠套数不一致：{line!r}")
                continue
            sets = list(zip(raws, codes_c, disps))
            full[ch] = sets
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
        for ch, sets in full.items():
            codes_in_set = [code for (_raw, code, _disp) in sets]
            for _raw, code, disp in sets:
                if ch in table and table[ch] and code not in table[ch]:
                    err(f"三列提示 {ch} 键位 {code} 不在码表 {table[ch]} 里")
                if not disp.strip():
                    err(f"三列提示 {ch} 第三列为空")
            if ch in bihua_codes:
                # 笔画字第三列只写七类块名单字（横/竖/撇/捺/折/钩/点），与码字母一一对应，不写完整笔画名
                s1, s2 = char_by[ch]["第一笔"].strip(), char_by[ch]["第二笔"].strip()
                ss = [s1] + ([s2] if s2 != "—" else [])
                want_disp = "".join(BIHUA_SEVEN_NAME[L.STROKE_CLASS[s]] for s in ss)
                for _raw, _code, disp in sets:
                    if disp != want_disp:
                        err(f"三列提示 {ch} 是笔画字，第三列应为七类块名单字 {want_disp!r}，实际 {disp!r}")
            if ch in table and table[ch] and codes_in_set:
                if codes_in_set[0] != table[ch][0]:
                    err(f"三列提示 {ch} 首选键位 {codes_in_set[0]} != 码表首选 {table[ch][0]}")
                # 码表有几套（去反序），提示就应写几套
                reps = []
                seen = set()
                for c in table[ch]:
                    if c in seen:
                        continue
                    reps.append(c)
                    seen.add(c)
                    seen.add(c[::-1])
                if set(codes_in_set) != set(reps) or len(codes_in_set) != len(sets):
                    err(f"三列提示 {ch} 套数/键位与码表不一致：提示 {codes_in_set} vs 码表 {reps}")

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
                raw = "/".join(t[0] for t in full[ch])
                disp = "/".join(t[2] for t in full[ch])
                want = raw + " " + (disp if disp.strip() else " ")
                if val != want:
                    err(f"一列提示 {ch} 与三列第 1 列＋第 3 列不一致：{val!r} vs {want!r}")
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

    # ---------------- 派生：拆字查询表（第六区 单字双码区） ----------------
    lookup = L.ROOT / "用户手册-拆字查询表.md"
    if not lookup.exists():
        err("缺少用户手册-拆字查询表.md")
    else:
        lines = lookup.read_text(encoding="utf-8").splitlines()
        want_head = f"## 六、单字双码区（{len(extra_rows)}）"
        try:
            h = lines.index(want_head)
        except ValueError:
            err(f"拆字查询表缺少第六区标题或数量不符：期望 {want_head!r}")
            h = -1
        if h >= 0:
            sec = []
            for line in lines[h + 1:]:
                if line.startswith("## "):
                    break
                if line.strip().startswith("|"):
                    sec.append(line.strip())
            want_cols = ["字", "本音", "默认拆法", "默认码", "补拆法", "补码", "说明"]
            if not sec:
                err("拆字查询表第六区没有表格")
            else:
                got_cols = [c.strip() for c in sec[0].strip("|").split("|")]
                if got_cols != want_cols:
                    err(f"拆字查询表第六区列不符：{got_cols}")
                want_rows = []
                for r in sorted(extra_rows, key=lambda x: (strip_marks(x["本音"]), x["本音"], x["补码"], x["字"])):
                    want_rows.append([r[c] for c in want_cols])
                got_rows = []
                for line in sec[2:]:
                    got_rows.append([c.strip() for c in line.strip("|").split("|")])
                if got_rows != want_rows:
                    err(f"拆字查询表第六区内容与单字补码清单不一致：{len(got_rows)} 行 vs {len(want_rows)} 行")

    return errors, warnings


def main(argv=None):
    ap = argparse.ArgumentParser(description="富贵码真源与产物一致性校验（只读）")
    ap.add_argument("--sources-only", action="store_true", help="只校验真源表与生成器配置")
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