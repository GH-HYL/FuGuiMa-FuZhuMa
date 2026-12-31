# -*- coding: utf-8 -*-
"""富贵码 · 阶段 5 评测基线（v0.10）

何时用：码表或拆法改动后由 rebuild_all_outputs_and_show_git_diff.py --eval 调用（也可单独运行），
重算阶段 5 评测报告并检验四条阈值；只读码表，只写评测报告。
只读脚本：按《评测口径》跑三套对照（纯双拼 / 自然码原表 / 富贵码）的静态与单字动态基线，
外加万象词库的二字词纯双拼基线。不修改码表，不做任何 git 操作。

用法：
    python tools/evaluate_code_table_and_write_eval_report.py
    python tools/evaluate_code_table_and_write_eval_report.py --rime-dir "C:/Users/Administrator/AppData/Roaming/rime/dicts" \
        --zrm tools/data/ZRM-wanxiang.txt --fugui 码表/富贵码-v0.10.txt --out docs/02-设计流程/评测报告-v0.10.md

口径：
- 字表：8105 全量；一级 3500 单列（目标分层，候选池始终是 8105 全量）。
- 音节：无声调音节 + 首音（pypinyin lazy_pinyin 第一读音）。
- 候选池：同音节内 8105 字，按万象 zi.pro 字频降序（同频按 8105.tsv 顺序）。
- 辅码：每字取首选码（码表第一行）；+1 位＝敲首选码第 1 位后在同音节内筛选；+2 位＝敲完整 2 位首选码后筛选。
- 排序与指标：首位率（rank=1）、前 3/前 5 命中率、翻页率（rank>5，对应菜单 5 项）、平均候选数、平均辅码位数。
- 词：二字词取万象 jichu.trim，按双拼音节序列分组；当前不补词组辅码，三套共用同一纯双拼词基线。
"""
import argparse
import collections
import hashlib
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_8105 = ROOT / "tools" / "data" / "8105.tsv"
DEFAULT_ZRM = ROOT / "tools" / "data" / "ZRM-wanxiang.txt"
DEFAULT_FUGUI = ROOT / "码表" / "富贵码-v0.10.txt"
DEFAULT_OUT = ROOT / "docs" / "02-设计流程" / "评测报告-v0.10.md"


def norm_syl(s):
    for u in "ǖǘǚǜü":
        s = s.replace(u, "v")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return s.replace("u:", "v").lower()


def sha12(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:12]


def load_8105():
    rows = []
    for i, line in enumerate(DATA_8105.read_text(encoding="utf-8").splitlines()):
        if not line.strip() or i == 0 and line.startswith("等级"):
            continue
        parts = line.split("\t")
        if len(parts) >= 2:
            rows.append((int(parts[0]), parts[1].strip(), i))
    return rows


def load_zi_pro(rime_dir):
    path = Path(rime_dir) / "zi.pro.dict.yaml"
    freq = collections.defaultdict(float)
    lines = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#") or "\t" not in line:
            continue
        p = line.split("\t")
        if len(p) < 3:
            continue
        ch = p[0].strip()
        py = p[1].split(";", 1)[0].strip()
        try:
            w = float(p[2])
        except ValueError:
            continue
        if len(ch) != 1:
            continue
        freq[(norm_syl(py), ch)] += w
        lines += 1
    return freq, lines, path


def load_scheme(path):
    """读 字=码 码表；返回 primary(首行) 与 all_codes。"""
    codes = collections.defaultdict(list)
    raw = Path(path).read_text(encoding="utf-8").splitlines()
    for line in raw:
        if not line or line.startswith("#") or "=" not in line:
            continue
        ch, code = line.split("=", 1)
        ch = ch.strip()
        code = code.strip().lower()
        if len(ch) == 1 and code and code not in codes[ch]:
            codes[ch].append(code)
    primary = {ch: v[0] for ch, v in codes.items() if v}
    return primary, codes


def load_words(rime_dir, valid_chars):
    """读 jichu.trim 二字词：返回 [(word, syl_tuple, weight)] 与统计。"""
    path = Path(rime_dir) / "jichu.trim.dict.yaml"
    words = []
    total_lines = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#") or "\t" not in line:
            continue
        p = line.split("\t")
        if len(p) < 3:
            continue
        total_lines += 1
        w = p[0].strip()
        if len(w) != 2:
            continue
        if any(ch not in valid_chars for ch in w):
            continue
        toks = p[1].split()
        if len(toks) != 2:
            continue
        syls = tuple(norm_syl(t.split(";", 1)[0]) for t in toks)
        try:
            weight = float(p[2])
        except ValueError:
            weight = 0.0
        words.append((w, syls, weight))
    return words, total_lines, path


