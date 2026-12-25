# -*- coding: utf-8 -*-
"""富贵码 · 生成器（阶段 4）

按《拆字规则卡》R1～R10 + 三张机读表，给《通用规范汉字表》8105 批量生成两码初稿。

用法：
    python tools/build_codes.py

输入：
    docs/07-基础拆解字/基础拆解字表.tsv   （327 条：块键 + 自身两码 + 反序 + 备注里的混搭码）
    docs/06-偏旁命名/偏旁命名表.tsv        （偏旁 → 键）
    docs/06-偏旁命名/偏僻部件表.tsv        （偏僻部件 → 键）
    tools/data/8105.tsv                   （等级 \t 字）
    tools/data/ids.txt                    （cjkvi-ids 的 CHISE IDS；GPLv2，不入库，脚本会自动下载）

输出：
    码表/富贵码-v0.1.txt
    码表/争议字清单-v0.1.md
    tools/chaifen/富贵码-拆解提示-三列.txt
    tools/chaifen/富贵码-拆解提示-一列.txt
"""
import csv
import collections
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "tools" / "data"
BASE_TSV = ROOT / "docs" / "07-基础拆解字" / "基础拆解字表.tsv"
RAD_TSV = ROOT / "docs" / "06-偏旁命名" / "偏旁命名表.tsv"
PP_TSV = ROOT / "docs" / "06-偏旁命名" / "偏僻部件表.tsv"
IDS_TXT = DATA / "ids.txt"
IDS_URL = "https://cdn.jsdelivr.net/gh/cjkvi/cjkvi-ids@master/ids.txt"
OUT_DIR = ROOT / "码表"
OUT_TABLE = OUT_DIR / "富贵码-v0.1.txt"
OUT_REPORT = OUT_DIR / "争议字清单-v0.1.md"
HINTS_DIR = ROOT / "tools" / "chaifen"
OUT_HINTS_FULL = HINTS_DIR / "富贵码-拆解提示-三列.txt"
OUT_HINTS_1COL = HINTS_DIR / "富贵码-拆解提示-一列.txt"
# 常见整取块排除清单（每行一个字；列在清单里的字不再自动作为一级整取块，改按 IDS 继续拆）
NO_BLOCK_COMMON_TXT = DATA / "常见整取排除.txt"
# 生僻字标音表（字<TAB>拼音<TAB>备注；只给生僻块在提示第三列紧贴标注带调拼音）
PINYIN_TSV = DATA / "生僻字标音.tsv"
# 笔画字表：拆自身首位只能是笔画、拆不出字的字；辅助码=第一笔+第二笔笔画码（单笔字一位），并收反序行
# —— 与是不是基础块无关（笔画字照样可以当基础块被别人拆）
BIHUA_TSV = ROOT / "docs" / "08-笔画字" / "笔画字表.tsv"
# ---------------------------------------------------------------- 人工配置

# 块键多音并行（R10；两读都常见才两收）。基础表 块键 列只写首选，这里补备选。
# 2026-12-25 第65批（用户定）：长 不算双音，只留 cháng→I（zhǎng V 并行已删）。
MULTI_BLOCK_KEYS = {
    "曾": ["C", "Z"],
    "重": ["V", "I"],
    "乐": ["L", "Y"],
}

# IDS 变体写法 → 表内标准部件（同形异写才归一；不是新的设计裁决）
IDS_ALIAS = {
    # 䒑（丷+一）2026-12-23 第 16 批起取消「羊头」：不单独映射，走 IDS 自动拆 丷+一（丷=八 B）
    "𠤎": "匕",   # 化/叱 的右旁，匕 的异写（第 7 批）
    "㣺": "心",   # 心字底（恭/慕/添/舔/忝…）的 IDS 写法 ⿰小丶 → 心 X（第 7 批）
    "丌": "廾",   # 丌 = 一+撇+竖，与 廾 同形（畀/痹/亓/淠/箅；同 鼻=自+廾 先例；第 7 批）
    "囬": "囗",   # 面 尾只认口/囗（面=厂+口 先例）
    "𠦝": "龺",   # 朝 左旁，龺→十 U
    "㐅": "乂",   # 乂 的异写（偏僻表：乂 只按「叉」I 一码）
    "𧘇": "衣",   # 衣字底（衤/衣 归族）
    "𭕄": "⺍",   # 学字头的 IDS 写法（偏旁表 ⺍→学 X）
    "㇉": "乛",   # 笔画占位符 竖折折钩 → 折 V（丂=一+折；2026-12-23 回归审计第 4 批；2026-12-24 第59批 乚 改「钩」G，㇉ 仍归折，改指 乛）
    "𠫓": "亠",   # 𠫓 的 IDS 写作 ⿻一厶 丢了点 → 亠(文 W)（充/弃/育；第 4 批）
    "戶": "户",   # 繁体 戶 是 户 的异写 → 户 H（所=户+斤；第 4 批）
    "𠘧": "几",   # 殳 的上件，同 几（殳 不单作块、拆 几+又；第 51 批）
}

