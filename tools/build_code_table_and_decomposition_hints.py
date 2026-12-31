# -*- coding: utf-8 -*-
"""富贵码 · 生成器（阶段 4）

何时用：改完块表/字表/生成器规则后由 rebuild_all_outputs_and_show_git_diff.py 自动调用（也可单独运行），
按规则卡与两本真源表批量生成 码表、争议字清单、三列/一列拆解提示；这些生成物一律不要手改。

按《拆字规则卡》R1～R12 + 两本真源表，给《通用规范汉字表》8105 批量生成两码初稿。

用法：
    python tools/build_code_table_and_decomposition_hints.py

输入：
    docs/09-块体系/块表.tsv   （一个字形一行：名称 / 名音 / 键 / 并收键 / 取键 / 归类 …）
    docs/09-块体系/字表.tsv   （一个字一行：自身拆法 / 自身两码 / 自身反序；或 规则=笔画 的笔画字）
    docs/09-块体系/单字补码清单.tsv （一个字一行：按字补的第二套拆法 / 补码 / 补原字形；字级双码的唯一真源）
    tools/data/8105.tsv       （等级 \t 字）
    tools/data/ids.txt                    （cjkvi-ids 的 CHISE IDS；GPLv2，不入库，脚本会自动下载）
    tools/data/常见整取排除.txt          （一级常用字里不作整取块的排除清单；现行只留 戌）
    tools/data/strokes_cache/*.json       （笔顺中心线，单侧未知笔画兜底取末笔/起笔用；hanzi-writer-data，
                                           不随仓库分发，缺失时按需自动下载）
    tools/classify_strokes_into_seven_brush_types.py                 （笔顺中心线 → 七类笔画分类器）

拆字流程（规则卡 §2 / 09-拆字自动化方案）：
    1. 字表 规则=笔画 / 字表 规则=自身拆法 / OVERRIDES 先走人工表，不进自动拆；
    2. 其余字把 IDS 树展开成叶子序列（别名 / 子树归一 / 按位置展开 / 非块部件继续拆）；
    3. 顶层网格（⿰⿲ 横列、⿱⿳ 竖列）整格合并 DP：相邻 ≥2 整格合并成可整取块，
       合并字顶层运算轴须与网格一致、不得覆盖整字，目标块数最少（两块优先）；
    4. 单侧未知笔画兜底：尾端未知取该字末笔、首端未知取起笔的七类笔画码（仍受首尾避单笔画约束），
       中置未知跳过不凑假块；两端都认不出 → 进人工清单，不出单码；
    5. 收口：trim_stroke_tail 首尾避单笔画，make_codes 取首+尾并收反序行。

输出：
    码表/富贵码-v0.10.txt
    码表/争议字清单-v0.10.md
    tools/chaifen/富贵码-拆解提示-三列.txt
    tools/chaifen/富贵码-拆解提示-一列.txt
"""
import csv
import collections
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from classify_strokes_into_seven_brush_types import classify_char  # noqa: E402
from fuguima_shared_config_and_tsv_io import STROKE_CLASS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "tools" / "data"
BLOCK_TSV = ROOT / "docs" / "09-块体系" / "块表.tsv"
CHAR_TSV = ROOT / "docs" / "09-块体系" / "字表.tsv"
CHAR_EXTRA_TSV = ROOT / "docs" / "09-块体系" / "单字补码清单.tsv"
IDS_TXT = DATA / "ids.txt"
IDS_URL = "https://cdn.jsdelivr.net/gh/cjkvi/cjkvi-ids@master/ids.txt"
OUT_DIR = ROOT / "码表"
OUT_TABLE = OUT_DIR / "富贵码-v0.10.txt"
OUT_REPORT = OUT_DIR / "争议字清单-v0.10.md"
HINTS_DIR = ROOT / "tools" / "chaifen"
OUT_HINTS_FULL = HINTS_DIR / "富贵码-拆解提示-三列.txt"
OUT_HINTS_1COL = HINTS_DIR / "富贵码-拆解提示-一列.txt"
# 常见整取块排除清单（每行一个字；列在清单里的字不再自动作为一级整取块，改按 IDS 继续拆）
NO_BLOCK_COMMON_TXT = DATA / "常见整取排除.txt"
# 单侧未知笔画兜底用的笔顺数据（与 ids.txt 同：不随仓库分发，缺失时自动下载缓存）
STROKES_DIR = DATA / "strokes_cache"
STROKE_DATA_URL = "https://cdn.jsdelivr.net/npm/hanzi-writer-data@2.0.1/{}.json"
# 七类笔画码 → 兜底块字形（块表里的笔画块：横 一 / 竖 丨 / 撇 丿 / 捺 ㇏ / 折 乛 / 钩 亅 / 点 丶）
STROKE_CODE_GLYPH = {"H": "一", "U": "丨", "P": "丿", "N": "㇏", "V": "乛", "G": "亅", "D": "丶"}
# 笔顺数据源缺 / 取不到时的同形推断（人工配置，只用于末笔；已拍板 嶲=崔+撇 CP）
STROKE_LAST_INFER = {
    "嶲": "P",  # 末笔同 乃 = 撇（数据源缺）
    "爔": "D",  # 末笔同 羲 = 点（数据源超时）
    "𫚭": "G",  # 末笔同 巤 = 竖弯钩（数据源无此扩展区字；尾块避单笔画后仍回退 鱼+叉 YI）
}
# 起笔笔顺分类器判错时的人工推断（只用于起笔兜底；2026-12-27 用户定：撤 ⺊ 后这些字起笔是竖）
STROKE_FIRST_INFER = {
    "贞": "U",  # 起笔竖（⺊ 头）
    "卓": "U",
    "卣": "U",
}
# ---------------------------------------------------------------- 人工配置

# IDS 变体写法 → 表内标准部件（同形异写才归一；不是新的设计裁决）
IDS_ALIAS = {
    # 䒑（丷+一）不单独映射，走 IDS 自动拆 丷+一（丷=点 D）
    "𠤎": "匕",   # 化/叱 的右旁，匕 的异写
    "㣺": "心",   # 心字底（恭/慕/添/舔/忝…）的 IDS 写法 ⿰小丶 → 心 X
    "丌": "廾",   # 丌 = 一+撇+竖，与 廾 同形（畀/痹/亓/淠/箅；同 鼻=自+廾 先例）
    "囬": "囗",   # 面 尾只认口/囗（面=厂+口 先例）
    "𠦝": "龺",   # 朝 左旁，龺→十 U
    "㐅": "乂",   # 乂 的异写（块表（生僻块）：乂 只按「叉」I 一码）
    "𧘇": "衣",   # 衣字底（衤/衣 归族）
    "𭕄": "⺍",   # 学字头的 IDS 写法（块表 ⺍=点 D）
    "㇉": "乛",   # 笔画占位符 竖折折钩 → 折 V（丂=一+折；乚 归「钩」G，㇉ 仍归折，改指 乛）
    "𠫓": "亠",   # 𠫓 的 IDS 写作 ⿻一厶 丢了点 → 亠(文 W)（充/弃/育）
    "戶": "户",   # 繁体 戶 是 户 的异写 → 户 H（所=户+斤）
    "𠘧": "几",   # 殳 的上件，同 几（殳 不单整取、拆 几+又）
}

# IDS 子树整块归一：扫描整条 IDS 串，命中就把这棵子树当作右边那个块（同形异写，不是新裁决）
# 衣字底在 IDS 里被拆成 ⿰𠄌⿺乀丿（丧/展/畏/辰 等），第一眼就是一整个「衣」→ Y
IDS_SUBTREE = {
    "𦍌": "⿱丷王",   # 𦍌 不像羊、不近似成羊；拆回 丷+王（两点+王），9 个 𦍌 字头字按首尾取码
    "⿰𠄌⿺乀丿": "衣",
    "⿻コ一": "彐",   # コ+一 重叠 = 彐 J（尹/秉/争/妻/庚/兼）
    "⿱丶⑤": "良",   # 郎/朗 的左旁 良 被 IDS 写成 ⿱丶⑤
    "⿴儿丨": "川",   # 𫶧（荒/侃 里的川）被 IDS 写成 ⿴儿丨 → 川 I
    "⿱一自": "百",   # 𦣻 统一近似 百（不管里面几横）→ 夏/戛/奡
    "⿱丿③": "⿱丿止",  # 延：③=止 → 廴 J + 止 V = JV
    "⿰③刀": "𠂎",    # 留/贸：③=𠂎（僻表 卯 M）→ 留 MT、贸 MB
    "⿱𠂉④": "⿱𠂉衣",  # 旅：④ 是衣字底（撇+竖提+撇+捺）→ 方 F + 衣 Y = FY
    "⿸𠂆④": "⿸𠂆衣",  # 派/哌：𠂢 的 ④ 是衣字底 → 派 UY、哌 KY
    "⿴𠂊冫": "夕",    # 祭/然 顶上「夕多两点」的形 → 夕 X（祭 XU、然 XH）
    "⿳一④厂": "⿱亚丿",  # 严 = 亚(一④一)+撇（厂 的撇）→ 亚 Y + 撇 P = YP
    "⿱⿻二丨凵": "⿱土山",  # 击 = 土+山 → TU（须排在 ⿻二丨 之前）
    "⿻二丨": "丰",     # 两横一竖出头 ≈ 丰 F（丰 上下出头 → 丰 F；半/举/奉/芈 等）
    "⿱𠃌丨": "卩",    # 节/卫/疖 的 卩 被 IDS 写成 𠃌+丨 → 卩 E
    "⿱竹𢎨": "⿱竹弟",  # 第 = 竹+弟 → VD（只换 第，不改 弟 自身）
    "⿺走巳": "⿺走己",  # 起 = 走+己 → ZJ（用户定：不走 走+巳；只换 起，不改 包/巷/导 等含 巳 的字）
    "䓣": "两",        # 蹒 右旁 䓣（⿱艹兩）归一到 两 → 足+两 ZL（满/瞒/螨/颟 已按 两）
}

# 位置取块 / 展开部件（现只剩配置口）：糸 / 阜 是普通块、攴 是双码块（本音 P / 简化 又 Y）
# EDGE_SPLIT 现为空；COMPONENT_EXPAND 只剩 耒 敖 凫 枭 袅（自身拆法另走 OVERRIDES / IDS / 字表自身两码）
EDGE_SPLIT = {}

