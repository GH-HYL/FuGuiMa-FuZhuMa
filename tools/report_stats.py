#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""富贵码 · 统计计算与文档数据核对（只读报表，不改任何文件）

用途：调整字块 / 码表之后，文档（尤其 README.md）里的统计数字、比率、版本号容易过期。
本脚本负责「统计计算 + 核对 + 汇报」，不负责改文档；由 AI 按报表去更新正文。

它做三件事：
1. 从源表 / 码表 / 评测报告现算当前统计值，并列出每个值的计算公式与来源；
2. 按登记的句式规则扫描现行 md 文档，找出「写了旧数字 / 旧版本号」的位置（文件:行号、现值、应值）；
3. 汇总每个统计项被核对了多少处，方便确认没有漏检。

不扫描：docs/99-更新记录/**、docs/归档/**（历史留痕不抹）、脚本自动生成的
评测报告 / 争议字清单 / 基础块表；以及各文档「变更记录 / 更新记录 / 版本记录」小节、
以日期开头的流水行、「首轮基线」历史小节。

用法：
  python tools/report_stats.py                 # 公式 + 当前值 + 需更新位置（详细）
  python tools/report_stats.py --values-only   # 只看公式与当前值
  python tools/report_stats.py --quiet         # 只打印汇总与需更新位置
退出码：有待更新位置返回 1，否则 0。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fugui_lib as L

ROOT = L.ROOT
REPORT_EVAL = ROOT / "docs" / "02-设计流程" / "评测报告-v0.1.md"
RULE_CARD = ROOT / "docs" / "01-设计理念" / "09-拆字规则卡.md"

SKIP_PATH_PARTS = (
    "docs/99-更新记录/",
    "docs/归档/",
)
AUTO_FILES = {
    "docs/02-设计流程/评测报告-v0.1.md",
    "码表/争议字清单-v0.1.md",
    "docs/基础块表.md",
}
SKIP_HEADING_KEYS = ("变更记录", "更新记录", "版本记录", "首轮基线", "历史流水", "历史快照")


# ------------------------------------------------------------------ 统计计算


def _read_tsv(path: Path):
    header, rows = L.read_tsv(path)
    return rows


def parse_eval_report():
    """从评测报告-v0.1.md 解析统计族表与两张动态表，返回 dict。"""
    out = {}
    text = REPORT_EVAL.read_text(encoding="utf-8")
    secs = re.split(r"(?m)^## ", text)

    def table_rows(sec):
        rows = []
        for ln in sec.splitlines():
            if ln.startswith("|") and "---" not in ln:
                cells = [c.strip() for c in ln.strip().strip("|").split("|")]
                rows.append(cells)
        return rows

    # 3. 静态同音重码族
    for sec in secs:
        if "静态同音重码族" in sec.splitlines()[0]:
            for cells in table_rows(sec):
                if cells and cells[0] in ("富贵码", "自然码") and len(cells) >= 8:
                    who = "fu" if cells[0] == "富贵码" else "zrm"
                    out[who + "_dup"] = {
                        "families": cells[1], "syllables": cells[2], "chars": cells[3], "pct": cells[4],
                        "f2": cells[5], "f3": cells[6], "f4": cells[7],
                    }
        # 4/5. 动态表
        m = re.search(r"单字动态模拟：(全量 8105|一级 3500)", sec.splitlines()[0])
        if m:
            scope = "all" if "全量" in m.group(1) else "lv1"
            for cells in table_rows(sec):
                if len(cells) >= 8 and cells[0] in ("富贵码", "自然码") and re.match(r"^[012] 位$", cells[1]):
                    who = "fu" if cells[0] == "富贵码" else "zrm"
                    out[f"{who}_{scope}_{cells[1][0]}"] = {
                        "sample": cells[2], "pref": cells[3], "t3": cells[4], "t5": cells[5],
                        "flip": cells[6], "avg": cells[7],
                    }
    # 单字母码 & 样本等（从正文核对）
    m = re.search(r"首码单字母码 \*\*(\d+)\*\* 字", text)
    if m:
        out["single_from_report"] = m.group(1)
    return out


def compute_facts():
    facts: dict[str, object] = {}
    formulas: dict[str, tuple[str, str]] = {}

    def put(key, value, formula, source):
        facts[key] = str(value)
        formulas[key] = (formula, source)

    # 8105 字表
    lv = _read_tsv(L.DATA_8105)
    by_level = {}
    for r in lv:
        by_level[r["等级"]] = by_level.get(r["等级"], 0) + 1
    put("lv_total", len(lv), "8105.tsv 数据行数", "tools/data/8105.tsv")
    for k in ("1", "2", "3"):
        put(f"lv{k}", by_level.get(k, 0), f"8105.tsv 中等级={k} 的行数", "tools/data/8105.tsv")

    # 基础表
    base = _read_tsv(L.BASE_TSV)
    put("base", len(base), "基础拆解字表.tsv 数据行数（去表头）", "docs/07-基础拆解字/基础拆解字表.tsv")
    put("base_rad", sum(1 for r in base if r["类别"].strip() == "成字部首"), "基础表中「类别=成字部首」行数", "同上")
    put("base_unit", sum(1 for r in base if r["类别"].strip() == "整字单位"), "基础表中「类别=整字单位」行数", "同上")
    put("base_part", sum(1 for r in base if r["类别"].strip() == "基础部件"), "基础表中「类别=基础部件」行数（丷/⺍ 点块）", "同上")
    put("base_set", sum(1 for r in base if "已定" in r["状态"]), "基础表中「状态」含「已定」行数", "同上")
    put("base_rev", sum(1 for r in base if "已审" in r["状态"]), "基础表中「状态」含「已审」行数", "同上")

    # 偏旁表 / 偏僻表
    rad = _read_tsv(L.RAD_TSV)
    put("rad_rows", len(rad), "偏旁命名表.tsv 数据行数", "docs/06-偏旁命名/偏旁命名表.tsv")
    put("rad_uniq", len({r["偏旁"] for r in rad}), "偏旁命名表.tsv「偏旁」列去重数", "同上")
    pp = _read_tsv(L.PP_TSV)
    put("pp", len(pp), "偏僻部件表.tsv 数据行数", "docs/06-偏旁命名/偏僻部件表.tsv")
    # 单码字表（第68批）
    single_tbl = _read_tsv(L.SINGLE_TSV)
    put("single_tbl", len(single_tbl), "单码字表.tsv 数据行数（去表头）", "docs/08-单码字/单码字表.tsv")
    put("single_tbl_lv1", sum(1 for r in single_tbl if r["等级"] == "1"), "单码字表.tsv 中等级=1 的行数", "同上")
    put("single_tbl_lv2", sum(1 for r in single_tbl if r["等级"] == "2"), "单码字表.tsv 中等级=2 的行数", "同上")
    put("single_tbl_lv3", sum(1 for r in single_tbl if r["等级"] == "3"), "单码字表.tsv 中等级=3 的行数", "同上")
    put("single_notbase", sum(1 for r in single_tbl if r["字"] not in {b["基础字"] for b in base}),
        "单码字表.tsv 中不在基础表的行数", "docs/08-单码字/单码字表.tsv")

    # 码表
    raw = L.CODE_TABLE.read_bytes()
    put("kb", round(len(raw) / 1024), "码表文件字节数 ÷ 1024 四舍五入", "码表/富贵码-v0.1.txt")
    table = {}
    rows = 0
    for line in raw.decode("utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        ch, code = s.split("=", 1)
        table.setdefault(ch, []).append(code)
        rows += 1
    put("rows", rows, "码表非注释且含「=」的行数（数据行，不含 6 行注释头）", "码表/富贵码-v0.1.txt")
    put("chars", len(table), "码表数据行中「字」去重数", "同上")
    put("avg", f"{rows / max(len(table), 1):.2f}", "数据行数 ÷ 有码字数（保留两位）", "同上")
    first_len = {len(v[0]) for v in table.values()}
    put("pref1", sum(1 for v in table.values() if len(v[0]) == 1), "每字首行码长度为 1 的字数", "同上")
    put("pref2", sum(1 for v in table.values() if len(v[0]) == 2), "每字首行码长度为 2 的字数", "同上")
    put("single", sum(1 for v in table.values() if len(v[0]) == 1), "单字母码（首行码长度=1）字数", "同上")

    # 排除清单 / 派生组 / 变更单批次 / 规则卡版本
    ex_lines = [l.strip() for l in L.NO_BLOCK_COMMON_TXT.read_text(encoding="utf-8").splitlines()
                if l.strip() and not l.strip().startswith("#")]
    put("excl", len(ex_lines), "常见整取排除.txt 非注释、非空行数", "tools/data/常见整取排除.txt")
    derived = sorted(p for p in (ROOT / "派生码表").glob("富贵码-v*.txt"))
    put("derived_groups", len(derived), "派生码表/ 下 富贵码-v*.txt 文件数（每个声母组一张）", "派生码表/")
    batches = []
    for p in (L.CHANGES_DIR).glob("第*批*.json"):
        m = re.match(r"第(\d+)批", p.name)
        if m:
            batches.append(int(m.group(1)))
    put("batch", max(batches) if batches else 0, "tools/changes/第N批*.json 的最大 N", "tools/changes/")
    m = re.search(r"·\s*v(2\.\d+)", RULE_CARD.read_text(encoding="utf-8").splitlines()[0])
    put("rule_ver", "v" + m.group(1) if m else "?", "拆字规则卡标题里的版本号", "docs/01-设计理念/09-拆字规则卡.md")

    # 争议字清单里的生成来源分布
    disp = L.DISPUTE_MD.read_text(encoding="utf-8") if L.DISPUTE_MD.exists() else ""
    m = re.search(r"生成来源：单码字\s*(\d+)、基础表直用\s*(\d+)、IDS 算法\s*(\d+)、人工覆盖\s*(\d+)、独体字笔画暂定\s*(\d+)、偏僻表单码\s*(\d+)", disp)
    for key, name, idx in (("src_single", "单码字", 1), ("src_base", "基础表直用", 2), ("src_ids", "IDS 算法", 3),
                           ("src_override", "人工覆盖", 4), ("src_atom", "独体字笔画暂定", 5), ("src_pp", "偏僻表单码", 6)):
        put(key, m.group(idx) if m else "?", f"争议字清单「生成来源」一段的{name}数", "码表/争议字清单-v0.1.md")

    # 评测报告
    ev = parse_eval_report()
    for who, wname in (("fu", "富贵码"), ("zrm", "自然码")):
        d = ev.get(who + "_dup")
        if d:
            for k, desc in (("families", "重码族数"), ("syllables", "涉及音节数"), ("chars", "涉及字数"),
                            ("pct", "涉及字数占 8105 比例（评测报告原值）"), ("f2", "2 字族数"),
                            ("f3", "3 字族数"), ("f4", "≥4 字族数")):
                put(f"{who}_dup_{k}", d[k], f"评测报告 §3 静态同音重码族表：{wname}·{desc}", "docs/02-设计流程/评测报告-v0.1.md")
    scope_name = {"all": "全量 8105", "lv1": "一级 3500"}
    for scope in ("all", "lv1"):
        for digit in ("1", "2"):
            d = ev.get(f"fu_{scope}_{digit}")
            if not d:
                continue
            for k, desc in (("sample", "样本字数"), ("pref", "+%s 位首选率" % digit), ("t3", "前 3 命中率"),
                            ("t5", "前 5 命中率"), ("flip", "翻页率(>5)"), ("avg", "平均候选数")):
                put(f"fu_{scope}_{digit}_{k}", d[k], f"评测报告「{scope_name[scope]}」动态表：富贵码 {digit} 位·{desc}",
                    "docs/02-设计流程/评测报告-v0.1.md")
            d = ev.get(f"zrm_{scope}_{digit}")
            if d:
                for k, desc in (("pref", "+%s 位首选率" % digit), ("flip", "翻页率(>5)")):
                    put(f"zrm_{scope}_{digit}_{k}", d[k], f"评测报告「{scope_name[scope]}」动态表：自然码 {digit} 位·{desc}",
                        "docs/02-设计流程/评测报告-v0.1.md")
    return facts, formulas


# ------------------------------------------------------------------ 文档核对规则
# 每条： (正则, [依次对应的 fact key 或 None], 说明)
# 正则里每个捕获组按顺序对应 keys 里的项；值为 None 的组只匹配不核对（如 8105、字面量）。
RULES: list[tuple[str, list, str]] = [
    # ---- 根 README ----
    (r"\| 基础字块 \| (\d+) 个（(\d+) 成字部首 \+ (\d+) 整字单位 \+ (\d+) 基础部件）", ["base", "base_rad", "base_unit", "base_part"], "README 当前体量·基础字块"),
    (r"\| 偏旁命名表 \| (\d+) 行 / (\d+) 个偏旁", ["rad_rows", "rad_uniq"], "README 当前体量·偏旁命名表"),
    (r"\| 码表 \| ([\d,]+) 行（约 (\d+) KB），每字平均 ([\d.]+) 码", ["rows", "kb", "avg"], "README 当前体量·码表"),
    (r"\| 首选码 \| ([\d,]+) 字 (\d+) 位；(\d+) 字 (\d+) 位", ["pref2", None, "pref1", None], "README 当前体量·首选码"),
    (r"\| 一级 3500 \| 1 位 \| ([\d.]+)% \| ([\d.]+)% \| ([\d.]+)% \|", ["fu_lv1_1_pref", "fu_lv1_1_t3", "fu_lv1_1_flip"], "README 筛选表·一级 1 位"),
    (r"\| 一级 3500 \| 2 位 \| ([\d.]+)% \| ([\d.]+)% \| ([\d.]+)% \|", ["fu_lv1_2_pref", "fu_lv1_2_t3", "fu_lv1_2_flip"], "README 筛选表·一级 2 位"),
    (r"\| 全量 8105 \| 1 位 \| ([\d.]+)% \| ([\d.]+)% \| ([\d.]+)% \|", ["fu_all_1_pref", "fu_all_1_t3", "fu_all_1_flip"], "README 筛选表·全量 1 位"),
    (r"\| 全量 8105 \| 2 位 \| ([\d.]+)% \| ([\d.]+)% \| ([\d.]+)% \|", ["fu_all_2_pref", "fu_all_2_t3", "fu_all_2_flip"], "README 筛选表·全量 2 位"),
    (r"静态同音重码族：\*\*(\d+) 个\*\*，涉及 (\d+) 字（占 8105 的 ([\d.]+)%）；自然码同口径为 (\d+) 个、(\d+) 字（([\d.]+)%）",
     ["fu_dup_families", "fu_dup_chars", "fu_dup_pct", "zrm_dup_families", "zrm_dup_chars", "zrm_dup_pct"], "README 重码族说明"),
    (r"\*\*富贵码\*\*.*?8105 同音重码族 (\d+)（([\d.]+)%）；一级 \+1位 ([\d.]+)%、\+2位 ([\d.]+)%、翻页 ([\d.]+)%",
     ["fu_dup_families", "fu_dup_pct", "fu_lv1_1_pref", "fu_lv1_2_pref", "fu_lv1_1_flip"], "README 对比表·富贵码行"),
    (r"\*\*自然码辅码\*\*.*?8105 同音重码族 (\d+)（([\d.]+)%）；一级 \+1位 ([\d.]+)%、\+2位 ([\d.]+)%、翻页 ([\d.]+)%",
     ["zrm_dup_families", "zrm_dup_pct", "zrm_lv1_1_pref", "zrm_lv1_2_pref", "zrm_lv1_1_flip"], "README 对比表·自然码行"),
    (r"(\d+) 个基础块在可维护范围", ["base"], "README 优势·体量"),
    (r"一级 \+2位 ([\d.]+)%，与自然码 ([\d.]+)%", ["fu_lv1_2_pref", "zrm_lv1_2_pref"], "README 优势3·一级+2位对比"),
    (r"一级 \+1位 ([\d.]+)% 对 ([\d.]+)%", ["fu_lv1_1_pref", "zrm_lv1_1_pref"], "README 劣势1·一级+1位对比"),
    (r"(\d+) 个基础块虽多于首右", ["base"], "README 优势3·基础块数"),
    (r"第 (\d+) 批后）", ["batch"], "README/docs 头部·当前批次"),
    # ---- docs/README.md ----
    (r"基础表 (\d+) 条、偏旁表 (\d+) 行/(\d+) 偏旁、偏僻表 (\d+) 条", ["base", "rad_rows", "rad_uniq", "pp"], "docs/README 当前状态·规则"),
    (r"有码，([\d,]+) 行；每字 1～2 位辅码（首选码 2 位 ([\d,]+) 字、1 位 (\d+) 字）", ["rows", "pref2", "pref1"], "docs/README 当前状态·码表"),
    (r"静态同音重码族 (\d+) / (\d+) 字（([\d.]+)%）", ["fu_dup_families", "fu_dup_chars", "fu_dup_pct"], "docs/README 当前状态·评测"),
    (r"（(\d+) 行 / (\d+) 个偏旁）.*?（(\d+) 行）", ["rad_rows", "rad_uniq", "pp"], "docs/README 06 机读表"),
    (r"（(\d+) 条：(\d+) 成字部首 \+ (\d+) 整字单位 \+ (\d+) 基础部件）", ["base", "base_rad", "base_unit", "base_part"], "docs/README 07 基础表"),
    # ---- 02-设计流程 ----
    (r"有码 8105/8105，码表 (\d+) 行；改字块走", ["rows"], "00-流程总览 §阶段4"),
    (r"基础表 (\d+) 条（(\d+) 成字部首 \+ (\d+) 整字单位 \+ (\d+) 基础部件，(\d+) 已定 / (\d+) 已审）；偏旁命名表 (\d+) 行 / (\d+) 偏旁；偏僻部件表 (\d+) 条",
     ["base", "base_rad", "base_unit", "base_part", "base_set", "base_rev", "rad_rows", "rad_uniq", "pp"], "00-流程总览 当前进度·数据"),
    (r"有码 8105/8105，(\d+) 行，首码单字母 (\d+) 字", ["rows", "single"], "00-流程总览 当前进度·码表"),
    (r"一级 3500 \+1 位首选 ([\d.]+)% / \+2 位 ([\d.]+)% / \+1 位翻页 ([\d.]+)%；8105 \+2 位首选 ([\d.]+)%",
     ["fu_lv1_1_pref", "fu_lv1_2_pref", "fu_lv1_1_flip", "fu_all_2_pref"], "00-流程总览 当前进度·评测"),
    (r"\*\*(\d+) 行\*\*（每字平均 ([\d.]+) 码）", ["rows", "avg"], "05-生成码表 当前产物·码表"),
    (r"来源分布：单码字 (\d+)、基础表直用 (\d+)、IDS 算法 (\d+)、人工覆盖 (\d+)、偏僻表单码 (\d+)", ["src_single", "src_base", "src_ids", "src_override", "src_pp"], "05-生成码表 当前口径·来源分布"),
    (r"基础字 (\d+) 条：块键", ["base"], "08 规矩 §1.2 基础表"),
    (r"偏旁 (\d+) 行（含笔画主部首", ["rad_rows"], "08 规矩 §1.2 偏旁表"),
    (r"偏僻部件 (\d+) 条", ["pp"], "08 规矩 §1.2 偏僻表"),
    (r"第 \d+ 批后复核\*\*：一级 \+1 位 ([\d.]+)% / \+2 位 ([\d.]+)% / \+1 位翻页 ([\d.]+)%；8105 \+2 位 ([\d.]+)%",
     ["fu_lv1_1_pref", "fu_lv1_2_pref", "fu_lv1_1_flip", "fu_all_2_pref"], "评测口径 当前复核"),
    (r"批后复核\*\*（[^）]*）：8105 \+1 位 [\d.]+%、\+2 位 \*\*([\d.]+)%\*\*（[\d.]+→[\d.]+）、翻页 [\d.]+%；一级 3500 \+1 位 \*\*([\d.]+)%\*\*（[\d.]+→[\d.]+）、\+2 位 [\d.]+%、翻页 \*\*([\d.]+)%\*\*（[\d.]+→[\d.]+）；重码族 \d+ 族，涉及 \*\*(\d+) 字（([\d.]+)%）\*\*",
     ["fu_all_2_pref", "fu_lv1_1_pref", "fu_lv1_1_flip", "fu_dup_chars", "fu_dup_pct"], "06-评测迭代 批后复核"),
    # ---- 01-设计理念 / 03-考量 / 05-待定 / 06-偏旁 / 07-基础 ----
    (r"静态同音重码族 (\d+) 族 / (\d+) 字 = ([\d.]+)%", ["fu_dup_families", "fu_dup_chars", "fu_dup_pct"], "04-容错与重码"),
    (r"富贵码 \*\*(\d+) 族 / (\d+) 音节 / (\d+) 字（([\d.]+)%）\*\*；对照自然码 (\d+) 族 / (\d+) 音节 / (\d+) 字（([\d.]+)%）。富贵码 2 字族 (\d+)、3 字族 (\d+)、≥4 字族 (\d+)（自然码 (\d+) / (\d+) / (\d+)）",
     ["fu_dup_families", "fu_dup_syllables", "fu_dup_chars", "fu_dup_pct", "zrm_dup_families", "zrm_dup_syllables", "zrm_dup_chars", "zrm_dup_pct",
      "fu_dup_f2", "fu_dup_f3", "fu_dup_f4", "zrm_dup_f2", "zrm_dup_f3", "zrm_dup_f4"], "03-考量04 重码族"),
    (r"8105 全量 \+1 位 自然码 ([\d.]+)% / 富贵码 ([\d.]+)%，\+2 位 ([\d.]+)% / ([\d.]+)%；一级 3500 \+1 位 ([\d.]+)% / ([\d.]+)%，\+2 位 ([\d.]+)% / ([\d.]+)%",
     ["zrm_all_1_pref", "fu_all_1_pref", "zrm_all_2_pref", "fu_all_2_pref", "zrm_lv1_1_pref", "fu_lv1_1_pref", "zrm_lv1_2_pref", "fu_lv1_2_pref"], "03-考量04 动态首选率"),
    (r"8105 字，([\d,]+) 行；一字多行", ["rows"], "03-考量05 自有码表"),
    (r"已建，(\d+) 条（(\d+) 成字部首 \+ (\d+) 整字单位 \+ (\d+) 基础部件）；(\d+) 已定 / (\d+) 已审", ["base", "base_rad", "base_unit", "base_part", "base_set", "base_rev"], "05-待定事项 基础表"),
    (r"偏僻表 (\d+) 条", ["pp"], "05-待定事项 偏僻表"),
    (r"常见整字块（基础拆解字 (\d+) 条", ["base"], "03-考量02 部件粒度"),
    (r"基础表 (\d+) 条全部经", ["base"], "03-考量02 拆字结果"),
    (r"基础表 (\d+) 条全部经过", ["base"], "04-定取码规则 实际验证"),
    (r"偏僻/不成字常见结构 (\d+) 条", ["pp"], "06-偏旁 README 偏僻表"),
    (r"\*\*(\d+) 行 / (\d+) 个偏旁\*\*", ["rad_rows", "rad_uniq"], "06-偏旁 README 偏旁表"),
    (r"\*\*(\d+) 个部件 / (\d+) 行\*\*", ["pp", "pp"], "06-偏旁 README 偏僻表"),
    (r"（(\d+) 行 / (\d+) 个偏旁，别名并行行", ["rad_rows", "rad_uniq"], "06-偏旁 02 命名草案 偏旁表"),
    (r"有码 8105/8105、(\d+) 行", ["rows"], "06-偏旁 02 命名草案 码表"),
    (r"共 (\d+) 行 / (\d+) 个偏旁", ["rad_rows", "rad_uniq"], "06-偏旁 01 规范部首总表"),
    (r"\*\*(\d+) 条\*\*（(\d+) 成字部首 \+ (\d+) 整字单位 \+ (\d+) 基础部件），(\d+) 条 `✅ 已定`、(\d+) 条 `✅ 已审`",
     ["base", "base_rad", "base_unit", "base_part", "base_set", "base_rev"], "07-基础拆解字 README"),
    (r"；(\d+) 条全部已填自身拆法", ["base"], "07-基础拆解字 README 当整字"),
    (r"（(\d+) 条：(\d+) 成字部首 \+ (\d+) 整字单位 \+ (\d+) 基础部件）", ["base", "base_rad", "base_unit", "base_part"], "05-待定事项? 基础表分类"),
    # ---- 规则卡版本 ----
    (r"拆字规则卡(?:\.md\))?\s*v(2\.\d+)", ["rule_ver"], "规则卡版本·规则卡引用"),
    (r"规则卡 v(2\.\d+)(?![\d～])", ["rule_ver"], "规则卡版本·规则卡 v"),
    (r"（v(2\.\d+)：", ["rule_ver"], "规则卡版本·条目说明"),
    (r"\(09-拆字规则卡\.md\) v(2\.\d+)", ["rule_ver"], "规则卡版本·以规则卡为准"),
    (r"| 09-拆字规则卡\.md\]\(01-设计理念/09-拆字规则卡\.md\) —— \*\*拆字总纲与唯一裁决标准\*\*（v(2\.\d+)：",
     ["rule_ver"], "规则卡版本·docs/README 09 条目"),
]


def norm(v: str) -> str:
    return v.replace(",", "").replace("%", "").lstrip("v").strip()


def scan_docs(facts):
    """返回 (mismatches, checked_count)。mismatches: (path, lineno, rule_desc, got, want, line)"""
    files = sorted(p for p in ROOT.rglob("*.md")
                   if "docs/" in str(p.relative_to(ROOT)).replace("\\", "/")
                   or p == ROOT / "README.md")
    mismatches = []
    checked = 0
    compiled = [(re.compile(rx), keys, desc) for rx, keys, desc in RULES]
    rule_hits = {desc: 0 for _, _, desc in RULES}
    seen = set()
    for p in files:
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        if rel.startswith("docs/") or rel == "README.md":
            pass
        else:
            continue
        if any(part in rel or rel.startswith(part) for part in SKIP_PATH_PARTS):
            continue
        if rel in AUTO_FILES:
            continue
        try:
            lines = p.read_text(encoding="utf-8").splitlines()
        except Exception:
            continue
        skip = False
        skip_level = 0
        for i, line in enumerate(lines, 1):
            hm = re.match(r"^(#{1,6})\s+(.*)$", line)
            if hm:
                level, title = len(hm.group(1)), hm.group(2)
                if skip and level <= skip_level:
                    skip = False
                if any(k in title for k in SKIP_HEADING_KEYS):
                    skip = True
                    skip_level = level
                    continue
            if skip and "复核" not in line:
                continue
            if re.match(r"^\s*-\s*\d{4}-\d{2}-\d{2}", line):
                continue
            if re.search(r"\d\S*\s*→\s*\d", line) and "复核" not in line:
                continue
            for rx, keys, desc in compiled:
                for m in rx.finditer(line):
                    rule_hits[desc] += 1
                    for gi, key in enumerate(keys, 1):
                        if key is None or gi > (m.lastindex or 0):
                            continue
                        got = m.group(gi)
                        want = facts.get(key)
                        if want is None:
                            continue
                        checked += 1
                        if norm(got) != norm(str(want)):
                            mismatches.append((rel, i, desc, key, got, str(want), line.strip()[:120]))
    # 去重（同一行同一规则可能被多条正则命中同一事实）
    uniq = []
    seen = set()
    for mm in mismatches:
        sig = (mm[0], mm[1], mm[3], mm[4])
        if sig in seen:
            continue
        seen.add(sig)
        uniq.append(mm)
    zero = [desc for desc, n in rule_hits.items() if n == 0]
    return uniq, checked, zero


def main(argv=None):
    ap = argparse.ArgumentParser(description="富贵码 · 统计计算与文档数据核对（只读）")
    ap.add_argument("--values-only", action="store_true", help="只打印公式与当前值")
    ap.add_argument("--quiet", action="store_true", help="省去公式列表，只打印核对结果")
    args = ap.parse_args(argv)

    facts, formulas = compute_facts()
    if not args.quiet:
        print("== 一、当前统计值（脚本现算）==")
        print(f"{'统计项':<16}{'当前值':<10}{'计算公式':<44}来源")
        for key, (formula, source) in formulas.items():
            print(f"{key:<16}{facts.get(key, '?'):<10}{formula:<44}{source}")
    if args.values_only:
        return 0

    mismatches, checked, zero_rules = scan_docs(facts)
    print("\n== 二、文档数据核对（现行 md，不含历史归档/自动生成文件）==")
    print(f"登记检查规则：{len(RULES)} 条；已核对数值位置：{checked} 处；需更新：{len(mismatches)} 处")
    if zero_rules:
        print(f"[提醒] 以下 {len(zero_rules)} 条检查规则在现行文档里 0 命中（措辞可能变了，请人工确认是否漏检）：")
        for d in zero_rules:
            print("  -", d)
    if mismatches:
        print("需更新的位置（文件:行号 ｜ 统计项 ｜ 现值 → 应值）：")
        for rel, ln, desc, key, got, want, snippet in mismatches:
            print(f"  {rel}:{ln} ｜ {desc}（{key}）｜ {got} → {want}")
            print(f"      行内容：{snippet}")
    else:
        print("全部一致，无需更新。")
    print("\n提示：只改正文/现状描述里的数字；变更记录、99-更新记录、归档里的历史数字保留不抹。")
    return 1 if mismatches else 0


if __name__ == "__main__":
    sys.exit(main())