# IDS 子树整块归一：扫描整条 IDS 串，命中就把这棵子树当作右边那个块（同形异写，不是新裁决）
# 衣字底在 IDS 里被拆成 ⿰𠄌⿺乀丿（丧/展/畏/辰 等），第一眼就是一整个「衣」→ Y
IDS_SUBTREE = {
    "𦍌": "⿱丷王",   # 2026-12-25 第64批（用户定）：𦍌 不像羊、不近似成羊；拆回 丷+王（两点+王），9 个 𦍌 字头字按首尾取码
    "⿰𠄌⿺乀丿": "衣",
    "⿻コ一": "彐",   # コ+一 重叠 = 彐 J（尹/秉/争/妻/庚/兼；第 4 批）
    "⿱丶⑤": "良",   # 郎/朗 的左旁 良 被 IDS 写成 ⿱丶⑤（第 4 批）
    "⿴儿丨": "川",   # 𫶧（荒/侃 里的川）被 IDS 写成 ⿴儿丨 → 川 I（第 4 批）
    "⿱一自": "百",   # 𦣻 统一近似 百（不管里面几横）→ 夏/戛/奡（第 4 批）
    "⿱丿③": "⿱丿止",  # 延：③=止 → 廴 J + 止 V = JV（第 6 批）
    "⿰③刀": "𠂎",    # 留/贸：③=𠂎（僻表 卯 M）→ 留 MT、贸 MB（第 6 批）
    "⿱𠂉④": "⿱𠂉衣",  # 旅：④ 是衣字底（撇+竖提+撇+捺）→ 方 F + 衣 Y = FY（第 6 批）
    "⿸𠂆④": "⿸𠂆衣",  # 派/哌：𠂢 的 ④ 是衣字底 → 派 UY、哌 KY（第 6 批）
    "⿴𠂊冫": "夕",    # 祭/然 顶上「夕多两点」的形 → 夕 X（祭 XU、然 XH；第 6 批）
    "⿳一④厂": "⿱亚丿",  # 严 = 亚(一④一)+撇（厂 的撇）→ 亚 Y + 撇 P = YP（第 6 批）
    "⿱⿻二丨凵": "⿱土山",  # 击 = 土+山 → TU（第 7 批；须排在 ⿻二丨 之前）
    "⿻二丨": "丰",     # 两横一竖出头 ≈ 丰 F（用户定：丰 上下出头 → 丰 F；半/举/奉/芈 等，第 7 批 / 第 16 批复核）
    "⿱𠃌丨": "卩",    # 节/卫/疖 的 卩 被 IDS 写成 𠃌+丨 → 卩 E（第 7 批）
    "⿱竹𢎨": "⿱竹弟",  # 第 = 竹+弟 → VD（第 7 批；只换 第，不改 弟 自身）
}

# 偏旁表里的「字典行」但不当整块用：不是常用字、不能整认 → 仍按 IDS 往下拆（2026-12-23 定）
# 殳 = 几 J + 又 Y：殷=㐆(Y)+几+又=YY，般=舟(V)+几+又=VY，投=扌(U)+几+又=UY …
# 耒：第 60 批移出基础表，自身仍 丰+八，但作块时按 COMPONENT_EXPAND 取 丰/木，不再整块 L。
# 麻：第 61 批移出基础表，按 IDS 广+林 展开（嘛=口+林 KL），不再整块 M。
NO_BLOCK_RAD = {"殳", "耒", "麻"}

# 第 60 批：移出基础表、作块时按指定两块展开的部件（自身拆法另走 OVERRIDES / IDS）
# 耒：作块开头取 丰、结尾取 木（自身 丰+八）；凫/枭/袅：IDS ④ 占位符丢了鸟，按 鸟+X 展开
COMPONENT_EXPAND = {
    "耒": ["丰", "木"],
    "敖": ["丰", "文"],
    "凫": ["鸟", "几"],
    "枭": ["鸟", "木"],
    "袅": ["鸟", "衣"],
}

# 重码族判断码 / 第二编码（规则卡 R9：发现重码可补第二编码，原码不废、不新增拆解规则）
# 也可写块别名/多音键（R10）之外的补充；生成时自动并入及其反序
EXTRA_CODES = {
    "赢": ["WB"],   # 判断码（亡+贝）
    "嬴": ["WN"],   # 判断码（亡+女）
    "卿": ["MG"],   # 第二编码（子码）= 𠂎(卯 M)+艮 G：与 卯 ME 同码，补 MG 区分；原 ME 保留
    "曳": ["RP"],   # 第二编码：日+撇（有人把那一笔看成撇）= R+P；默认 日+钩 RG（第70批斜钩归钩，见 OVERRIDES）
    "辩": ["XY"],   # 第 53 批判断码：辛 X + 言(讠) Y；默认 辛+辛 XX 保留
    "辫": ["XS"],   # 第 53 批判断码：辛 X + 丝(纟) S；默认 辛+辛 XX 保留
    "辨": ["XD"],   # 第 53 批判断码：辛 X + 刀(刂) D；默认 辛+辛 XX 保留
}

# 算法给不出码的单原子字：按 R5 笔画退路暂定（首笔+尾笔），待补基础表/人工确认
ATOM_FALLBACK = {}  # 2026-12-23：乜/孑/孓 已入基础表，笔画暂定清零