# 拆字时按指定部件展开的部件
# 耒：整取开头取 丰、结尾取 木（自身 丰+八）；凫/枭/袅：IDS ④ 占位符丢了鸟，按 鸟+X 展开
# 兴：块表 作块=否（不再当整字块）——举/誉 都改按上方三点 ⺍ 拆：兴 展开成 ⺍+八，首块取 ⺍、尾块仍 丰/言
#     （举 = ⺍+八+丰 → ⺍+丰 DF；誉 = ⺍+八+言 → ⺍+言 DY；兴 自身 ⺍+八 DB/BD 不变）
COMPONENT_EXPAND = {
    "耒": ["丰", "木"],
    "敖": ["丰", "文"],
    "凫": ["鸟", "几"],
    "枭": ["鸟", "木"],
    "袅": ["鸟", "衣"],
    "兴": ["⺍", "八"],
}

# 单字补码（规则卡 R9：第二套码 / 判断码 / 另收拆法）：只对这一个字生效，目标单位是「字」，不是块。
# 真源是 docs/09-块体系/单字补码清单.tsv（列：字 / 本音 / 默认拆法 / 默认码 / 补拆法 / 补码 / 补原字形 / 说明）；
# 生成时自动并入补码及其反序。块级两套码走 块表 双码三列（双码区），不在这里。
CHAR_EXTRA_ROWS = []


def load_char_extra(path=None):
    """读 单字补码清单.tsv → (EXTRA_CODES, EXTRA_DISP, EXTRA_GLYPH)。"""
    codes, disp, glyph, rows = {}, {}, {}, []
    p = Path(path) if path else CHAR_EXTRA_TSV
    if p.exists():
        with open(p, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f, delimiter="	"):
                ch = r["字"].strip()
                rows.append(r)
                codes.setdefault(ch, []).append(r["补码"].strip())
                disp[ch] = r["补拆法"].replace("+", "").strip()
                glyph[ch] = r["补原字形"].strip()
    return codes, disp, glyph, rows


def reload_char_extra(path=None):
    global EXTRA_CODES, EXTRA_DISP, EXTRA_GLYPH, CHAR_EXTRA_ROWS
    EXTRA_CODES, EXTRA_DISP, EXTRA_GLYPH, CHAR_EXTRA_ROWS = load_char_extra(path)


EXTRA_CODES, EXTRA_DISP, EXTRA_GLYPH, CHAR_EXTRA_ROWS = load_char_extra()

# 算法给不出码的单原子字：按 R5 笔画退路暂定（首笔+尾笔），待补字表 / 人工确认
ATOM_FALLBACK = {}  # 乜/孑/孓 已入字表，笔画暂定清零

# 已定字的强制码（覆盖算法输出）：只收规则卡/争议字表里已拍板的，或 v0.10 暂定待审的
OVERRIDES = {
    "在": ["YT"],  # 首块（横撇头/右字头）≈ 右 Y + 土 T（IDS 用占位符 ③，算法拆不到）
    "存": ["YZ"],  # 首块（横撇头/右字头）≈ 右 Y + 子 Z
    "曳": ["RG"],  # 曳 本身难拆：默认 日 R+钩 G（斜钩 ㇂ 归钩；+第二编码 日+撇 RP，见 EXTRA_CODES）
    "卬": ["PE"],  # IDS 左块 ② 占位符拆不到，人眼 撇 P+卩 E；不进块表（仰/抑/昂/迎 仍按 卩 E，各家一致）
    "叚": ["VY"],  # IDS 左块 ⑤ 占位符拆不到，人眼 折 V+又 Y；不进块表（假/霞/暇/瑕/遐 仍按 又 Y，各家一致）
    "兼": ["DB"],  # 两点 丷=点 D + 八 B → DB/BD（当块仍 J）
    "秉": ["QB"],  # 秉 = 千+八（禾 拆 千+八 连带；首 千 Q + 尾 八 B）
    "垂": ["QU"],  # 千+士 QU（不取 千+横 QH——单笔画尾块重码太多；R11 拼接优先成字）
    "壬": ["QH"],  # 千+横 QH（壬 没有更像样的成字尾块，R11 例外）
    "乘": ["QB"],  # 千+八 / 千+北 两拆同码 QB
    "殷": ["PY"],  # 㐆（殷左块）近似删去后，同 段 先例首块按起笔撇 P + 尾 又 Y
    "段": ["PY"],  # 左块 ⑤（𠂤 形）认不出，按起笔撇 P + 尾 又 Y（殳 拆 几+又）
    "噩": ["WK"],  # 王 贯穿四口 → 王 W + 尾口 K
    "甩": ["YG"],  # 月 Y + 钩 G（竖弯钩 乚→钩 G）
    "养": ["DU"],  # 两点 丷 独立成基础块叫「点」D，养=点+竖 DU/UD（最后一笔是竖；尾块避单笔画例外）
    "聿": ["ZF"],  # 聿 入生僻基本块；自身拆 左(彐)+丰 ZF（不按折+竖）
    "耒": ["FB"],  # 不作整块；自身仍 丰+八 FB（整取时按 COMPONENT_EXPAND 开头丰/结尾木）
    "敖": ["FW"],  # 不作整块；自身 丰+文 FW（整取时开头丰/结尾文，见 COMPONENT_EXPAND）
    "凫": ["NJ"],  # 不作整块；自身 鸟+几（IDS ④ 丢鸟，人工补）
    "枭": ["NM"],  # 不作整块；自身 鸟+木（IDS ④ 丢鸟，人工补）
    "袅": ["NY"],  # 不作整块；自身 鸟+衣（IDS ④ 丢鸟，人工补）
    # 旧表 7 字「只改自身两码、当块时键不变」——这里用 OVERRIDES 给自身两块
    "廿": ["CH"],  # 草+横（当块为双码块：本音 N / 简化 艹 C，两套都收）
    "丏": ["GU"],  # 丐+竖（整取仍 丐 G）
    "卅": ["IH"],  # 川+横（整取仍 草 C）
    "丞": ["UH"],  # 水+横（整取仍 丞 I）
    "佥": ["RH"],  # 人+横（整取仍 佥 Q）
    "禺": ["TN"],  # 田+内(禸≈内)（整取仍 禺 Y）
    # 未用行已移出（不再当块）；非单码的 4 字自身两码挪到这里，孑/孓 同时改拆法
    "毌": ["MU"],  # 母+竖（原表行：母 M+竖 U）
    "年": ["RU"],  # 人(𠂉)+竖（原表行：人 R+竖 U）
    "孑": ["LH"],  # 孑 同 子：了+横 LH/HL（不进块表）
    "孓": ["LN"],  # 了+捺 LN/NL（不进块表）
    # 亏 表外（不在块表），IDS ⿱一丂 会拆成 一+折 HV，人眼是 二+竖折折钩 → 二 E + 折 V
    "亏": ["EV"],
    "亟": ["LH"],  # 了 L + 横 H（第二套码 口+又 KY 见 EXTRA_CODES）
    "桌": ["UM"],  # 竖 U + 木 M（撤 ⺊ 后；第二套码 日+木 RM 见 EXTRA_CODES）
    "函": ["LU"],  # 了 L + 上 U（唯一拆法，没有第二套；「外框不当尾」规矩 2026-12-27 废除）
    "睿": ["UM"],  # 竖 U + 目 M（撤 ⺊ 后起笔竖；避单笔画会退成 下+目 XM，故人工定）
    "壑": ["UT"],  # 竖 U + 土 T（同上；避单笔画会退成 下+土 XT，故人工定）
}

# 单笔画块（尾块修剪用）：多块取首+尾时，尾块若是单笔画、且前面还有成字/偏旁块，则尾块改取最近的那个块
# 末尾尽量避免单笔画，倒数第二块能成字就按成字走
STROKE_BLOCK = set("一丨丿丶乛乙亅乚㇏㇀⺄𠃍㇇𠃊𠄌𠃋𡿨㇅𠃌㇈ㄣ𠄎")


def trim_stroke_tail(blocks):
    """首尾都避单笔画（尾块规则 + 首块同规）：多块(≥3)收口时，首/尾块若是单笔画→改取最近的非单笔画块；
    全是笔画、不足3块、或改取后首尾撞成同一/同形块，则该端不动（R3 修订；首块避笔画优先于「首块含起笔」）。"""
    if len(blocks) < 3:
        return blocks
    n = len(blocks)
    j = n - 1
    if blocks[j][0] in STROKE_BLOCK:
        k = j
        while k >= 1 and blocks[k][0] in STROKE_BLOCK:
            k -= 1
        if k >= 1 and blocks[k][0] not in STROKE_BLOCK:
            j = k
    i = 0
    if blocks[0][0] in STROKE_BLOCK:
        k = 0
        while k < j and blocks[k][0] in STROKE_BLOCK:
            k += 1
        if k < j and blocks[k][0] not in STROKE_BLOCK and blocks[k][0] != blocks[j][0]:
            i = k
    if i == 0 and j == n - 1:
        return blocks
    return [blocks[i], blocks[j]]