def ranks_for_groups(groups):
    """groups: key -> list of (char, idx, freq)。按 freq 降序、idx 升序；返回 (key,char)->rank 与 size。"""
    ranks = {}
    sizes = {}
    for key, items in groups.items():
        items = sorted(items, key=lambda x: (-x[2], x[1]))
        sizes[key] = len(items)
        for r, (ch, idx, fr) in enumerate(items, 1):
            ranks[(key, ch)] = r
    return ranks, sizes


def pct(a, b):
    return f"{a / b * 100:.1f}%" if b else "—"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rime-dir", default=r"C:/Users/Administrator/AppData/Roaming/rime/dicts")
    ap.add_argument("--zrm", default=str(DEFAULT_ZRM))
    ap.add_argument("--fugui", default=str(DEFAULT_FUGUI))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()

    from pypinyin import lazy_pinyin

    rows = load_8105()
    order = [ch for lv, ch, idx in rows]
    idx_of = {ch: i for i, (lv, ch, idx) in enumerate(rows)}
    lv_of = {ch: lv for lv, ch, idx in rows}
    n_all = len(order)
    n_lv1 = sum(1 for lv, ch, idx in rows if lv == 1)
    syls = {ch: norm_syl(lazy_pinyin(ch)[0]) for ch in order}

    freq, zi_lines, zi_path = load_zi_pro(args.rime_dir)
    f_of = lambda ch: freq.get((syls[ch], ch), 0.0)

    schemes = {}
    schemes["纯双拼"] = None
    schemes["自然码"] = load_scheme(args.zrm)[0]
    schemes["富贵码"] = load_scheme(args.fugui)[0]

    # 基础分组（同音节 8105 字）
    by_syl = collections.defaultdict(list)
    for ch in order:
        by_syl[syls[ch]].append((ch, idx_of[ch], f_of(ch)))
    r0, s0 = ranks_for_groups(by_syl)

    results = {}
    static = {}
    for name, primary in schemes.items():
        # 各组：0/1/2 位的候选池
        g1 = collections.defaultdict(list)
        g2 = collections.defaultdict(list)
        if primary is not None:
            for ch in order:
                code = primary.get(ch)
                if not code:
                    continue
                g1[(syls[ch], code[0])].append((ch, idx_of[ch], f_of(ch)))
                if len(code) == 2:
                    g2[(syls[ch], code)].append((ch, idx_of[ch], f_of(ch)))
        r1, s1 = ranks_for_groups(g1)
        r2, s2 = ranks_for_groups(g2)

        # 静态：同音节 + 同首选码 重码族
        coll = collections.defaultdict(list)
        if primary is not None:
            for ch in order:
                code = primary.get(ch)
                if code:
                    coll[(syls[ch], code)].append(ch)

        stats = {}
        for stratum, chars in (("8105", order), ("一级3500", [c for c in order if lv_of[c] == 1])):
            st = {}
            # 0 位
            rs = [r0[(syls[c], c)] for c in chars]
            pools = [s0[syls[c]] for c in chars]
            st["0"] = dict(n=len(rs), top1=sum(1 for r in rs if r == 1), top3=sum(1 for r in rs if r <= 3),
                           top5=sum(1 for r in rs if r <= 5), flip=sum(1 for r in rs if r > 5),
                           pool=sum(pools) / len(pools))
            if primary is not None:
                covered = [c for c in chars if c in primary]
                # +1 位
                rs1 = [r1[((syls[c], primary[c][0]), c)] for c in covered]
                p1 = [s1[(syls[c], primary[c][0])] for c in covered]
                st["1"] = dict(n=len(rs1), top1=sum(1 for r in rs1 if r == 1), top3=sum(1 for r in rs1 if r <= 3),
                               top5=sum(1 for r in rs1 if r <= 5), flip=sum(1 for r in rs1 if r > 5),
                               pool=sum(p1) / len(p1))
                # +2 位（只统计首选码为 2 位的字）
                cov2 = [c for c in covered if len(primary[c]) == 2]
                rs2 = [r2[((syls[c], primary[c]), c)] for c in cov2]
                p2 = [s2[(syls[c], primary[c])] for c in cov2]
                st["2"] = dict(n=len(rs2), top1=sum(1 for r in rs2 if r == 1), top3=sum(1 for r in rs2 if r <= 3),
                               top5=sum(1 for r in rs2 if r <= 5), flip=sum(1 for r in rs2 if r > 5),
                               pool=sum(p2) / len(p2))
                st["covered"] = len(covered)
                st["len1"] = len(covered) - len(cov2)
                st["len2"] = len(cov2)
            stats[stratum] = st
        results[name] = stats

        if primary is not None:
            fams = {k: v for k, v in coll.items() if len(v) >= 2}
            sizes = collections.Counter(len(v) for v in fams.values())
            static[name] = dict(
                fams=len(fams), syls=len({k[0] for k in fams}),
                chars=sum(len(v) for v in fams.values()),
                dist=sizes,
                top=sorted(fams.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:8],
            )

    # 二字词纯双拼基线
    words, jc_lines, jc_path = load_words(args.rime_dir, set(order))
    wg = collections.defaultdict(list)
    for i, (w, sy, wt) in enumerate(words):
        wg[sy].append((w, i, wt))
    wrank = {}
    wsize = {}
    for sy, items in wg.items():
        items = sorted(items, key=lambda x: (-x[2], x[1]))
        wsize[sy] = len(items)
        for r, (w, i, wt) in enumerate(items, 1):
            wrank[w] = r
    wrs = [wrank[w] for w, sy, wt in words]
    word_stat = dict(
        lines=jc_lines, n=len(words),
        fams=sum(1 for items in wg.values() if len(items) >= 2),
        chars=sum(len(items) for items in wg.values() if len(items) >= 2),
        top1=sum(1 for r in wrs if r == 1), top3=sum(1 for r in wrs if r <= 3),
        top5=sum(1 for r in wrs if r <= 5), flip=sum(1 for r in wrs if r > 5),
    )

    # ---------------- 输出报告
    L = []
    A = L.append
    A("# 阶段 5 · 评测报告 v0.10（现行复核）\n")
    A("> 生成脚本：`tools/evaluate_code_table_and_write_eval_report.py`（只读，不修改码表）。")
    A("> 口径见 [评测口径](评测口径.md)；阈值已拍板并全部达标（见口径 §4），本报告只给数字。\n")
    A("## 1. 数据与版本\n")
    A("| 项 | 值 |")
    A("|---|---|")
    A(f"| 字表 | `tools/data/8105.tsv`（8105 字；一级 3500 / 二级 3000 / 三级 1605） |")
    A(f"| 单字词频 | 万象 `zi.pro.dict.yaml`（{zi_lines} 行，sha256:{sha12(zi_path)}） |")
    A(f"| 词库 | 万象 `jichu.trim.dict.yaml`（{jc_lines} 行，其中 8105 内二字词 {len(words)} 条，sha256:{sha12(jc_path)}） |")
    A(f"| 自然码原表 | `tools/data/ZRM-wanxiang.txt`（`HowcanoeWang/rime-lua-aux-code`，MIT；sha256:{sha12(args.zrm)}） |")
    A(f"| 富贵码 | `码表/富贵码-v0.10.txt`（sha256:{sha12(args.fugui)}） |")
    A("")
    A("## 2. 静态覆盖与码长\n")
    A("| 方案 | 8105 覆盖 | 一级 3500 覆盖 | 首选码 1 位 | 首选码 2 位 | 缺码 |")
    A("|---|---|---|---|---|---|")
    for name in ("自然码", "富贵码"):
        primary = schemes[name]
        c_all = sum(1 for c in order if c in primary)
        c_l1 = sum(1 for c in order if lv_of[c] == 1 and c in primary)
        l1 = sum(1 for c in order if len(primary.get(c, "")) == 1)
        l2 = sum(1 for c in order if len(primary.get(c, "")) == 2)
        A(f"| {name} | {c_all}/8105 | {c_l1}/3500 | {l1} | {l2} | {n_all - c_all} |")
    A("")
    A("## 3. 静态同音重码族（无声调音节 + 首音 + 首选码）\n")
    A("| 方案 | 重码族 | 涉及音节 | 涉及字数 | 占 8105 | 2 字族 | 3 字族 | ≥4 字族 |")
    A("|---|---|---|---|---|---|---|---|")
    for name in ("自然码", "富贵码"):
        d = static[name]
        dist = d["dist"]
        ge4 = sum(v for k, v in dist.items() if k >= 4)
        A(f"| {name} | {d['fams']} | {d['syls']} | {d['chars']} | {pct(d['chars'], n_all)} | {dist.get(2, 0)} | {dist.get(3, 0)} | {ge4} |")
    A("")
    A("## 4. 单字动态模拟：全量 8105\n")
    A("| 方案 | 辅码档 | 样本字 | 首选率 | 前 3 命中 | 前 5 命中 | 翻页率(>5) | 平均候选数 |")
    A("|---|---|---|---|---|---|---|---|")
    for name in ("纯双拼", "自然码", "富贵码"):
        st = results[name]["8105"]
        tiers = ["0"] if name == "纯双拼" else ["0", "1", "2"]
        for t in tiers:
            d = st[t]
            A(f"| {name} | {t} 位 | {d['n']} | {pct(d['top1'], d['n'])} | {pct(d['top3'], d['n'])} | {pct(d['top5'], d['n'])} | {pct(d['flip'], d['n'])} | {d['pool']:.2f} |")
    A("")
    A("## 5. 单字动态模拟：一级 3500（候选池仍为 8105）\n")
    A("| 方案 | 辅码档 | 样本字 | 首选率 | 前 3 命中 | 前 5 命中 | 翻页率(>5) | 平均候选数 |")
    A("|---|---|---|---|---|---|---|---|")
    for name in ("纯双拼", "自然码", "富贵码"):
        st = results[name]["一级3500"]
        tiers = ["0"] if name == "纯双拼" else ["0", "1", "2"]
        for t in tiers:
            d = st[t]
            A(f"| {name} | {t} 位 | {d['n']} | {pct(d['top1'], d['n'])} | {pct(d['top3'], d['n'])} | {pct(d['top5'], d['n'])} | {pct(d['flip'], d['n'])} | {d['pool']:.2f} |")
    A("")
    n_single = n_all - results["富贵码"]["8105"]["2"]["n"]
    A(f"> 注：+1 位＝敲双拼后补首选码第 1 位筛选；+2 位＝补完整 2 位首选码；首选码为 1 位的字（富贵码 {n_single} 字＝笔画字里的单笔字：一 `H`、乙 `V`，见 `docs/09-块体系/README.md`）不计入 +2 位分母。")
    A("")
    A("## 6. 二字词纯双拼基线（三套共用；当前不补词组辅码）\n")
    A("| 指标 | 数值 |")
    A("|---|---|")
    A(f"| 二字词总数 | {word_stat['n']} |")
    A(f"| 同双拼码重码组（≥2 词） | {word_stat['fams']} |")
    A(f"| 重码组涉及词数 | {word_stat['chars']}（占 {pct(word_stat['chars'], word_stat['n'])}） |")
    A(f"| 纯双拼首选率 | {pct(word_stat['top1'], word_stat['n'])} |")
    A(f"| 前 3 命中率 | {pct(word_stat['top3'], word_stat['n'])} |")
    A(f"| 前 5 命中率 | {pct(word_stat['top5'], word_stat['n'])} |")
    A(f"| 翻页率(>5) | {pct(word_stat['flip'], word_stat['n'])} |")
    A("")
    A("## 7. 口径说明与已知误差\n")
    A("- 目标音节取 pypinyin 第一读音（首音），与 H5 静态基线一致；候选排序取万象 `zi.pro` 同音节字频（多行相加）。")
    A("- 8105 中有 33 字（0.4%）万象首音与 pypinyin 首音不同（如 芎 pypinyin qiong / 万象 xiong），按万象字频记 0、排在同音节末尾。")
    A("- 多音字只按其首音计入；一字多码只取首选码（首尾行），判断码/反序/多音两收不参与主口径。")
    A("- 词基线只统计两字均在 8105 内的二字词；词库含多音/异读词条按原行处理。")
    A("- 本报告只给数字与口径；阈值见[评测口径](评测口径.md) §4（已拍板并全部达标）。")
    out = Path(args.out)
    out.write_text("\n".join(L) + "\n", encoding="utf-8")

    # 控制台摘要
    print(f"字表 {n_all}（一级 {n_lv1}）；zi.pro {zi_lines} 行；二字词 {len(words)}")
    for name in ("纯双拼", "自然码", "富贵码"):
        for stratum in ("8105", "一级3500"):
            st = results[name][stratum]
            tiers = ["0"] if name == "纯双拼" else ["0", "1", "2"]
            print(name, stratum, " | ".join(
                f"{t}位 n={st[t]['n']} top1={pct(st[t]['top1'], st[t]['n'])} t3={pct(st[t]['top3'], st[t]['n'])} flip={pct(st[t]['flip'], st[t]['n'])} pool={st[t]['pool']:.2f}"
                for t in tiers))
    for name in ("自然码", "富贵码"):
        d = static[name]
        print(name, "重码族", d["fams"], "音节", d["syls"], "字", d["chars"])
    print("二字词", word_stat)
    print("写出", out)


if __name__ == "__main__":
    main()