# -*- coding: utf-8 -*-
"""富贵码 · 字块维护公共库（只做读写与基础校验，不含业务裁决）

所有脚本共用这里的路径、TSV 读写（保留原换行符与字段顺序）、原子写入、哈希工具。
"""
from __future__ import annotations

import hashlib
import os
import re
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "tools" / "data"
CHAIFEN_DIR = ROOT / "tools" / "chaifen"
REPORTS_DIR = ROOT / "tools" / "reports"
CHANGES_DIR = ROOT / "tools" / "changes"

BASE_TSV = ROOT / "docs" / "07-基础拆解字" / "基础拆解字表.tsv"
RAD_TSV = ROOT / "docs" / "06-偏旁命名" / "偏旁命名表.tsv"
PP_TSV = ROOT / "docs" / "06-偏旁命名" / "偏僻部件表.tsv"
BIHUA_TSV = ROOT / "docs" / "08-笔画字" / "笔画字表.tsv"
DATA_8105 = DATA / "8105.tsv"
NO_BLOCK_COMMON_TXT = DATA / "常见整取排除.txt"
PINYIN_TSV = DATA / "生僻字标音.tsv"

CODE_TABLE = ROOT / "码表" / "富贵码-v0.1.txt"
DISPUTE_MD = ROOT / "码表" / "争议字清单-v0.1.md"
HINTS_FULL = CHAIFEN_DIR / "富贵码-拆解提示-三列.txt"
HINTS_1COL = CHAIFEN_DIR / "富贵码-拆解提示-一列.txt"

# 名称＝当块名称（近似名/别名）；空＝与基础字相同。基础表字移表不改当块名称（第79批）
BASE_COLS = ["基础字", "全拼", "块键", "名称", "类别", "自身拆法", "自身两码", "自身反序", "状态", "备注"]
RAD_COLS = ["偏旁", "名称", "全拼", "小鹤键", "首选", "类别", "规范主部首", "状态", "备注"]
PP_COLS = ["部件", "名称", "全拼", "小鹤键", "方式", "依据（像什么）", "例字", "状态", "备注"]
BIHUA_COLS = ["字", "等级", "第一笔", "第二笔", "笔画码", "拆法", "状态", "备注"]

# 笔画名（笔画字表「第一笔/第二笔/拆法」列用）→ 七类笔画码（规则卡 §6）。
# 竖 U 收 竖、竖提；钩 G 收 乚（竖弯钩）、亅（竖钩）、㇂（斜钩）、㇃（卧钩）；撇 P 含 提；其余带折/弯/钩的复合笔画归折 V。
STROKE_CLASS = {
    "横": "H",
    "竖": "U", "竖提": "U",
    "撇": "P", "提": "P",
    "捺": "N",
    "点": "D",
    "竖钩": "G", "竖弯钩": "G", "斜钩": "G", "卧钩": "G",
    "横折": "V", "横折钩": "V", "横撇": "V", "横钩": "V", "横撇/横钩": "V",
    "撇折": "V", "撇点": "V", "竖弯": "V",
    "竖折折钩": "V", "横折弯钩": "V", "横斜钩": "V",
    "横折折撇": "V", "横折折折钩": "V", "横折折折钩/横撇弯钩": "V",
    "竖折": "V", "竖折撇": "V", "竖折撇/竖折折": "V",
}

CODE_RE = re.compile(r"^[A-Z]{1,2}$")
KEY_RE = re.compile(r"^[A-Z]$")


def rime_dir() -> Path:
    env = os.environ.get("RIME_DIR")
    if env:
        return Path(env).expanduser()
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "Rime"
    return Path.home() / "Library" / "Rime"


def rime_chaifen() -> Path:
    return rime_dir() / "lua" / "data" / "chaifen.txt"


def sha256_path(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def detect_newline(path: Path) -> str:
    data = path.read_bytes()
    return "\r\n" if b"\r\n" in data else "\n"


def read_tsv(path: Path):
    """读 TSV，返回 (表头, 行字典列表)。表头/列数不符直接抛错，避免带病继续。"""
    with open(path, "r", encoding="utf-8", newline="") as f:
        raw_lines = f.read().splitlines()
    if not raw_lines:
        raise ValueError(f"{path} 是空文件")
    header = raw_lines[0].split("\t")
    rows = []
    for lineno, line in enumerate(raw_lines[1:], 2):
        if line == "":
            raise ValueError(f"{path}:{lineno} 空行（TSV 不允许空行）")
        fields = line.split("\t")
        if len(fields) != len(header):
            raise ValueError(
                f"{path}:{lineno} 列数 {len(fields)} != 表头 {len(header)}：{line!r}"
            )
        rows.append(dict(zip(header, fields)))
    return header, rows


def format_tsv(header, rows, newline: str = "\r\n") -> str:
    lines = ["\t".join(header)]
    for row in rows:
        vals = []
        for col in header:
            v = str(row.get(col, ""))
            if "\t" in v or "\n" in v or "\r" in v:
                raise ValueError(f"字段 {col!r} 含制表符/换行：{v!r}")
            vals.append(v)
        lines.append("\t".join(vals))
    return newline.join(lines) + newline


def atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def atomic_write_text(path: Path, text: str) -> None:
    atomic_write_bytes(path, text.encode("utf-8"))


def write_tsv_atomic(path: Path, header, rows, newline: str | None = None) -> None:
    if newline is None:
        newline = detect_newline(path) if path.exists() else "\n"
    atomic_write_text(path, format_tsv(header, rows, newline))


def load_8105_order():
    rows = []
    with open(DATA_8105, "r", encoding="utf-8", newline="") as f:
        lines = f.read().splitlines()
    for i, line in enumerate(lines[1:], 2):
        if not line:
            continue
        parts = line.split("\t")
        if len(parts) < 2:
            raise ValueError(f"{DATA_8105}:{i} 列数不足")
        rows.append((int(parts[0]), parts[1], i))
    return rows


def parse_code_table_text(text: str):
    """解析 富贵码-v0.1.txt（注释行 + 字=码），返回 (dict[字, list[码]], 码行数)。"""
    out: dict[str, list[str]] = {}
    n = 0
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ValueError(f"码表第 {lineno} 行缺 '='：{line!r}")
        ch, code = line.rsplit("=", 1)
        if len(ch) != 1 or not CODE_RE.fullmatch(code):
            raise ValueError(f"码表第 {lineno} 行格式非法：{line!r}")
        out.setdefault(ch, []).append(code)
        n += 1
    return out, n


def parse_code_table(path: Path = CODE_TABLE):
    return parse_code_table_text(path.read_text(encoding="utf-8"))