OVERRIDE_NOTES = {
    "在": "已定：首块横撇头≈右 `Y` + 土 `T`（IDS 占位符 ③ 拆不到，人工补）",
    "存": "已定：首块横撇头≈右 `Y` + 子 `Z`（IDS 占位符 ③ 拆不到，人工补）",
    "曳": "已定：认识的常用字、本身难拆——默认 日+钩 `RG`（斜钩归钩），第二编码 日+撇 `RP`",
    "卬": "已定：左块 ② 占位符拆不到，人眼 撇 `P`+卩 `E`（各家 鹤形/墨奇 `pe`）；不进块表，仰/抑/昂/迎 仍按 卩 `E`",
    "叚": "已定：左块 ⑤ 占位符拆不到，人眼 折 `V`+又 `Y`（各家 鹤形 `vy`/首右 `vv`）；不进块表，假/霞/暇/瑕/遐 仍按 又 `Y`",
    "兼": "已定：两点 丷=点 `D` + 八 `B` `DB`/`BD`；兼 当块仍 `J`",
    "秉": "已定：千+八 `QB`/`BQ`（第一眼 千+八）",
    "垂": "已定：千+士 `QU`/`UQ`（R11 拼接优先成字：不取 千+横 `QH`，横作尾块重码太多）",
    "壬": "已定：千+横 `QH`/`HQ`（千 打头；尾无成字可落，只剩横）",
    "乘": "已定：千+八 / 千+北 两拆同码 `QB`/`BQ`",
    "段": "已定：左块 ⑤（𠂤 形）认不出，按起笔撇 `P` + 尾 又 `Y` `PY`/`YP`",
    "殷": "已定：㐆 近似删去，同 段 先例：首块起笔撇 P + 尾 又 Y `PY`/`YP`",
    "噩": "已定：王 贯穿四口 → 王 `W` + 尾口 `K` `WK`/`KW`（各家 `wk`）",
    "甩": "已定：月 `Y` + 钩 `G`（竖弯钩）`YG`/`GY`",
    "养": "已定：两点 丷=点 `D` + 竖 `U` `DU`/`UD`（养 最后一笔是竖；尾块避单笔画规则例外，不取 夫）",
    "聿": "已定：生僻基本块 Y；自身拆 左(彐)+丰 `ZF`/`FZ`（不拆 折+竖）",
    "耒": "已定：不作整块；自身仍 丰+八 `FB`/`BF`；整取开头取丰、结尾取木（见 COMPONENT_EXPAND）",
    "敖": "已定：不作整块；自身 丰+文 `FW`/`WF`；整取开头取丰、结尾取文（见 COMPONENT_EXPAND）",
    "凫": "已定：不作整块；拆 鸟+几 `NJ`/`JN`（IDS ④ 占位符丢了鸟）",
    "枭": "已定：不作整块；拆 鸟+木 `NM`/`MN`（IDS ④ 占位符丢了鸟）",
    "袅": "已定：不作整块；拆 鸟+衣 `NY`/`YN`（IDS ④ 占位符丢了鸟）",
    "廿": "已定：生僻块 + 双码简化成 艹 `C`（两套都收）；自身 草+横 `CH`/`HC`",
    "丏": "已定：生僻块整取仍 丐 `G`；自身 丐+竖 `GU`/`UG`",
    "卅": "已定：生僻块整取仍 草 `C`；自身 川+横 `IH`/`HI`",
    "丞": "已定：生僻块整取仍 丞 `I`；自身 水+横 `UH`/`HU`",
    "佥": "已定：生僻块整取仍 佥 `Q`；自身 人+横 `RH`/`HR`",
    "禺": "已定：生僻块整取仍 禺 `Y`；自身 田+内 `TN`/`NT`",
    "毌": "已定：不进块表；自身仍 母 `M` + 竖 `U` `MU`/`UM`",
    "年": "已定：不进块表；自身仍 人(𠂉) `R` + 竖 `U` `RU`/`UR`",
    "孑": "已定：孑 同 子 = 了 `L` + 横 `H` `LH`/`HL`；不进块表",
    "孓": "已定：孓 = 了 `L` + 捺 `N` `LN`/`NL`；不进块表",
    "亏": "已定：二 `E` + 竖折折钩(折 `V`) `EV`/`VE`（不在块表；IDS 一+丂 会拆成 一+折 `HV`，人眼是 二+丂）",
    "亟": "已定：了 `L` + 横 `H` `LH`/`HL`；第二套码 口+又 `KY`（旧 了+叹 LT 作废）",
    "桌": "已定：竖 `U` + 木 `M` `UM`/`MU`；第二套码 日+木 `RM`（撤 ⺊ 后起笔竖，旧 ⺊+木 BM 作废）",
    "函": "已定：了 `L` + 上 `U` `LU`/`UL`（唯一拆法；「外框不当尾」规矩已废除）",
    "睿": "已定：竖 `U` + 目 `M` `UM`/`MU`（撤 ⺊ 后起笔竖，不走 下+目 `XM`）",
    "壑": "已定：竖 `U` + 土 `T` `UT`/`TU`（撤 ⺊ 后起笔竖，不走 下+土 `XT`）",
}

# 候选部件建议（只写进争议清单，生成器不启用）
CANDIDATE_SUGGEST = {
    "コ": "CHISE 占位符（非字，例 争/妻/秉/庚/兼/鹿/尹）；未处理字仍忽略（兜 按 白+儿 BE）",
    "②": "CHISE 占位符（笔画/残件，非字）；已按字用 IDS_SUBTREE 处理一部分（祭→XU），未覆盖的字仍忽略",
    "③": "CHISE 占位符（笔画/残件，非字）；已按字用 IDS_SUBTREE 处理（延→JV、留→MT、贸→MB），未覆盖的字仍忽略（卸 的 ③ 在 𦈢 内、按 𠂉+卩 RE）",
    "④": "CHISE 占位符（笔画/残件，非字）；已按字用 IDS_SUBTREE 处理（旅→FY、派→UY、严→YP），未覆盖的字仍忽略；嶲 尾端未知按末笔撇兜底（崔+撇 CP）",
    "⑤": "CHISE 占位符（笔画/残件，非字）；已按字用 override 处理（段→PY），未覆盖的字仍忽略（假/暇/霞 按 叚≈又、爵 取 寸）",
    "⑥": "CHISE 占位符（笔画/残件，非字）；忽略",
    "⑦": "CHISE 占位符（笔画/残件，非字）；尾端未知按末笔笔画兜底，避单笔画后回退到前一块（邋/躐/镴/鬣/𫚭 码不变）",
    "⑧": "CHISE 占位符（笔画/残件，非字）；忽略",
    "乑": "未识别；聚 尾端未知按末笔捺兜底 `取+捺 QN`",
    "ユ": "中置未知（侯/候 按 亻+矢 `RU`）；按 R6 跳过，不影响首尾码、不补表",
    "卌": "中置未知（舞 按 人+右 `RY`）；按 R6 跳过，不影响首尾码、不补表",
    "龴": "中置未知（疑 按 匕+足 `BZ`）；按 R6 跳过，不影响首尾码、不补表",
    "㇉": "笔画占位符（竖折折钩）→ 归折 `V`（不再忽略）",
    "㇀": "笔画占位符（提）；忽略",
}

MAX_DEPTH = 6
ZH_INITIAL = {"zh": "V", "ch": "I", "sh": "U"}

# ---------------------------------------------------------------- 载入数据


def read_tsv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def load_8105():
    level = {}
    order = []
    for r in read_tsv(DATA / "8105.tsv"):
        ch = r["字"]
        level[ch] = int(r["等级"])
        order.append(ch)
    return order, level


def ensure_ids():
    if IDS_TXT.exists():
        return
    print("缺少 tools/data/ids.txt，尝试从网络下载（cjkvi-ids，GPLv2，不入库）…")
    DATA.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["curl", "-skL", "--noproxy", "*", "-m", "300", "-o", str(IDS_TXT), IDS_URL],
        check=True,
    )