# 已定字的强制码（覆盖算法输出）：只收规则卡/20 字表里已拍板的，或 v0.1 暂定待审的
OVERRIDES = {
    "在": ["YT"],  # 2026-12-23 定：首块（横撇头/右字头）≈ 右 Y + 土 T（IDS 用占位符 ③，算法拆不到）
    "存": ["YZ"],  # 2026-12-23 定：首块（横撇头/右字头）≈ 右 Y + 子 Z
    "曳": ["RG"],  # 2026-12-23 定；2026-12-25 第70批改：曳 本身难拆：默认 日 R+钩 G（斜钩 ㇂ 归钩，原 折 V 的 RV 作废；+第二编码 日+撇 RP，见 EXTRA_CODES）
    "凹": ["KA"],  # 2026-12-23 定：凹 自己定义自己：口 K+凹 A（无笔画退路）
    "凸": ["KT"],  # 2026-12-23 定：凸 自己定义自己：口 K+凸 T（无笔画退路）
    "卬": ["PE"],  # 2026-12-23 定：IDS 左块 ② 占位符拆不到，人眼 撇 P+卩 E；不作块（仰/抑/昂/迎 仍按 卩 E，各家一致）
    "叚": ["VY"],  # 2026-12-23 定：IDS 左块 ⑤ 占位符拆不到，人眼 折 V+又 Y；不作块（假/霞/暇/瑕/遐 仍按 又 Y，各家一致）
    "兼": ["DB"],  # 2026-12-25 第68批（用户定）：两点 丷=点 D + 八 B → DB/BD（旧 草(䒑)+八 CB 作废；当块仍 J）
    "秉": ["QB"],  # 2026-12-23 定（第 4 批）：秉 = 千+八（禾 改 千+八 连带；首 千 Q + 尾 八 B）
    "垂": ["QU"],  # 2026-12-23 定（第 5 批）：千+士 QU（不取 千+横 QH——单笔画尾块重码太多；R11 拼接优先成字）
    "壬": ["QH"],  # 2026-12-23 定（第 5 批）：千+横 QH（壬 没有更像样的成字尾块，R11 例外）
    "乘": ["QB"],  # 2026-12-23 定（第 5 批）：千+八 / 千+北 两拆同码 QB（旧 禾+北 HB 作废）
    "殷": ["PY"],  # 2026-12-23 第32批：㐆（殷左块）近似删去后，同 段 先例首块按起笔撇 P + 尾 又 Y
    "段": ["PY"],  # 2026-12-23 定（第 6 批）：左块 ⑤（𠂤 形）认不出，按起笔撇 P + 尾 又 Y（殳 拆 几+又）
    "噩": ["WK"],  # 2026-12-23 定（第 7 批）：王 贯穿四口 → 王 W + 尾口 K
    "甩": ["YG"],  # 2026-12-23 定（第 7 批）：月 Y + 折（2026-12-24 第59批：竖弯钩 乚→钩 G 改 YG）
    "养": ["DU"],  # 2026-12-23 定（第 16 批）；2026-12-25 第64批：两点 丷 独立成基础块叫「点」D，养=点+竖 DU/UD（用户定：最后一笔是竖；尾块避单笔画例外）
    "聿": ["ZF"],  # 2026-12-23 第35批：聿 入偏僻基本块；自身拆 左(彐)+丰 ZF（不按折+竖）
    "耒": ["FB"],  # 2026-12-24 第60批：移出基础表；自身仍 丰+八 FB（作块时按 COMPONENT_EXPAND 开头丰/结尾木）
    "敖": ["FW"],  # 2026-12-24 第60批：移出基础表；自身 丰+文 FW（作块时开头丰/结尾文，见 COMPONENT_EXPAND）
    "凫": ["NJ"],  # 2026-12-24 第60批：移出基础表；自身 鸟+几（IDS ④ 丢鸟，人工补）
    "枭": ["NM"],  # 2026-12-24 第60批：移出基础表；自身 鸟+木（IDS ④ 丢鸟，人工补）
    "袅": ["NY"],  # 2026-12-24 第60批：移出基础表；自身 鸟+衣（IDS ④ 丢鸟，人工补）
    # 2026-12-25 第63批（用户定）：偏僻表 7 字「只改自身两码、作块键不变」——偏僻表命中原先整字单码，这里用 OVERRIDES 给自身两块
    "廿": ["CH"],  # 草+横（作块仍 廿 N）
    "丏": ["GU"],  # 丐+竖（作块仍 丐 G）
    "卅": ["IH"],  # 川+横（作块仍 草 C）
    "丞": ["UH"],  # 水+横（作块仍 丞 I）
    "佥": ["RH"],  # 人+横（作块仍 佥 Q）
    "禺": ["TN"],  # 田+内(禸≈内)（作块仍 禺 Y）
    # 2026-12-25 第68批（用户定）：原基础表 10 条未用行移出（不再当块）；非单码的 4 字自身两码挪到这里，孑/孓 同时改拆法
    "毌": ["MU"],  # 母+竖（原表行：母 M+竖 U）
    "年": ["RU"],  # 人(𠂉)+竖（原表行：人 R+竖 U）
    "孑": ["LH"],  # 孑 同 子：了+横 LH/HL（原 折+提(撇) VP 作废；第65批起不作块）
    "孓": ["LN"],  # 了+捺 LN/NL（原 折+点 VD 作废；不作块）
    # 2026-12-25 第69批（#38 单码字整改，用户定）：亏 表外（不在基础表），IDS ⿱一丂 会拆成 一+折 HV，人眼是 二+竖折折钩 → 二 E + 折 V
    "亏": ["EV"],
}

# 单笔画块（尾块修剪用）：多块取首+尾时，尾块若是单笔画、且前面还有成字/偏旁块，则尾块改取最近的那个块
# 2026-12-23 第 17 批（用户定：末尾尽量避免单笔画，倒数第二块能成字就按成字走）
STROKE_BLOCK = set("一丨丿丶乛乙亅乚㇏㇀⺄𠃍㇇𠃊𠄌𠃋𡿨㇅𠃌㇈ㄣ𠄎")


def trim_stroke_tail(blocks):
    """首尾都避单笔画（第 17 批尾块规则 + 第 19 批首块同规）：多块(≥3)收口时，首/尾块若是单笔画→改取最近的非单笔画块；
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
    "曳": "已定（2026-12-23；2026-12-25 第70批改）：认识的常用字、本身难拆——默认 日+钩 `RG`（斜钩归钩），第二编码 日+撇 `RP`",
    "凹": "已定（2026-12-23）：自己定义自己——口+凹 `KA`/`AK`（旧笔画 `UH` 作废）",
    "凸": "已定（2026-12-23）：自己定义自己——口+凸 `KT`/`TK`（旧 单码 `T` 作废）",
    "卬": "已定（2026-12-23）：左块 ② 占位符拆不到，人眼 撇 `P`+卩 `E`（各家 鹤形/墨奇 `pe`）；不作块，仰/抑/昂/迎 仍按 卩 `E`",
    "叚": "已定（2026-12-23）：左块 ⑤ 占位符拆不到，人眼 折 `V`+又 `Y`（各家 鹤形 `vy`/首右 `vv`）；不作块，假/霞/暇/瑕/遐 仍按 又 `Y`",
    "兼": "已定（2026-12-25 第68批，用户定）：两点 丷=点 `D` + 八 `B` `DB`/`BD`（第 64 批 丷 独立成块叫「点」D；旧 草(䒑)+八 `CB` 作废；兼 当块仍 `J`）",
    "秉": "已定（2026-12-23 第 4 批）：千+八 `QB`/`BQ`（第一眼 千+八；旧 `HH` 禾+一 作废）",
    "垂": "已定（2026-12-23 第 5 批）：千+士 `QU`/`UQ`（R11 拼接优先成字：不取 千+横 `QH`，横作尾块重码太多；旧 `PH` 作废）",
    "壬": "已定（2026-12-23 第 5 批）：千+横 `QH`/`HQ`（千 打头；尾无成字可落，只剩横；旧 `PU` 撇+士 作废）",
    "乘": "已定（2026-12-23 第 5 批）：千+八 / 千+北 两拆同码 `QB`/`BQ`（旧 禾+北 `HB` 作废）",
    "段": "已定（2026-12-23 第 6 批）：左块 ⑤（𠂤 形）认不出，按起笔撇 `P` + 尾 又 `Y` `PY`/`YP`（旧 `JY` 作废——首块抓了右半的 几，跳过左半）",
    "殷": "已定（2026-12-23 第32批）：㐆 近似删去，同 段 先例：首块起笔撇 P + 尾 又 Y `PY`/`YP`（旧 㐆+又 YY 废）",
    "噩": "已定（2026-12-23 第 7 批）：王 贯穿四口 → 王 `W` + 尾口 `K` `WK`/`KW`（旧 `GH` 干+横 作废；各家 `wk`）",
    "甩": "已定（2026-12-23 第 7 批；2026-12-24 第59批改）：月 `Y` + 钩 `G`（竖弯钩）`YG`/`GY`（旧 `YV` 作废）",
    "养": "已定（2026-12-23 第 16 批；2026-12-25 第64批改）：两点 丷=点 `D` + 竖 `U` `DU`/`UD`（用户定：养 最后一笔是竖；第 17 批尾块避单笔画规则例外，不取 夫）",
    "聿": "已定（2026-12-23 第35批）：偏僻基本块 Y；自身拆 左(彐)+丰 `ZF`/`FZ`（不拆 折+竖）",
    "耒": "已定（2026-12-24 第60批）：移出基础表；自身仍 丰+八 `FB`/`BF`；作块开头取丰、结尾取木（见 COMPONENT_EXPAND）",
    "敖": "已定（2026-12-24 第60批）：移出基础表；自身 丰+文 `FW`/`WF`；作块开头取丰、结尾取文（见 COMPONENT_EXPAND）",
    "凫": "已定（2026-12-24 第60批）：移出基础表；拆 鸟+几 `NJ`/`JN`（IDS ④ 占位符丢了鸟）",
    "枭": "已定（2026-12-24 第60批）：移出基础表；拆 鸟+木 `NM`/`MN`（IDS ④ 占位符丢了鸟）",
    "袅": "已定（2026-12-24 第60批）：移出基础表；拆 鸟+衣 `NY`/`YN`（IDS ④ 占位符丢了鸟）",
    "廿": "已定（2026-12-25 第63批，用户定）：偏僻块作块仍 廿 `N`；自身改 草+横 `CH`/`HC`（旧 自身单码 `N` 废）",
    "丏": "已定（2026-12-25 第63批，用户定）：偏僻块作块仍 丐 `G`；自身改 丐+竖 `GU`/`UG`（旧 自身单码 `G` 废）",
    "卅": "已定（2026-12-25 第63批，用户定）：偏僻块作块仍 草 `C`；自身改 川+横 `IH`/`HI`（旧 自身单码 `C` 废）",
    "丞": "已定（2026-12-25 第63批，用户定）：偏僻块作块仍 丞 `I`；自身改 水+横 `UH`/`HU`（旧 自身单码 `I` 废）",
    "佥": "已定（2026-12-25 第63批，用户定）：偏僻块作块仍 佥 `Q`；自身改 人+横 `RH`/`HR`（旧 自身单码 `Q` 废）",
    "禺": "已定（2026-12-25 第63批，用户定）：偏僻块作块仍 禺 `Y`；自身改 田+内 `TN`/`NT`（旧 自身单码 `Y` 废）",
    "毌": "已定（2026-12-25 第68批）：原基础表未用行移出（不再当块）；自身仍 母 `M` + 竖 `U` `MU`/`UM`",
    "年": "已定（2026-12-25 第68批）：原基础表未用行移出（不再当块）；自身仍 人(𠂉) `R` + 竖 `U` `RU`/`UR`",
    "孑": "已定（2026-12-25 第68批，用户定）：孑 同 子 = 了 `L` + 横 `H` `LH`/`HL`（旧 折+提 `VP` 作废）；第65批起不作块",
    "孓": "已定（2026-12-25 第68批，用户定）：孓 = 了 `L` + 捺 `N` `LN`/`NL`（旧 折+点 `VD` 作废）；第65批起不作块",
    "亏": "已定（2026-12-25 第69批，#38 单码字整改，用户定）：二 `E` + 竖折折钩(折 `V`) `EV`/`VE`（不在基础表；IDS 一+丂 会拆成 一+折 `HV`，人眼是 二+丂）",
}

# 候选部件建议（只写进争议清单，生成器不启用）
CANDIDATE_SUGGEST = {
    "コ": "CHISE 占位符（非字，例 争/妻/秉/庚/兼/鹿/尹）；未处理字仍忽略（兜 按 白+儿 BE）",
    "②": "CHISE 占位符（笔画/残件，非字）；已按字用 IDS_SUBTREE 处理一部分（祭→XU），未覆盖的字仍忽略",
    "③": "CHISE 占位符（笔画/残件，非字）；已按字用 IDS_SUBTREE 处理（延→JV、留→MT、贸→MB），未覆盖的字仍忽略（卸 的 ③ 在 𦈢 内、按 𠂉+卩 RE）",
    "④": "CHISE 占位符（笔画/残件，非字）；已按字用 IDS_SUBTREE 处理（旅→FY、派→UY、严→YP），未覆盖的字仍忽略",
    "⑤": "CHISE 占位符（笔画/残件，非字）；已按字用 override 处理（段→PY），未覆盖的字仍忽略（假/暇/霞 按 叚≈又、爵 取 寸）",
    "⑥": "CHISE 占位符（笔画/残件，非字）；忽略",
    "⑦": "CHISE 占位符（笔画/残件，非字）；忽略",
    "⑧": "CHISE 占位符（笔画/残件，非字）；忽略",
    "㇉": "笔画占位符（竖折折钩）→ 2026-12-23 起归折 `V`（不再忽略）",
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


def load_tables():
    base_rows = read_tsv(BASE_TSV)
    rad_rows = read_tsv(RAD_TSV)
    pp_rows = read_tsv(PP_TSV)

    base_keys = {}
    base_self = {}
    base_notes = {}
    for r in base_rows:
        ch = r["基础字"]
        keys = [r["块键"]]
        for k in MULTI_BLOCK_KEYS.get(ch, []):
            if k not in keys:
                keys.append(k)
        base_keys[ch] = keys
        note = r.get("备注") or ""
        base_notes[ch] = note
        primary = r["自身两码"]
        rev = r["自身反序"]
        codes = [primary]
        if rev and rev != "—" and rev not in codes:
            codes.append(rev)
        # 备注里的混搭/别名码（如 JE（首选）、XE）
        m = re.search(r"（首选）、([A-Z、]+)", note)
        if m:
            for extra in m.group(1).split("、"):
                extra = extra.strip()
                if not extra:
                    continue
                for c in (extra, extra[::-1] if len(extra) == 2 else None):
                    if c and c not in codes:
                        codes.append(c)
        base_self[ch] = codes

    rad_keys = collections.defaultdict(list)
    for r in rad_rows:
        c, k = r["偏旁"], r["小鹤键"]
        if k not in rad_keys[c]:
            rad_keys[c].append(k)

    pp_keys = collections.defaultdict(list)
    for r in pp_rows:
        c, k = r["部件"], r["小鹤键"]
        if k not in pp_keys[c]:
            pp_keys[c].append(k)

    return base_keys, base_self, base_notes, rad_keys, pp_keys


def load_bihua():
    """笔画字表：返回 (bihua_codes[字]=[码...], bihua_rows[字]=row)。
    笔画字＝拆自身能拆出的只有笔画、拆不出字的字；辅助码=第一笔+第二笔笔画码（单笔字一位），
    两位码并收反序行。不影响它作为基础块被别人拆。"""
    bihua_codes, bihua_rows = {}, {}
    if not BIHUA_TSV.exists():
        return bihua_codes, bihua_rows
    for r in read_tsv(BIHUA_TSV):
        c = r["笔画码"]
        codes = [c]
        if len(c) == 2 and c[::-1] != c:
            codes.append(c[::-1])
        bihua_codes[r["字"]] = codes
        bihua_rows[r["字"]] = r
    return bihua_codes, bihua_rows


# ---------------------------------------------------------------- IDS 处理

OPS2 = set("⿰⿱⿴⿵⿶⿷⿸⿹⿺⿻")
OPS3 = set("⿲⿳")


def parse_ids(form):
    """IDS 前缀式 → 嵌套列表（只拆到顶层操作符；标注 [GK] 去掉；子树归一先替换）"""
    form = re.sub(r"\[[^\]]*\]", "", form)
    for k, v in IDS_SUBTREE.items():
        form = form.replace(k, v)
    pos = 0

    def rec(i):
        ch = form[i]
        if ch in OPS2:
            a, j = rec(i + 1)
            b, k = rec(j)
            return [a, b], k
        if ch in OPS3:
            a, j = rec(i + 1)
            b, k = rec(j)
            c, m = rec(k)
            return [a, b, c], m
        return ch, i + 1

    try:
        tree, end = rec(0)
        if end != len(form):
            return None
        return tree
    except (IndexError, RecursionError):
        return None


def flatten(tree):
    out = []
    for x in tree:
        if isinstance(x, list):
            out += flatten(x)
        else:
            out.append(x)
    return out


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


class Coder:
    def __init__(self, forms, base_keys, rad_keys, pp_keys, lv1, no_block_common=None):
        self.forms = forms
        self.base_keys = base_keys
        self.rad_keys = rad_keys
        self.pp_keys = pp_keys
        self.lv1 = lv1
        self.no_block_common = no_block_common or set()
        self._py = {}

    def py_key(self, ch):
        if ch not in self._py:
            from pypinyin import lazy_pinyin, Style
            ini = lazy_pinyin(ch, style=Style.INITIALS, strict=False)[0].lower()
            if ini in ZH_INITIAL:
                key = ZH_INITIAL[ini]
            else:
                # 零声母（a/o/e 开头）：取拼音首字母当块键（er→E、ai/an/ao/ang→A、e/en/eng→E、o/ou→O）
                key = (ini[0] if ini else lazy_pinyin(ch)[0][0]).upper()
            self._py[ch] = key
        return self._py[ch]

    def resolve(self, comp, depth, unknown, trail):
        """把一个 IDS 组件解析成 0..n 个可认块 [(char, keys, kind)]"""
        comp = IDS_ALIAS.get(comp, comp)
        if comp in COMPONENT_EXPAND:
            out = []
            for x in COMPONENT_EXPAND[comp]:
                out += self.resolve(x, depth + 1, unknown, trail + comp)
            return out
        if comp in self.base_keys:
            return [(comp, self.base_keys[comp], "base")]
        if comp in self.rad_keys and comp not in NO_BLOCK_RAD:
            return [(comp, self.rad_keys[comp], "rad")]
        if comp in self.pp_keys:
            return [(comp, self.pp_keys[comp], "pp")]
        if comp in self.lv1 and comp not in self.no_block_common:
            k = self.py_key(comp)
            if k != "?":
                return [(comp, [k], "common")]
        form = self.forms.get(comp)
        if form and depth < MAX_DEPTH and form != comp:
            tree = parse_ids(form)
            if tree is not None:
                out = []
                for x in flatten(tree):
                    out += self.resolve(x, depth + 1, unknown, trail + comp)
                if out:
                    return out
        unknown.add(comp)
        return []

    def analyse(self, ch):
        """返回 (blocks, unknowns, status)。blocks 按默认顺序（左→右/上→下/外→内）。"""
        # 字本身就在偏僻部件表里（乂/丏 等）：按表键直接整字单码，不再按笔画拆
        if ch in self.pp_keys:
            return [(ch, self.pp_keys[ch], "pp")], set(), "ok"
        base_form = self.forms.get(ch)
        if not base_form:
            return None, set(), "无IDS"
        tree = parse_ids(base_form)
        if tree is None:
            return None, set(), "IDS解析失败"
        unknown = set()
        blocks = []
        for x in flatten(tree):
            blocks += self.resolve(x, 0, unknown, ch)
        if not blocks:
            return None, unknown, "无可用块"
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


# ---------------------------------------------------------------- 拆解提示（Rime 超级注释）

# 人工覆盖字的显示拆解（第三列：第一眼名称字）
OVERRIDE_DISP = {
    "在": "右土",
    "存": "右子",
    "曳": "日钩",
    "凹": "口凹",
    "凸": "口凸",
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
}

# 人工覆盖字第 1 列的组件原字形（对照 OVERRIDE_DISP；非 BMP 字形由 safe_glyph 留空格）
OVERRIDE_GLYPH = {
    "在": "𠂇土",
    "存": "𠂇子",
    "曳": "日㇂",
    "凹": "口凹",
    "凸": "口凸",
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
}

STROKE_GLYPH = {"横": "一", "竖": "丨", "撇": "丿", "点": "丶", "捺": "㇏", "折": "乛", "钩": "乚", "乙": "乙", "提": "㇀"}


def build_hints(order, table, blocks_map, source):
    """生成 码表/富贵码-拆解提示.txt：字<TAB>组件 键位 咱们的汉字（三列；纯富贵码自己的数据，不引用别的方案）。

    - 第 1 列 组件：拆出来的字块原字形（扌/龰/⺍/亻/⺈ 等）；字形显示不了（扩展区等）留空格，不拿近似字顶替。
    - 第 2 列 键位：富贵码两码（首选码）。
    - 第 3 列 咱们的汉字：富贵码对应的正经名称字（扌→手、龰→足、⺍→点、亻→人、丷→点…），不显示变体组件。
    """
    rad_name, pp_name = {}, {}
    for r in read_tsv(RAD_TSV):
        c = r["偏旁"]
        if r.get("首选") == "是":
            rad_name[c] = r["名称"]
    for r in read_tsv(RAD_TSV):
        rad_name.setdefault(r["偏旁"], r["名称"])
    for r in read_tsv(PP_TSV):
        pp_name[r["部件"]] = r["名称"]
    base_rows = {r["基础字"]: r for r in read_tsv(BASE_TSV)}
    base_set = set(base_rows)
    name_set = set(rad_name.values()) | set(pp_name.values()) | base_set

    hint_pinyin = {}
    if PINYIN_TSV.exists():
        for line in PINYIN_TSV.read_text(encoding="utf-8").splitlines()[1:]:
            if not line.strip():
                continue
            parts = line.split("\t")
            if len(parts) >= 2 and parts[0].strip() and parts[1].strip():
                hint_pinyin[parts[0].strip()] = parts[1].strip()

    def hint_name(name):
        """给生僻块名拼上带调拼音（紧跟块名，无空格）；读音来自 tools/data/生僻字标音.tsv。"""
        return name + hint_pinyin.get(name, "")

    def disp_block(c):
        # 基础表与偏旁表冲突的三字（已/巳/士）：第三列按基础表名称（R7）
        if c in ("已", "巳", "士"):
            return c
        return hint_name(rad_name.get(c) or pp_name.get(c) or c)

    def safe_glyph(g):
        """组件原字形：非 BMP（扩展区）字形通常显示不了 → 留一个空格占位，不取近似。"""
        if not g:
            return " "
        return "".join(ch if ord(ch) <= 0xFFFF else " " for ch in g)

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
            elif a in rad_name or a in pp_name or a in base_set:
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
            return rad_name.get(tok) or pp_name.get(tok) or "点"
        if tok[0] in ("勾", "钩"):      # 钩(乚)：先于「含钩的复合折」判
            return "钩"
        if tok.startswith(("竖钩", "斜钩", "竖弯钩")):   # 第70批：竖钩 亅、斜钩 ㇂、竖弯钩 乚 都归钩 G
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
            if cand in base_set:
                return hint_name(cand)
            if cand in rad_name or cand in pp_name:
                return hint_name(rad_name.get(cand) or pp_name.get(cand))
        if head in name_set:
            return hint_name(head)
        return hint_name(head[:1])

    def split_toks(d):
        d = re.sub(r"（另收[^）]*）", "", d)
        d = re.sub(r"（[^）]*[+＋][^）]*）", "", d)
        return [t.strip() for t in re.split(r"[+＋、]", d) if t.strip()]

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

    lines = [
        "# 富贵码 · 拆解提示（供 Rime 超级注释 / super_replacer 的 chaifen 规则使用）",
        "# 格式：字<TAB>组件 键位 咱们的汉字（三列，空格分开；键位=首选码）",
        "# 第 1 列 组件：拆出来的两块原字形（扌/龰/⺍/亻/⺈…；显示不了的扩展区字形留空格）；第 2 列 键位：富贵码两码；第 3 列 咱们的汉字：富贵码对应的正经名称字（扌→手、龰→足、⺍→点、亻→人、丷→点；笔画显示 横/竖/撇/点/捺/折/钩）；生僻块在块名后紧贴带声调拼音（如 佥qiān、隹zhuī），中间无空格",
    ]
    one_lines = [
        "# 富贵码 · 拆解提示（Rime super_replacer 用；只保留第三列：咱们的汉字名称）",
        "# 格式：字<TAB>名称字（如 打→手丁、是→日足；生僻块后紧贴带调拼音，如 剑→佥qiān刀）；三列完整版见 tools/chaifen/富贵码-拆解提示-三列.txt",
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
            # 笔画字：拆解提示第一列（组件）与第三列（名称）都显示字本身
            raw = disp = ch
        elif src == "base":
            row = base_rows[ch]
            disp = base_disp(row["自身拆法"])
            raw = base_glyph(row["自身拆法"])
        elif ch in blocks_map:
            bl = blocks_map[ch]
            raw = safe_glyph(bl[0][0]) + (safe_glyph(bl[-1][0]) if len(bl) > 1 else "")
            disp = disp_block(bl[0][0]) + (disp_block(bl[-1][0]) if len(bl) > 1 else "")
        else:
            raw = disp = ch
        lines.append(f"{ch}\t{raw} {code} {disp}")
        one_lines.append(f"{ch}\t{disp if disp.strip() else ' '}")
        n += 1
    OUT_HINTS_FULL.parent.mkdir(parents=True, exist_ok=True)
    OUT_HINTS_FULL.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_HINTS_1COL.write_text("\n".join(one_lines) + "\n", encoding="utf-8")
    return n


# ---------------------------------------------------------------- 生成


def main():
    order, level = load_8105()
    forms = load_ids()
    base_keys, base_self, base_notes, rad_keys, pp_keys = load_tables()
    bihua_codes, bihua_rows = load_bihua()
    lv1 = {c for c in order if level[c] == 1}
    coder = Coder(forms, base_keys, rad_keys, pp_keys, lv1, load_no_block_common())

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
        errs.append("无码字（待补基础表/偏僻表）：" + "、".join(f"{c}（等级 {level[c]}）" for c in missing))

    # ---------------- 写码表
    OUT_DIR.mkdir(exist_ok=True)
    lines = [
        "# name: 富贵码 v0.1",
        "# 字表: 通用规范汉字表 8105（一级 3500 / 二级 3000 / 三级 1605）",
        "# 规则: 两码制（首+尾；笔画字取第一笔+第二笔笔画码，单笔字一位），两码并收反序行；别名/多音自由混搭",
        "# 生成: tools/build_codes.py（勿手改；改表/规则后重跑）",
        "# 拆字底稿: cjkvi-ids / CHISE IDS（GPLv2，仅作初稿底稿；分发前核许可）",
        "# 格式: 字=码；一字多行按优先级：首尾 → 反序 → 判断码/别名",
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

    # 20 字核对
    official = [
        ("朝", "UY"), ("首", "DZ"), ("禾", "QB"), ("木", "UB"), ("女", "VP"),
        ("王", "HT"), ("十", "HU"), ("土", "UH"), ("干", "HU"), ("鹤", "GN"),
        ("国", "KY"), ("好", "NZ"), ("和", "HK"), ("微", "RW"), ("赢", "WF"),
        ("嬴", "WF"), ("思", "TX"), ("杏", "MK"), ("如", "NK"), ("我", "UG"),
        ("面", "IK"),
    ]
    ok20 = sum(1 for ch, exp in official if table.get(ch, [""])[0] == exp)

    # ---------------- 写争议字清单
    rep = []
    rep.append("# 争议字清单 · v0.1（自动生成，待人过目）\n")
    rep.append("> 本文件由 `tools/build_codes.py` 自动写出，每次重跑覆盖；**不要手改**——裁决后写回规则卡/三张表或脚本顶部的人工配置，再重跑。\n")
    rep.append("## 1. 总览\n")
    rep.append(f"- 目标字表：通用规范汉字表 **8105** 字（一级 3500 / 二级 3000 / 三级 1605）")
    rep.append(f"- 有码字数：**{n_covered} / {n_total}**（一级 {by_level[1][0]}/{by_level[1][1]}，二级 {by_level[2][0]}/{by_level[2][1]}，三级 {by_level[3][0]}/{by_level[3][1]}）")
    rep.append(f"- 码表行数：**{total_rows}** 行（`字=码`）；每字码数 {min(code_counts)}～{max(code_counts)}，平均 {total_rows / max(1, len(code_counts)):.2f}")
    rep.append(f"- 首码长度：单字母码 **{len(single_codes)}** 字（一级 {len(single_lv1)}、二级 {len(single_codes) - len(single_lv1) - sum(1 for ch in single_codes if level[ch] == 3)}、三级 {sum(1 for ch in single_codes if level[ch] == 3)}）")
    rep.append(f"- 生成来源：笔画字 {src_cnt.get('bihua', 0)}、基础表直用 {src_cnt.get('base', 0)}、IDS 算法 {src_cnt.get('ids', 0)}、人工覆盖 {src_cnt.get('override', 0)}、独体字笔画暂定 {src_cnt.get('atom', 0)}、偏僻表单码 {src_cnt.get('pp', 0)}")
    rep.append(f"- 与 20 个已定字核对：**{ok20} / 21** 首码一致（含 王 的并行码 `GH`、赢/嬴 判断码另收）\n")

    if errs:
        rep.append("### ⚠ 校验异常\n")
        for e in errs:
            rep.append(f"- {e}")
        rep.append("")

    rep.append("## 2. 与已经拍板的 20 字核对\n")
    rep.append("| 字 | 已定首选码 | 生成首码 | 生成全部码 | 结论 |")
    rep.append("|---|---|---|---|---|")
    for ch, exp in official:
        codes = table.get(ch, [])
        first = codes[0] if codes else "—"
        rep.append(f"| {ch} | `{exp}` | `{first}` | {' '.join('`' + c + '`' for c in codes) or '—'} | {'✅' if first == exp else '❌'} |")
    rep.append("")

    rep.append("## 3. 单字母码（笔画字里的单笔字：一、乙）\n")
    rep.append("口径见 `docs/08-笔画字/`：笔画字的辅助码=第一笔+第二笔笔画码（七类，见规则卡 §6），单笔字只有第一笔一位；这里列首码为单字母的笔画字（一级 3500 之内者）；\n")
    rep.append("`" + " ".join(f"{ch}:{table[ch][0]}" for ch in single_lv1) + "`\n")

    rep.append("## 4. 未识别部件（算法跳过/忽略的块）Top 30\n")
    rep.append("出现次数 = 受影响的 8105 字头数（含嵌套展开）；一级列 = 一级字里受影响的字数。\n")
    rep.append("| 部件 | 影响字数 | 一级字 | 例字（一级） | 生成器处理 / 建议 |")
    rep.append("|---|---|---|---|---|")
    for comp, chs in sorted(unknown_chars.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:30]:
        ex = "".join(sorted(unknown_level1.get(comp, []))[:12]) or "".join(sorted(chs)[:12])
        if comp in IDS_ALIAS:
            how = f"归一为 `{IDS_ALIAS[comp]}`（同形异写）"
        else:
            how = CANDIDATE_SUGGEST.get(comp, "未识别（跳过）；待定名/近似或补表")
        rep.append(f"| {comp} | {len(chs)} | {len(unknown_level1.get(comp, []))} | {ex} | {how} |")
    rep.append("")

    rep.append("## 5. 生成器的结构假设（IDS 同形归一）\n")
    rep.append("- 只归一“同一个部件的不同写法”，不是新增设计裁决：")
    rep.append("  - `丷`（两点）、`⺍`（三点）已独立为基础块，都叫「点」→ `D`（第 64 批用户定；不再按 八 `B` / 学 `X` 近似）：半 = 丷 + 丰 `DF`、首 = 丷 + 自 `DZ`、兴 = ⺍ + 八 `DB`；`𦍌` 不像羊、不近似成羊（子树拆 `丷+王`）：盖 = 丷 + 皿 `DM`、美 = 丷 + 大 `DD`")
    rep.append("  - `囬` → 囗（`K`）：面 = 厂 + 口 的先例（尾只认口）")
    rep.append("  - `𠦝` → 龺（`U`）：朝 左旁的写法，龺→十 `U`")
    rep.append("  - `㐅` → 乂（`I`）：乂 的异写（偏僻表：乂 只按「叉」I）")
    rep.append("  - `𧘇` → 衣（`Y`）：衣字底")
    rep.append("  - 子树 `⿰𠄌⿺乀丿` → 衣（`Y`）：IDS 里拆散的衣字底（丧/展/畏），第一眼就是一整个衣")
    rep.append("- 其余未识别部件**不硬凑**：跳过，只用认得出的块定首尾（规则卡 R6）。")
    rep.append("- `阝` 已补进偏旁命名表（补充项：耳 `E`），不再靠别名。\n")

    rep.append("## 6. 无码字与人工暂定\n")
    if unresolved:
        rep.append("- 以下字 IDS 拆不出任何可用块，v0.1 **暂无码**（待补基础表或偏僻表）：")
        for ch, status, form in unresolved:
            if ch not in table:
                rep.append(f"  - {ch}（{status}）{('IDS: ' + form) if form else ''}（等级 {level[ch]}）")
    atom_used = [ch for ch in order if source.get(ch) == "atom"]
    if atom_used:
        rep.append("- 独体字笔画暂定（R5 首笔+尾笔，算法无拆解；待补基础表后改为正式条目）：")
        for ch in atom_used:
            rep.append(f"  - {ch} = `{table[ch][0]}`（等级 {level[ch]}）")
    for ch in OVERRIDES:
        rep.append(f"- 人工覆盖：{ch} = `{OVERRIDES[ch][0]}`（{OVERRIDE_NOTES.get(ch, '')}）")
    pp_used = [ch for ch in order if source.get(ch) == "pp"]
    if pp_used:
        rep.append("- 偏僻表单码（该字本身就在偏僻部件表，按表键整字单码）：" + "、".join(f"{ch}=`{table[ch][0]}`" for ch in pp_used) + "。")
    rep.append("- 判断码 / 第二编码：`赢` + `WB`/`BW`、`嬴` + `WN`/`NW`；`卿` 默认 `ME`/`EM` + 第二编码 `MG`/`GM`（艮 `G`，与 卯 `ME` 重码时区分；原码保留）；`曳` 默认 `RG`/`GR`（日+钩，第70批斜钩归钩） + 第二编码 `RP`/`PR`（日+撇）；`辩`/`辫`/`辨` 默认 `XX` + 判断码 `XY`/`YX`（言）、`XS`/`SX`（丝）、`XD`/`DX`（刀）。")
    rep.append("- 字典行不作块：`殳` 非常用字，偏旁表有字典行但生成器不整取，按 `几`+`又` 拆（殷=`YY`、般=`VY`、投=`UY`…）。")
    rep.append("- 多音块键已两收：`曾`（`C`/`Z`）、`重`（`V`/`I`）、`乐`（`L`/`Y`）；其余多音块/多音字待按 R10 逐个确认（长 按第 65 批只留 cháng→I）。\n")

    OUT_REPORT.write_text("\n".join(rep) + "\n", encoding="utf-8")

    # ---------------- 控制台摘要
    print(f"字表 {n_total}，有码 {n_covered}；码表行 {total_rows}")
    print(f"来源 {dict(src_cnt)}")
    print(f"20 字核对 {ok20}/21")
    if errs:
        print("校验异常：", errs[:10])
    n_hints = build_hints(order, table, blocks_map, source)
    print("已写出：", OUT_TABLE.relative_to(ROOT), OUT_REPORT.relative_to(ROOT),
          OUT_HINTS_FULL.relative_to(ROOT), OUT_HINTS_1COL.relative_to(ROOT), f"（{n_hints} 条提示）")


if __name__ == "__main__":
    main()