def load_ids():
    ensure_ids()
    forms = {}
    with open(IDS_TXT, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            p = line.rstrip("\n").split("\t")
            if len(p) >= 3 and len(p[1]) == 1:
                forms[p[1]] = p[2]
    return forms


def load_qujian():
    """块表里的双码块：字形 → (首双码根, 尾双码根)。空串表示该位置没有双码根。
    双码方式 = 简化 / 近似：拆字照常拆出本字，码表层另出一套把该字换成双码根的码。"""
    out = {}
    for r in read_tsv(BLOCK_TSV):
        if r.get("双码方式", "").strip():
            out[r["字形"]] = (r.get("首双码根", "").strip(), r.get("尾双码根", "").strip())
    return out


def load_qujian_names():
    """块表「双码根名称」：字形 → (首根名称, 尾根名称)。空串表示按根字形查块表名称。
    一列写一个字表示首尾同名；首尾不同按「首 · 尾」写。只用于第二套提示第三列（名称按原始根取）。"""
    out = {}
    for r in read_tsv(BLOCK_TSV):
        if not r.get("双码方式", "").strip():
            continue
        s = (r.get("双码根名称", "") or "").strip()
        if not s:
            continue
        parts = [p.strip() for p in re.split(r"[·・]", s) if p.strip()]
        h = parts[0] if parts else ""
        t = parts[1] if len(parts) > 1 else h
        out[r["字形"]] = (h, t)
    return out


QUJIAN = load_qujian()
QUJIAN_NAMES = load_qujian_names()
ROOT_KEYS = {}   # 简化根的键：块表 字形→键、名称→键（如 长→I、撇→P）
BLOCK_NO_GLYPHS = set()   # 块表 作块=否 的字形：只供查阅，不当块用（load_tables 每次重读后刷新）


def load_tables():
    """读两本真源账（块表 + 字表），不在这里做任何按字特判。
    返回 (base_keys, base_self, rad_keys, pp_keys, block_name, name_py, char_rows)。
    - base_keys：作块=是 的整字块字形 → [键]（有并收键则两项）
    - base_self：字表 规则=自身拆法 的字 → 自身两码 + 反序
    - rad_keys：偏旁块 + 笔画块 字形 → [键]（作块=否 的字典行不收）
    - pp_keys：生僻块字形 → [键]
    - block_name：字形 → 名称；name_py：名称 → 名音（多音取第一读）
    作块=否 的字形收进模块级 BLOCK_NO_GLYPHS，Coder 判块时不当块用。
    """
    block_rows = read_tsv(BLOCK_TSV)
    char_rows = read_tsv(CHAR_TSV)
    base_keys, rad_keys, pp_keys = {}, {}, {}
    block_name, name_py = {}, {}
    BLOCK_NO_GLYPHS.clear()
    for r in block_rows:
        g, nm, k = r["字形"], r["名称"], r["键"]
        ROOT_KEYS.setdefault(g, k)
        ROOT_KEYS.setdefault(nm, k)
        block_name[g] = nm
        name_py.setdefault(nm, r["名音"].split("；")[0])
        if r["作块"] != "是":
            # 作块=否（字典行）：只供查阅，不当块用（哪怕是一级字也不进整取；按 COMPONENT_EXPAND / IDS 继续拆）
            BLOCK_NO_GLYPHS.add(g)
            continue
        if r["归类"] == "整字块":
            keys = [k]
            if r["并收键"]:
                keys.append(r["并收键"])
            base_keys[g] = keys
        elif r["归类"] in ("偏旁块", "笔画块"):
            rad_keys[g] = [k]
        elif r["归类"] == "生僻块":
            pp_keys[g] = [k]
    base_self = {}
    for r in char_rows:
        if r["规则"] != "自身拆法":
            continue
        codes = [r["自身两码"]]
        rev = r["自身反序"]
        if rev and rev != "—" and rev not in codes:
            codes.append(rev)
        base_self[r["字"]] = codes
    return base_keys, base_self, rad_keys, pp_keys, block_name, name_py, char_rows


def load_bihua(char_rows):
    """字表 规则=笔画 的行：返回 (bihua_codes[字]=[码...], bihua_rows[字]=row)。
    笔画字＝拆自身能拆出的只有笔画、拆不出字的字；辅助码=第一笔+第二笔笔画码（单笔字一位），
    两位码并收反序行（回文码只一行）。不影响它作为整字块被别人拆。"""
    bihua_codes, bihua_rows = {}, {}
    for r in char_rows:
        if r["规则"] != "笔画":
            continue
        c = r["自身两码"]
        codes = [c]
        rev = r["自身反序"]
        if rev and rev != "—" and rev not in codes:
            codes.append(rev)
        bihua_codes[r["字"]] = codes
        bihua_rows[r["字"]] = r
    return bihua_codes, bihua_rows


# ---------------------------------------------------------------- IDS 处理

OPS2 = set("⿰⿱⿴⿵⿶⿷⿸⿹⿺⿻")
OPS3 = set("⿲⿳")


def op_axis(op):
    """顶层运算轴：⿰⿲ 横列 H、⿱⿳ 竖列 V、其余（包围/镶嵌/展开）E。"""
    if op in ("⿰", "⿲"):
        return "H"
    if op in ("⿱", "⿳"):
        return "V"
    return "E"


def parse_tree(form):
    """IDS 前缀式 → 带运算符的树：('leaf', 字) 或 (op, [子…])（标注 [GK] 去掉；子树归一先替换）"""
    form = re.sub(r"\[[^\]]*\]", "", form)
    for k, v in IDS_SUBTREE.items():
        form = form.replace(k, v)

    def rec(i):
        if i >= len(form):
            raise IndexError
        ch = form[i]
        if ch in OPS2:
            a, j = rec(i + 1)
            b, k = rec(j)
            return (ch, [a, b]), k
        if ch in OPS3:
            a, j = rec(i + 1)
            b, k = rec(j)
            c, m = rec(k)
            return (ch, [a, b, c]), m
        return ("leaf", ch), i + 1

    try:
        node, end = rec(0)
        return node if end == len(form) else None
    except (IndexError, RecursionError):
        return None


def load_no_block_common():
    """常见整取排除清单：每行一个字；空行/# 注释忽略。"""
    if not NO_BLOCK_COMMON_TXT.exists():
        return set()
    out = set()
    for i, line in enumerate(NO_BLOCK_COMMON_TXT.read_text(encoding="utf-8").splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if len(s) != 1:
            raise SystemExit(f"{NO_BLOCK_COMMON_TXT} 第 {i} 行应为单个汉字：{s!r}")
        out.add(s)
    return out


# ---------------------------------------------------------------- 单侧未知笔画兜底（笔顺）


def ensure_stroke_data(ch):
    """取 ch 的笔顺数据 JSON：缓存里有就用；没有则从 hanzi-writer-data 下载。失败返回 None。"""
    p = STROKES_DIR / f"{ord(ch):X}.json"
    if p.exists():
        return p
    STROKES_DIR.mkdir(parents=True, exist_ok=True)
    print(f"缺少笔顺数据 {ch}（{p.name}），尝试从网络下载（hanzi-writer-data，不随仓库分发）…")
    try:
        url = STROKE_DATA_URL.format(urllib.parse.quote(ch))
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        raw = urllib.request.urlopen(req, timeout=60).read()
        json.loads(raw.decode("utf-8"))
        p.write_bytes(raw)
        return p
    except Exception:
        return None


_STROKE_CACHE = {}


def stroke_code_of(ch, which="last"):
    """取 ch 末笔 / 起笔归属的七类笔画码：返回 (码, 兜底块字形) 或 None。"""
    if which == "last" and ch in STROKE_LAST_INFER:
        code = STROKE_LAST_INFER[ch]
        return code, STROKE_CODE_GLYPH[code]
    if which == "first" and ch in STROKE_FIRST_INFER:
        code = STROKE_FIRST_INFER[ch]
        return code, STROKE_CODE_GLYPH[code]
    if ch not in _STROKE_CACHE:
        _STROKE_CACHE[ch] = None
        p = ensure_stroke_data(ch)
        if p is not None:
            try:
                out, _n = classify_char(ch, str(STROKES_DIR))
                _STROKE_CACHE[ch] = out
            except Exception:
                _STROKE_CACHE[ch] = None
    out = _STROKE_CACHE[ch]
    if not out:
        return None
    code = out[-1] if which == "last" else out[0]
    return code, STROKE_CODE_GLYPH[code]


class Coder:
    """拆字器：IDS 展开成叶子序列 → 顶层网格整格合并 DP → 单侧未知笔画兜底。"""

    def __init__(self, forms, base_keys, rad_keys, pp_keys, lv1, no_block_common=None, order=None):
        self.forms = forms
        self.base_keys = base_keys
        self.rad_keys = rad_keys
        self.pp_keys = pp_keys
        self.lv1 = lv1
        self.no_block_common = no_block_common or set()
        self._order = order if order is not None else load_8105()[0]
        self._py = {}
        self._leaf_key = {}
        self._index = None

    def py_key(self, ch):
        if ch not in self._py:
            from pypinyin import lazy_pinyin, Style
            ini = lazy_pinyin(ch, style=Style.INITIALS, strict=False)[0].lower()
            if ini in ZH_INITIAL:
                key = ZH_INITIAL[ini]
            else:
                # 零声母（a/o/e 开头）：取拼音首字母当键（er→E、ai/an/ao/ang→A、e/en/eng→E、o/ou→O）
                key = (ini[0] if ini else lazy_pinyin(ch)[0][0]).upper()
            self._py[ch] = key
        return self._py[ch]

    def is_block(self, c):
        """是否可整取块：块表 作块=是 的块（整字/偏旁/生僻块），或一级常用字且不在排除清单/作块=否。"""
        c = IDS_ALIAS.get(c, c)
        if c in EDGE_SPLIT or c in COMPONENT_EXPAND:
            return False
        if c in self.base_keys or c in self.rad_keys or c in self.pp_keys:
            return True
        if c in self.lv1 and c not in self.no_block_common:
            return self.py_key(c) != "?"
        return False

    def keys_of(self, c):
        c = IDS_ALIAS.get(c, c)
        if c in EDGE_SPLIT or c in COMPONENT_EXPAND:
            return []
        if c in self.base_keys:
            return list(self.base_keys[c])
        if c in self.rad_keys:
            return list(self.rad_keys[c])
        if c in self.pp_keys:
            return list(self.pp_keys[c])
        if c in self.lv1 and c not in self.no_block_common:
            k = self.py_key(c)
            if k != "?":
                return [k]
        return []

    # ---------- IDS 展开成叶子树 ----------
    def expand(self, node, depth, unknown):
        """返回 ('leaf', 字形, 状态 block/edge/unknown) 或 ('node', 运算符, 子节点列表)。
        - EDGE_SPLIT（糸）保留为 edge 叶子，收口时按位置取块；
        - COMPONENT_EXPAND（耒/攴/阜…）展开成多叶子（∥ 节点，不参与整格合并）；
        - 可整取块 → block；否则递归拆它的 IDS；仍拆不出 → unknown。"""
        if node[0] == "leaf":
            x = IDS_ALIAS.get(node[1], node[1])
            if x in EDGE_SPLIT:
                return ("leaf", x, "edge")
            if x in COMPONENT_EXPAND:
                chs = [self.expand(("leaf", p), depth + 1, unknown) for p in COMPONENT_EXPAND[x]]
                return ("node", "∥", chs)
            if self.is_block(x):
                return ("leaf", x, "block")
            form = self.forms.get(x)
            if form and form != x and depth < MAX_DEPTH:
                t = parse_tree(form)
                if t is not None:
                    if t[0] == "leaf":
                        return self.expand(t, depth + 1, unknown)
                    return ("node", t[0], [self.expand(c, depth + 1, unknown) for c in t[1]])
            unknown.add(x)
            return ("leaf", x, "unknown")
        return ("node", node[0], [self.expand(c, depth, unknown) for c in node[1]])

    def flatten_tree(self, tree):
        """返回叶子 tokens [(字形, 是否块, 状态)] 与节点区间表 [(起, 止, 运算)]。"""
        toks = []
        nodes = []

        def walk(n):
            if n[0] == "leaf":
                toks.append((n[1], n[2] == "block", n[2]))
                return len(toks) - 1, len(toks)
            s = len(toks)
            for c in n[2]:
                walk(c)
            e = len(toks)
            nodes.append((s, e, n[1]))
            return s, e

        walk(tree)
        return toks, nodes

    def leaf_key(self, c):
        """合并候选块 c 自己的叶子字形序列（其叶子须全是可整取块），作为「长得像什么」的键。"""
        if c in self._leaf_key:
            return self._leaf_key[c]
        self._leaf_key[c] = None
        form = self.forms.get(c)
        if not form or form == c:
            return None
        t = parse_tree(form)
        if t is None:
            return None
        toks, _ = self.flatten_tree(self.expand(t, 0, set()))
        if any(not ok for _, ok, _ in toks):
            return None
        k = tuple(g for g, _, _ in toks)
        self._leaf_key[c] = k
        return k

    def get_index(self):
        """叶子序列 → 可整取块候选（只收 8105 字；按 一级优先、字序 稳定排序）。"""
        if self._index is None:
            idx = collections.defaultdict(list)
            for c in self._order:
                if not self.is_block(c):
                    continue
                k = self.leaf_key(c)
                if k and len(k) > 1:
                    idx[k].append(c)
            for k in idx:
                idx[k].sort(key=lambda c: (0 if c in self.lv1 else 1, c))
            self._index = idx
        return self._index

    # ---------- 顶层网格整格合并（DP） ----------
    @staticmethod
    def leaf_count(n):
        if n[0] == "leaf":
            return 1
        return sum(Coder.leaf_count(c) for c in n[2])

    def grid_of(self, tree):
        """顶层网格：同轴的 ⿰⿲（横列）或 ⿱⿳（竖列）摊平成格子；包围/镶嵌/展开视为单格。"""
        if tree[0] != "node":
            return "E", [tree]
        axis = op_axis(tree[1])
        if axis == "E":
            return "E", [tree]

        def collect(n):
            out = []
            for ch in n[2]:
                if ch[0] == "node" and op_axis(ch[1]) == axis and ch[1] in ("⿰", "⿲", "⿱", "⿳"):
                    out += collect(ch)
                else:
                    out.append(ch)
            return out

        return axis, collect(tree)

    def partition(self, ch, tree, toks, nodes):
        """叶子序列 → 段序列：顶层网格内相邻 ≥2 整格合并为可整取块（同轴、不覆盖整字、块数最少）；
        其余叶子各自成段（block / edge / unknown）。"""
        n = len(toks)
        if n == 0:
            return []
        idx = self.get_index()
        glyphs = tuple(g for g, _, _ in toks)
        node_map = {(s, e) for s, e, _op in nodes}
        axis, cells = self.grid_of(tree)
        cell_bounds = [0]
        for cell in cells:
            cell_bounds.append(cell_bounds[-1] + Coder.leaf_count(cell))
        cell_index = {b: k for k, b in enumerate(cell_bounds)}

        span_c = {}
        if axis != "E":
            for i in range(n):
                if i not in cell_index:
                    continue
                for j in range(i + 2, n + 1):
                    # 只能整格边界、至少跨 2 格（把单格本身改认成别的字不算）
                    if j not in cell_index or cell_index[j] - cell_index[i] < 2:
                        continue
                    # 不得覆盖整字（防 亓 一+廾→开 这种整字改认）
                    if i == 0 and j == n:
                        continue
                    if any(st != "block" for _, _, st in toks[i:j]):
                        continue
                    okc = []
                    for c in idx.get(glyphs[i:j], []):
                        if c == ch:
                            continue
                        tc = parse_tree(self.forms.get(c, ""))
                        if tc is None or tc[0] == "leaf":
                            continue
                        if op_axis(tc[0]) == axis:
                            okc.append(c)
                    if okc:
                        span_c[(i, j)] = okc

        # DP：代价 = (块数, 跨原节点合并数, 合并次数) 越小越好；块数最少优先（两块优先）
        INF = (10 ** 9, 0, 0)
        best = [INF] * (n + 1)
        best[n] = (0, 0, 0)
        choice = {}
        for i in range(n - 1, -1, -1):
            opts = [((1 + best[i + 1][0], best[i + 1][1], best[i + 1][2]), ("single", None, i, i + 1))]
            for j in range(i + 2, n + 1):
                if (i, j) not in span_c:
                    continue
                pen = 0 if (i, j) in node_map else 1
                for c in span_c[(i, j)]:
                    opts.append(((1 + best[j][0], pen + best[j][1], 1 + best[j][2]), ("merge", c, i, j)))
            opts.sort(key=lambda x: x[0])
            best[i] = opts[0][0]
            choice[i] = opts[0][1]

        segs = []
        i = 0
        while i < n:
            kind, c, _a, b = choice[i]
            if kind == "single":
                g, ok, st = toks[i]
                segs.append({"glyph": g, "type": st, "char": g if ok else None})
            else:
                segs.append({"glyph": c, "type": "merged", "char": c})
            i = b
        return segs

    def segs_to_blocks(self, ch, segs):
        """段序列 → 块序列 [(字形, 键列表, 类别)]。
        - edge（糸）按位置取块：首块位取 幺、尾块位取 小，只有这一块时取 小，中置两块都留；
        - 中置未知直接跳过（不凑假块）；首/尾单侧未知取起笔/末笔笔画码兜底（key 为空表示认不出）。"""
        n = len(segs)
        raw = []
        for k, s in enumerate(segs):
            typ = s["type"]
            if typ == "edge":
                head_c, tail_c = EDGE_SPLIT[s["glyph"]]
                if n == 1:
                    raw.append((tail_c, self.keys_of(tail_c), "block"))
                elif k == 0:
                    raw.append((head_c, self.keys_of(head_c), "block"))
                elif k == n - 1:
                    raw.append((tail_c, self.keys_of(tail_c), "block"))
                else:
                    raw.extend([(head_c, self.keys_of(head_c), "block"),
                                (tail_c, self.keys_of(tail_c), "block")])
            elif typ == "block":
                raw.append((s["glyph"], self.keys_of(s["glyph"]), "block"))
            elif typ == "merged":
                raw.append((s["char"], self.keys_of(s["char"]), "merged"))
            else:  # unknown
                if 0 < k < n - 1:
                    continue
                got = stroke_code_of(ch, "first" if k == 0 else "last") if n > 1 else None
                if got:
                    code, glyph = got
                    raw.append((glyph, [code], "stroke"))
                else:
                    raw.append((s["glyph"], [], "unknown"))
        return raw

    def analyse(self, ch):
        """返回 (blocks, unknowns, status)。blocks 按默认顺序（左→右/上→下/外→内）。"""
        # 字本身就在块表生僻块里（乂/丏 等）：按表键直接整字单码，不再按笔画拆
        if ch in self.pp_keys:
            return [(ch, self.pp_keys[ch], "pp")], set(), "ok"
        base_form = self.forms.get(ch)
        if not base_form:
            return None, set(), "无IDS"
        tree = parse_tree(base_form)
        if tree is None:
            return None, set(), "IDS解析失败"
        unknown = set()
        expanded = self.expand(tree, 0, unknown)
        toks, nodes = self.flatten_tree(expanded)
        if not toks:
            return None, unknown, "无可用块"
        segs = self.partition(ch, expanded, toks, nodes)
        blocks = self.segs_to_blocks(ch, segs)
        if not blocks:
            return None, unknown, "无可用块"
        # 首/尾仍认不出 → 不出单码，进人工清单
        if not blocks[0][1] or not blocks[-1][1]:
            return None, unknown, "首尾认不出（无码）"
        # 纯笔画码只给字表 规则=笔画 的字：兜底块不能构成整条码
        if all(b[2] == "stroke" for b in blocks):
            return None, unknown, "两侧都认不出（无码）"
        return blocks, unknown, "ok"


def make_codes(blocks):
    """首尾两码：首块 × 尾块，块内别名/多音自由混搭；每个两码后紧跟反序行。"""
    if len(blocks) == 1:
        codes = []
        for k in blocks[0][1]:
            if k not in codes:
                codes.append(k)
        return codes
    kf = blocks[0][1]
    kl = blocks[-1][1]
    codes = []

    def add(c):
        if c not in codes:
            codes.append(c)

    main = kf[0] + kl[0]
    add(main)
    add(main[::-1])
    for a in kf:
        for b in kl:
            c = a + b
            if c == main:
                continue
            add(c)
            add(c[::-1])
    return codes


def make_qujian_variants(blocks, rkey):
    """简化字块第二套码的替换方案：返回 [(替换后的 blocks, 位置→来源根名称)] 列表
    （被简化的块换成简化根，字形/键都换；名称只在块表「双码根名称」填了时给）。
    作首块用「首块简化」、作尾块用「尾块简化」（空串=该位置无简化根）；顺序：首、尾、首+尾。"""
    if not blocks or not QUJIAN:
        return []

    def with_root(idx, root):
        nb = list(blocks)
        b = blocks[idx]
        nb[idx] = (root, [rkey(root)], b[2])
        return nb

    first, last = blocks[0], blocks[-1]
    if len(blocks) == 1:
        g = first[0]
        if g in QUJIAN:
            h, t = QUJIAN[g]
            h_nm, t_nm = QUJIAN_NAMES.get(g, ("", ""))
            out = []
            seen = []
            for root, nm in ((h, h_nm), (t, t_nm)):
                if not root:
                    continue
                nb = with_root(0, root)
                if nb not in seen:
                    seen.append(nb)
                    out.append((nb, {0: nm} if nm else {}))
            return out
        return []
    h_root = QUJIAN.get(first[0], ("", ""))[0]
    t_root = QUJIAN.get(last[0], ("", ""))[1]
    h_nm = QUJIAN_NAMES.get(first[0], ("", ""))[0]
    t_nm = QUJIAN_NAMES.get(last[0], ("", ""))[1]
    out = []
    if h_root:
        out.append((with_root(0, h_root), {0: h_nm} if h_nm else {}))
    if t_root:
        out.append((with_root(-1, t_root), {len(blocks) - 1: t_nm} if t_nm else {}))
    if h_root and t_root:
        nb = with_root(0, h_root)
        b = blocks[-1]
        nb[-1] = (t_root, [rkey(t_root)], b[2])
        nm = {}
        if h_nm:
            nm[0] = h_nm
        if t_nm:
            nm[len(blocks) - 1] = t_nm
        out.append((nb, nm))
    return out


def make_qujian_alt_codes(blocks, coder):
    """简化字块第二套码（含反序，去重）：由 make_qujian_variants 的每个替换方案套 make_codes。"""
    def rkey(root):
        return ROOT_KEYS.get(root) or coder.py_key(root)

    out = []
    for nb, _nm in make_qujian_variants(blocks, rkey):
        for c in make_codes(nb):
            if c not in out:
                out.append(c)
    return out


# ---------------------------------------------------------------- 拆解提示（Rime 超级注释）

# 人工覆盖字的显示拆解（第三列：第一眼名称字）
OVERRIDE_DISP = {
    "在": "右土",
    "存": "右子",
    "曳": "日钩",
    "卬": "撇耳",
    "叚": "折又",
    "兼": "点八",
    "秉": "千八",
    "垂": "千士",
    "壬": "千横",
    "乘": "千八",
    "段": "撇又",
    "殷": "撇又",
    "噩": "王口",
    "甩": "月钩",
    "养": "点竖",
    "聿": "左丰",
    "耒": "丰八",
    "敖": "丰文",
    "凫": "鸟几",
    "枭": "鸟木",
    "袅": "鸟衣",
    "廿": "草横",
    "丏": "丐竖",
    "卅": "川横",
    "丞": "水横",
    "佥": "人横",
    "禺": "田内",
    "毌": "母竖",
    "年": "人竖",
    "孑": "了横",
    "孓": "了捺",
    "亏": "二折",
    "亟": "了横",
    "桌": "竖木",
    "函": "了上",
    "睿": "竖目",
    "壑": "竖土",
}

# 字表自身拆法的第三列局部覆盖（字 → 第三列整串名称）：默认按块表名称取名不对时填。
# 走 自身拆法 土+龰：龰 在块表叫 足，但它是走字底、这里按来源叫 走，显示 土走。
BASE_DISP_OVERRIDE = {
    "走": "土走",
}

# 人工覆盖字第 1 列的字形（对照 OVERRIDE_DISP；非 BMP 字形由 safe_glyph 用 ␣ 占位）
OVERRIDE_GLYPH = {
    "在": "𠂇土",
    "存": "𠂇子",
    "曳": "日㇂",
    "卬": "丿卩",
    "叚": "乛又",
    "兼": "丷八",
    "秉": "千八",
    "垂": "千士",
    "壬": "千一",
    "乘": "千八",
    "段": "丿又",
    "殷": "丿又",
    "噩": "王口",
    "甩": "月乚",
    "养": "丷丨",
    "聿": "彐丰",
    "耒": "丰八",
    "敖": "丰文",
    "凫": "鸟几",
    "枭": "鸟木",
    "袅": "鸟衣",
    "廿": "廾一",
    "丏": "丐丨",
    "卅": "川一",
    "丞": "水一",
    "佥": "人一",
    "禺": "田内",
    "毌": "母丨",
    "年": "𠂉丨",
    "孑": "了一",
    "孓": "了㇏",
    "亏": "二㇉",
    "亟": "了一",
    "桌": "丨木",
    "函": "了上",
    "睿": "丨目",
    "壑": "丨土",
}

STROKE_GLYPH = {"横": "一", "竖": "丨", "撇": "丿", "点": "丶", "捺": "㇏", "折": "乛", "钩": "乚", "乙": "乙", "提": "㇀", "竖提": "𠄌"}

# 笔画字提示用：字表「第一笔/第二笔」的笔画名 → 显示字形（全部取自 BMP，避免安全占位符把字形替成 ␣）
BIHUA_HINT_GLYPH = {
    "横": "一", "竖": "丨", "撇": "丿", "点": "丶", "捺": "㇏", "提": "㇀",
    "横折": "㇕", "横折钩": "㇆", "横撇/横钩": "㇇", "撇折": "㇜",
    "竖钩": "亅", "竖弯钩": "乚", "横折弯钩": "㇈", "竖弯": "㇄",
    "竖折折钩": "㇉", "斜钩": "㇂", "竖提": "㇙", "撇点": "㇛",
    "卧钩": "㇃", "横折折撇": "㇋", "横折折折钩": "㇡", "横斜钩": "㇠",
    "横折折": "㇅", "横折折折": "㇎",
}


# 笔画字提示第 3 列只写七类笔画块名（笔画块在块表里的名称，单字，与码字母一一对应），不写完整笔画名
SEVEN_STROKE_NAME = {"H": "横", "U": "竖", "P": "撇", "N": "捺", "D": "点", "V": "折", "G": "钩"}


def bihua_hint_parts(row):
    """笔画字的拆解提示：按字表第一笔+第二笔，返回（字形串, 七类块名单字串）；单笔字只取第一笔。
    第 1 列给具体笔画字形（丿㇋/丿㇈…），第 3 列只给七类单字名（横/竖/撇/捺/折/钩/点）。"""
    s1 = (row.get("第一笔") or "").strip()
    s2 = (row.get("第二笔") or "").strip()
    strokes = [s1] + ([s2] if s2 and s2 != "—" else [])
    unknown = [s for s in strokes if s not in BIHUA_HINT_GLYPH or s not in STROKE_CLASS]
    if unknown:
        raise ValueError(f"笔画字 {row.get('字')} 的笔画名没有字形映射或七类归属：{unknown}")
    return ("".join(BIHUA_HINT_GLYPH[s] for s in strokes),
            "".join(SEVEN_STROKE_NAME[STROKE_CLASS[s]] for s in strokes))


def make_hint_ctx(char_rows, block_name, name_py, levels):
    """拆解提示/拆字查询表共用的取名与字形函数集合。"""
    # 别名括号判定的「名字集合」：所有块名称 + 字表里的字（不含偏旁/生僻字形本身）
    name_set = set(block_name.values()) | {r["字"] for r in char_rows}
    # 拆解词元里的「一」按字本身显示（当块时显示「横」）
    BASE_SELF_DISP = {"一"}

    def hint_name(name):
        """名称不是一级常用字时紧贴名音（带调拼音）；读音来自块表「名音」列。"""
        p = name_py.get(name, "")
        if p and levels.get(name) != 1:
            return name + p
        return name

    def disp_block(c):
        # 当块怎么叫、注什么音只看块表「名称 / 名音」：豸→犬 Q、尢→尤 Y、一→横 H
        return hint_name(block_name.get(c, c))

    def safe_glyph(g):
        """字形原形：非 BMP（扩展区）字形通常显示不了 → 用占位符 ␣（U+2423）占位，不取近似。"""
        if not g:
            return "␣"
        return "".join(ch if ord(ch) <= 0xFFFF else "␣" for ch in g)

    def split_alias(t):
        """'八(丷)' → ('八','丷')；括号里不是单字的当注释，返回 None"""
        m = re.fullmatch(r"(.+?)[（(](.)[)）]", t)
        return (m.group(1), m.group(2)) if m else None

    def token_glyph(tok):
        t = re.sub(r"（[^）]*）", "", tok.strip()).strip()
        if not t:
            return ""
        al = split_alias(t)
        if al:
            a, b = al
            if a in name_set and b not in name_set:
                g = b
            elif b in name_set and a not in name_set:
                g = a
            elif a in block_name:
                g = a
            else:
                g = b
        else:
            g = re.sub(r"[（(].*?[)）]", "", t).strip() or t
        if g in STROKE_GLYPH:
            return STROKE_GLYPH[g]
        return g if len(g) == 1 else ""

    def token_disp(tok):
        tok = tok.strip()
        if not tok:
            return ""
        if "归横" in tok:
            return "横"
        if tok[0] == "点":
            return "点"
        if tok in ("丷", "⺍"):
            return block_name.get(tok, "点")
        if tok[0] in ("勾", "钩"):      # 钩(乚)：先于「含钩的复合折」判
            return "钩"
        if tok.startswith(("竖钩", "斜钩", "竖弯钩")):   # 竖钩 亅、斜钩 ㇂、竖弯钩 乚 都归钩 G
            return "钩"
        if any(k in tok for k in ("折", "钩", "弯")):   # 横折钩 / 竖折折钩 / 横斜钩 / 横钩… 复合折仍归折
            return "折"
        if tok[0] in "横竖撇捺提":
            return "横" if tok[0] == "提" else tok[0]
        m = re.match(r"([^\s（(]+)(?:[（(]([^）)]*)[）)])?", tok)
        head = m.group(1) if m else tok
        par = (m.group(2) or "").replace("≈", "").strip() if m else ""
        for cand in (head, par):
            if not cand:
                continue
            if cand in BASE_SELF_DISP:
                return hint_name(cand)
            if cand in block_name:
                return hint_name(block_name[cand])
        if head in name_set:
            return hint_name(head)
        return hint_name(head[:1])

    def split_toks(d):
        # 全角括号都是注记（首尾取… / 另收… / 字+笔画… / 殳=几+又…），整段剥掉；
        # 半角括号是别名（卜(⺊) / 刀(𠂊)），括号里的 + 不切词
        d = re.sub(r"（[^）]*）", "", d)
        out, buf, depth = [], "", 0
        for c in d:
            if c == "(":
                depth += 1
            elif c == ")":
                depth = max(0, depth - 1)
            if depth == 0 and c in "+＋、":
                out.append(buf)
                buf = ""
            else:
                buf += c
        out.append(buf)
        return [t.strip() for t in out if t.strip()]

    def base_disp(d):
        toks = split_toks(d)
        if not toks:
            return ""
        if len(toks) == 1:
            return token_disp(toks[0])
        return token_disp(toks[0]) + token_disp(toks[-1])

    def base_glyph(d):
        toks = split_toks(d)
        if not toks:
            return ""
        if len(toks) == 1:
            return token_glyph(toks[0])
        return token_glyph(toks[0]) + token_glyph(toks[-1])

    return {"hint_name": hint_name, "disp_block": disp_block, "safe_glyph": safe_glyph,
            "token_glyph": token_glyph, "token_disp": token_disp,
            "base_disp": base_disp, "base_glyph": base_glyph, "split_toks": split_toks}


def build_hints(order, table, blocks_map, source, char_rows, block_name, name_py, levels):
    """生成 码表/富贵码-拆解提示.txt：字<TAB>字形 键位 名称（三列；纯富贵码自己的数据，不引用别的方案）。

    - 第 1 列 字形：拆出来的字块原字形（扌/龰/⺍/亻/⺈ 等）；字形显示不了（扩展区等）用占位符 ␣，不拿近似字顶替。
    - 第 2 列 键位：富贵码两码（首选码）。
    - 第 3 列 名称：富贵码对应的正经名称字（扌→手、龰→足、⺍→点、亻→人、丷→点…），不显示变体字形。
    - 笔画字（字表 规则=笔画）：第 1 列显示第一笔+第二笔的笔画字形（十→一丨、及→丿㇋）、第 3 列只显示对应的七类块名单字（十→横竖、及→撇折、几→撇折）；单笔字只取第一笔（一→一 H 横、乙→㇈ V 折）。
    """
    base_rows = {r["字"]: r for r in char_rows if r["规则"] == "自身拆法"}
    bihua_rows = {r["字"]: r for r in char_rows if r["规则"] == "笔画"}
    ctx = make_hint_ctx(char_rows, block_name, name_py, levels)
    hint_name, disp_block, safe_glyph = ctx["hint_name"], ctx["disp_block"], ctx["safe_glyph"]
    base_disp, base_glyph, token_glyph, token_disp, split_toks = (
        ctx["base_disp"], ctx["base_glyph"], ctx["token_glyph"], ctx["token_disp"], ctx["split_toks"])

    lines = [
        "# 富贵码 · 拆解提示（供 Rime 超级注释 / super_replacer 的 chaifen 规则使用）",
        "# 格式：字<TAB>字形 键位 名称（三列，空格分开；键位=首选码）；有两套码的字每一列都用 / 并排写两套（首选在前）",
        "# 第 1 列 字形：拆出来的两块原字形（扌/龰/⺍/亻/⺈…；显示不了的扩展区字形用占位符 ␣ 占位，不取近似）；第 2 列 键位：富贵码两码；第 3 列 名称：富贵码对应的正经名称字（扌→手、龰→足、⺍→点、亻→人、丷→点）；笔画字按字表第一笔+第二笔显示：第 1 列笔画字形、第 3 列七类块名单字（十→一丨 横竖，口→丨㇕ 竖折，及→丿㇋ 撇折，单笔字一笔）；名称不是一级常用字时紧贴名音（如 佥qiān、隹zhuī），中间无空格；有两套码的字三列各写 首选/次选（如 口人/冂大 KR/XD 口人/下大）",
    ]
    one_lines = [
        "# 富贵码 · 拆解提示（Rime super_replacer 用；显示第一列＋第三列：字形 名称）",
        "# 格式：字<TAB>字形 名称（如 打→扌丁 手丁、是→旦龰 旦足；名称不是一级常用字时紧贴名音，如 剑→佥刂 佥qiān刀）；有两套码的字两套都写，中间用 / 隔开（如 齿→止人/止凵 止人/止上）；三列完整版见 tools/chaifen/富贵码-拆解提示-三列.txt",
    ]
    n = 0
    for ch in order:
        codes = table.get(ch)
        if not codes:
            continue
        code = codes[0]
        src = source.get(ch)
        if src == "override":
            disp = OVERRIDE_DISP.get(ch, ch)
            raw = (OVERRIDE_GLYPH.get(ch) or disp)
            raw = safe_glyph(raw)
        elif src == "bihua":
            # 笔画字：第 1 列显示前两笔的笔画字形、第 3 列显示前两笔的笔画名（单笔字只取第一笔）
            row = bihua_rows.get(ch)
            if row is None:
                raise ValueError(f"笔画字 {ch} 在字表里找不到 规则=笔画 行")
            raw, disp = bihua_hint_parts(row)
            raw = safe_glyph(raw)
        elif src == "base":
            row = base_rows[ch]
            disp = BASE_DISP_OVERRIDE.get(ch) or base_disp(row["自身拆法"])
            raw = safe_glyph(base_glyph(row["自身拆法"]))
        elif ch in blocks_map:
            bl = blocks_map[ch]
            raw = safe_glyph(bl[0][0]) + (safe_glyph(bl[-1][0]) if len(bl) > 1 else "")
            disp = disp_block(bl[0][0]) + (disp_block(bl[-1][0]) if len(bl) > 1 else "")
        else:
            raw = disp = ch
        # 简化第二套码（非首选码的那些）：字形/名称换成简化根（如 纟黾 -> 纟电、髟宾 -> 长宾）
        qj_alt_disp = {}
        if ch in blocks_map and QUJIAN:
            bl = blocks_map[ch]
            primary_codes = set(make_codes(bl))

            def _root_key(root):
                if root in ROOT_KEYS:
                    return ROOT_KEYS[root]
                from pypinyin import lazy_pinyin, Style
                ini = lazy_pinyin(root, style=Style.INITIALS, strict=False)[0].lower()
                return ZH_INITIAL.get(ini, (ini[0] if ini else lazy_pinyin(root)[0][0]).upper())

            def _root_glyph(x):
                if x in block_name:
                    return x
                for g, nm in block_name.items():
                    if nm == x:
                        return g
                return x

            for vbl, vnames in make_qujian_variants(bl, _root_key):
                idxs = [0] if len(vbl) == 1 else [0, len(vbl) - 1]
                gs = [vbl[i][0] for i in idxs]
                vraw = "".join(safe_glyph(_root_glyph(g)) for g in gs)
                # 第三列名称按原始根取：填了「双码根名称」用来源名，否则按根字形查块表名称
                vdisp = "".join(
                    hint_name(vnames[i]) if i in vnames else disp_block(_root_glyph(g))
                    for i, g in zip(idxs, gs)
                )
                for c in make_codes(vbl):
                    if c not in primary_codes and c not in qj_alt_disp:
                        qj_alt_disp[c] = (vraw, vdisp)
        # 两套码（第二套码/判断码 EXTRA_CODES，或含多音两收块 曾 C/Z、重 V/I）：两套都写，用 / 隔开
        reps = []
        seen_codes = set()
        for c in codes:
            if c in seen_codes:
                continue
            reps.append(c)
            seen_codes.add(c)
            seen_codes.add(c[::-1])
        parts3 = [raw]
        parts_code = [code]
        parts1 = [disp if disp.strip() else " "]
        for c2 in reps[1:]:
            if c2 in qj_alt_disp:
                raw2, disp2 = qj_alt_disp[c2]
            elif ch in EXTRA_GLYPH:
                raw2 = safe_glyph(EXTRA_GLYPH[ch])
                disp2 = EXTRA_DISP[ch] if ch in EXTRA_DISP else disp
            else:
                raw2, disp2 = raw, disp
            parts3.append(raw2)
            parts_code.append(c2)
            parts1.append(disp2 if disp2.strip() else " ")
        lines.append(f"{ch}\t" + "/".join(parts3) + " " + "/".join(parts_code) + " " + "/".join(parts1))
        one_lines.append(f"{ch}\t" + "/".join(parts3) + " " + "/".join(parts1))
        n += 1
    OUT_HINTS_FULL.parent.mkdir(parents=True, exist_ok=True)
    OUT_HINTS_FULL.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_HINTS_1COL.write_text("\n".join(one_lines) + "\n", encoding="utf-8")
    return n


# ---------------------------------------------------------------- 生成


def main():
    order, level = load_8105()
    forms = load_ids()
    base_keys, base_self, rad_keys, pp_keys, block_name, name_py, char_rows = load_tables()
    bihua_codes, bihua_rows = load_bihua(char_rows)
    lv1 = {c for c in order if level[c] == 1}
    coder = Coder(forms, base_keys, rad_keys, pp_keys, lv1, load_no_block_common() | BLOCK_NO_GLYPHS)

    table = {}      # char -> [codes]
    source = {}     # char -> base / ids / override / atom / pp / bihua
    blocks_map = {}
    unknown_chars = collections.defaultdict(set)   # comp -> set(chars affected)
    unknown_level1 = collections.defaultdict(set)
    unresolved = []

    for ch in order:
        if ch in bihua_codes:
            # 笔画字：辅助码=第一笔+第二笔笔画码（单笔字一位），并收反序行
            table[ch] = list(bihua_codes[ch])
            source[ch] = "bihua"
            continue
        if ch in OVERRIDES:
            codes = []
            for c in OVERRIDES[ch]:
                codes.append(c)
                if len(c) == 2 and c[::-1] != c and c[::-1] not in codes:
                    codes.append(c[::-1])
            for extra in EXTRA_CODES.get(ch, []):
                for c in (extra, extra[::-1] if len(extra) == 2 else None):
                    if c and c not in codes:
                        codes.append(c)
            table[ch] = codes
            source[ch] = "override"
            continue
        if ch in base_self:
            codes = list(base_self[ch])
            for extra in EXTRA_CODES.get(ch, []):
                for c in (extra, extra[::-1] if len(extra) == 2 else None):
                    if c and c not in codes:
                        codes.append(c)
            table[ch] = codes
            source[ch] = "base"
            continue
        blocks, unknown, status = coder.analyse(ch)
        if blocks:
            blocks = trim_stroke_tail(blocks)
            codes = make_codes(blocks)
            for c in make_qujian_alt_codes(blocks, coder):
                if c not in codes:
                    codes.append(c)
            for extra in EXTRA_CODES.get(ch, []):
                for c in (extra, extra[::-1] if len(extra) == 2 else None):
                    if c and c not in codes:
                        codes.append(c)
            table[ch] = codes
            source[ch] = "pp" if (len(blocks) == 1 and blocks[0][2] == "pp") else "ids"
            blocks_map[ch] = blocks
            for u in unknown:
                unknown_chars[u].add(ch)
                if level[ch] == 1:
                    unknown_level1[u].add(ch)
        elif ch in ATOM_FALLBACK:
            code = ATOM_FALLBACK[ch]
            table[ch] = [code] + ([code[::-1]] if len(code) == 2 and code[::-1] != code else [])
            source[ch] = "atom"
            unresolved.append((ch, status, ""))
        else:
            unresolved.append((ch, status, forms.get(ch, "")))

    # ---------------- 校验
    errs = []
    for ch, codes in table.items():
        if not codes:
            errs.append((ch, "空码"))
        for c in codes:
            if not re.fullmatch(r"[A-Z]{1,2}", c):
                errs.append((ch, f"非法码 {c}"))
    missing = [ch for ch in order if ch not in table]
    if missing:
        errs.append("无码字（待补字表 / 块表）：" + "、".join(f"{c}（等级 {level[c]}）" for c in missing))

    # ---------------- 写码表
    OUT_DIR.mkdir(exist_ok=True)
    lines = [
        "# name: 富贵码 v0.10",
        "# 字表: 通用规范汉字表 8105（一级 3500 / 二级 3000 / 三级 1605）",
        "# 规则: 两码制（首+尾；笔画字取第一笔+第二笔笔画码，单笔字一位），两码并收反序行；多音两收（并收键）",
        "# 生成: tools/build_code_table_and_decomposition_hints.py（勿手改；改表/规则后重跑）",
        "# 拆字底稿: cjkvi-ids / CHISE IDS（GPLv2，仅作初稿底稿；分发前核许可）",
        "# 格式: 字=码；一字多行按优先级：首尾 → 反序 → 判断码 / 第二编码",
    ]
    for ch in order:
        for c in table.get(ch, []):
            lines.append(f"{ch}={c}")
    OUT_TABLE.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # ---------------- 统计
    n_total = len(order)
    n_covered = sum(1 for ch in order if ch in table)
    by_level = {lv: (sum(1 for ch in order if level[ch] == lv and ch in table),
                     sum(1 for ch in order if level[ch] == lv)) for lv in (1, 2, 3)}
    src_cnt = collections.Counter(source.values())
    code_counts = [len(table[ch]) for ch in order if ch in table]
    single_codes = [ch for ch in order if ch in table and len(table[ch][0]) == 1]
    single_lv1 = [ch for ch in single_codes if level[ch] == 1]
    total_rows = sum(code_counts)

    # 21 字核对
    official = [
        ("朝", "VY"), ("首", "DZ"), ("禾", "QB"), ("木", "UB"), ("女", "VP"),
        ("王", "HT"), ("十", "HU"), ("土", "UH"), ("干", "HU"), ("鹤", "GN"),
        ("国", "KY"), ("好", "NZ"), ("和", "HK"), ("微", "RW"), ("赢", "WF"),
        ("嬴", "WF"), ("思", "TX"), ("杏", "MK"), ("如", "NK"), ("我", "UG"),
        ("面", "IK"),
    ]
    ok21 = sum(1 for ch, exp in official if table.get(ch, [""])[0] == exp)

    # ---------------- 写争议字清单
    rep = []
    rep.append("# 争议字清单 · v0.10（自动生成，待人过目）\n")
    rep.append("> 本文件由 `tools/build_code_table_and_decomposition_hints.py` 自动写出，每次重跑覆盖；**不要手改**——裁决后写回规则卡/两本真源表（块表、字表）或脚本顶部的人工配置，再重跑。\n")
    rep.append("## 1. 总览\n")
    rep.append(f"- 目标字表：通用规范汉字表 **8105** 字（一级 3500 / 二级 3000 / 三级 1605）")
    rep.append(f"- 有码字数：**{n_covered} / {n_total}**（一级 {by_level[1][0]}/{by_level[1][1]}，二级 {by_level[2][0]}/{by_level[2][1]}，三级 {by_level[3][0]}/{by_level[3][1]}）")
    rep.append(f"- 码表行数：**{total_rows}** 行（`字=码`）；每字码数 {min(code_counts)}～{max(code_counts)}，平均 {total_rows / max(1, len(code_counts)):.2f}")
    rep.append(f"- 首码长度：单字母码 **{len(single_codes)}** 字（一级 {len(single_lv1)}、二级 {len(single_codes) - len(single_lv1) - sum(1 for ch in single_codes if level[ch] == 3)}、三级 {sum(1 for ch in single_codes if level[ch] == 3)}）")
    rep.append(f"- 生成来源：笔画字 {src_cnt.get('bihua', 0)}、字表直用 {src_cnt.get('base', 0)}、IDS 算法 {src_cnt.get('ids', 0)}、人工覆盖 {src_cnt.get('override', 0)}、独体字笔画暂定 {src_cnt.get('atom', 0)}、生僻块单码 {src_cnt.get('pp', 0)}")
    rep.append(f"- 与 21 个已定字核对：**{ok21} / 21** 首码一致（含 王 的并行码 `GH`、赢/嬴 判断码另收）\n")

    if errs:
        rep.append("### ⚠ 校验异常\n")
        for e in errs:
            rep.append(f"- {e}")
        rep.append("")

    rep.append("## 2. 与已经拍板的 21 字核对\n")
    rep.append("| 字 | 已定首选码 | 生成首码 | 生成全部码 | 结论 |")
    rep.append("|---|---|---|---|---|")
    for ch, exp in official:
        codes = table.get(ch, [])
        first = codes[0] if codes else "—"
        rep.append(f"| {ch} | `{exp}` | `{first}` | {' '.join('`' + c + '`' for c in codes) or '—'} | {'✅' if first == exp else '❌'} |")
    rep.append("")

    rep.append("## 3. 单字母码（笔画字里的单笔字：一、乙）\n")
    rep.append("口径见 `docs/09-块体系/字表.tsv`（规则=笔画）：笔画字的辅助码=第一笔+第二笔笔画码（七类，见规则卡 §6），单笔字只有第一笔一位；这里列首码为单字母的笔画字（一级 3500 之内者）；\n")
    rep.append("`" + " ".join(f"{ch}:{table[ch][0]}" for ch in single_lv1) + "`\n")

    rep.append("## 4. 未识别部件（算法跳过/忽略的块）Top 30\n")
    rep.append("影响字数 = 受影响的 8105 字头数（含嵌套展开）；一级列 = 一级字里受影响的字数。\n")
    rep.append("| 部件 | 影响字数 | 一级字 | 例字（一级） | 生成器处理 / 建议 |")
    rep.append("|---|---|---|---|---|")
    for comp, chs in sorted(unknown_chars.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:30]:
        ex = "".join(sorted(unknown_level1.get(comp, []))[:12]) or "".join(sorted(chs)[:12])
        if comp in IDS_ALIAS:
            how = f"归一为 `{IDS_ALIAS[comp]}`（同形异写）"
        else:
            how = CANDIDATE_SUGGEST.get(comp, "未识别（跳过）；按 R6 处理，不补表")
        rep.append(f"| {comp} | {len(chs)} | {len(unknown_level1.get(comp, []))} | {ex} | {how} |")
    rep.append("")

    rep.append("## 5. 生成器的结构假设（IDS 同形归一）\n")
    rep.append("- 只归一“同一个部件的不同写法”，不是新增设计裁决：")
    rep.append("  - `丷`（两点）、`⺍`（三点）已独立列为块，都叫「点」→ `D`（不再按 八 `B` / 学 `X` 近似）：半 = 丷 + 丰 `DF`、首 = 丷 + 自 `DZ`、兴 = ⺍ + 八 `DB`；`𦍌` 不像羊、不近似成羊（子树拆 `丷+王`）：盖 = 丷 + 皿 `DM`、美 = 丷 + 大 `DD`")
    rep.append("  - `囬` → 囗（`K`）：面 = 厂 + 口 的先例（尾只认口）")
    rep.append("  - `𠦝` → 龺（`U`）：朝 左旁的写法，龺→十 `U`")
    rep.append("  - `㐅` → 乂（`I`）：乂 的异写（块表（生僻块）：乂 只按「叉」I）")
    rep.append("  - `𧘇` → 衣（`Y`）：衣字底")
    rep.append("  - 子树 `⿰𠄌⿺乀丿` → 衣（`Y`）：IDS 里拆散的衣字底（丧/展/畏），第一眼就是一整个衣")
    rep.append("- 其余未识别部件**不硬凑**：中置直接跳过；首/尾单侧未知按该字起笔/末笔的七类笔画码兜底（仍受首尾避单笔画约束），两端都认不出进人工清单、不出单码（规则卡 R6）。")
    rep.append("- `阝` 已收进块表（归类=偏旁块，名称 耳 `E`），不再靠别的多码来源。\n")

    rep.append("## 6. 无码字与人工暂定\n")
    if unresolved:
        rep.append("- 以下字 IDS 拆不出任何可用块，v0.10 **暂无码**（待补字表 / 块表）：")
        for ch, status, form in unresolved:
            if ch not in table:
                rep.append(f"  - {ch}（{status}）{('IDS: ' + form) if form else ''}（等级 {level[ch]}）")
    atom_used = [ch for ch in order if source.get(ch) == "atom"]
    if atom_used:
        rep.append("- 独体字笔画暂定（R5 首笔+尾笔，算法无拆解；待补字表后改为正式条目）：")
        for ch in atom_used:
            rep.append(f"  - {ch} = `{table[ch][0]}`（等级 {level[ch]}）")
    for ch in OVERRIDES:
        rep.append(f"- 人工覆盖：{ch} = `{OVERRIDES[ch][0]}`（{OVERRIDE_NOTES.get(ch, '')}）")
    pp_used = [ch for ch in order if source.get(ch) == "pp"]
    if pp_used:
        rep.append("- 生僻块单码（该字本身就在生僻部件表，按表键整字单码）：" + "、".join(f"{ch}=`{table[ch][0]}`" for ch in pp_used) + "。")
    rep.append("- 单字补码（按字补第二套拆法，见 `docs/09-块体系/单字补码清单.tsv`）：" + "；".join(f"`{ch}` 补 `{c}`（{EXTRA_DISP.get(ch, ch)}）" for ch, cs in EXTRA_CODES.items() for c in cs) + "。")
    rep.append("- 双码块（27 个：隹 缶 髟 聿 黾 畺 龠 + 龺 圭 攴 毋 乂 丏 㠯 疌 㔾 尢 彑 旡 豸 朿 疋 冘 爿 卅 己 廿）：拆字照常拆出本块，本音一套 + 双码根一套两套码都收（同键去重）；糸 / 阜 是普通块、攴 是双码块（本音 `P` / 简化 又 `Y`），不按位置取块或展开；`殳` 非常用字，按 `几`+`又` 拆（殷=`PY`、般=`VY`、投=`UY`…）。")
    rep.append("- 多音块两收（块表「并收键」列）：`曾`（`C`/`Z`）、`重`（`V`/`I`）；`乐` 按第一反应只取 `lè`（`L`），不两收（长 只留 cháng→I）；R10 多音复核已收口。")

    OUT_REPORT.write_text("\n".join(rep) + "\n", encoding="utf-8")

    # ---------------- 控制台摘要
    print(f"字表 {n_total}，有码 {n_covered}；码表行 {total_rows}")
    print(f"来源 {dict(src_cnt)}")
    print(f"21 字核对 {ok21}/21")
    if errs:
        print("校验异常：", errs[:10])
    n_hints = build_hints(order, table, blocks_map, source, char_rows, block_name, name_py, level)
    print("已写出：", OUT_TABLE.relative_to(ROOT), OUT_REPORT.relative_to(ROOT),
          OUT_HINTS_FULL.relative_to(ROOT), OUT_HINTS_1COL.relative_to(ROOT), f"（{n_hints} 条提示）")


if __name__ == "__main__":
    main()
