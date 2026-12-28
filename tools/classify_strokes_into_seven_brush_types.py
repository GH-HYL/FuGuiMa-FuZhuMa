# -*- coding: utf-8 -*-
"""笔顺中心线 → 七类笔画（横H 竖U 撇P 捺N 折V 钩G 点D）

何时用：被 build_code_table_and_decomposition_hints.py 导入，给「单侧未知笔画兜底」判定末笔/起笔的
七类笔画码用；不单独运行，只读单字笔画数据，不写码表。
输入：hanzi-writer-data 单字 JSON 的 medians（中心线折线）+ strokes（轮廓路径，用来量粗细/胖瘦）。
数据不随仓库分发：由生成器按需下载到 tools/data/strokes_cache/。
坐标系：数据是 1024 字体坐标、y 向上；这里统一换成屏幕坐标（y 向下）。
"""
import json
import math
import os
import re

_NUM = re.compile(r'-?\d+(?:\.\d+)?')


def _seg(a, b):
    return b[0] - a[0], b[1] - a[1]


def _norm(v):
    return math.hypot(v[0], v[1])


def _angle(u, v):
    nu, nv = _norm(u), _norm(v)
    if nu == 0 or nv == 0:
        return 0.0
    c = (u[0] * v[0] + u[1] * v[1]) / (nu * nv)
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def _outline_stats(path):
    """轮廓路径：返回（宽, 高, 控制点多边形面积近似）。"""
    nums = [float(x) for x in _NUM.findall(path or '')]
    xs, ys = nums[0::2], nums[1::2]
    if len(xs) < 3:
        return 0.0, 0.0, 0.0
    a = 0.0
    for i in range(len(xs) - 1):
        a += xs[i] * ys[i + 1] - xs[i + 1] * ys[i]
    return max(xs) - min(xs), max(ys) - min(ys), abs(a) / 2.0


def _resample(pts, step=20):
    out = [pts[0]]
    carry = 0.0
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        seg = _seg(a, b)
        n = _norm(seg)
        if n == 0:
            continue
        dx, dy = seg[0] / n, seg[1] / n
        t = step - carry
        while t <= n:
            out.append((a[0] + dx * t, a[1] + dy * t))
            t += step
        carry = n - (t - step)
    if _norm(_seg(out[-1], pts[-1])) > 1e-6:
        out.append(pts[-1])
    return out


def features(median, outline=''):
    pts = [(float(x), 1024.0 - float(y)) for x, y in median]
    L = sum(_norm(_seg(pts[i], pts[i + 1])) for i in range(len(pts) - 1))
    S, E = pts[0], pts[-1]
    dx, dy = E[0] - S[0], E[1] - S[1]
    w, h, area = _outline_stats(outline)
    rs = _resample(pts, 20)
    n = len(rs)
    # 折点：先用 Douglas-Peucker 抽骨架（eps=20），再看顶点转角≥48°
    def _dp(seq, eps):
        if len(seq) < 3:
            return list(seq)
        a, b = seq[0], seq[-1]
        vx, vy = b[0] - a[0], b[1] - a[1]
        nv = math.hypot(vx, vy)
        best, bi = -1.0, 0
        for i in range(1, len(seq) - 1):
            px, py = seq[i][0] - a[0], seq[i][1] - a[1]
            d = abs(px * vy - py * vx) / nv if nv > 1e-6 else math.hypot(px, py)
            if d > best:
                best, bi = d, i
        if best <= eps:
            return [a, b]
        return _dp(seq[:bi + 1], eps)[:-1] + _dp(seq[bi:], eps)
    simp = _dp(pts, 20.0)
    corners = []
    for i in range(1, len(simp) - 1):
        v1 = _seg(simp[i - 1], simp[i])
        v2 = _seg(simp[i], simp[i + 1])
        if _angle(v1, v2) >= 48 and _norm(v1) >= 28 and _norm(v2) >= 28:
            # 用 simp 中的索引换算成 rs 中的近似弧长位置，供 first_dir 使用
            corners.append(i)
    # 把 simp 顶点下标换成弧长比例
    arc = [0.0]
    for i in range(1, len(simp)):
        arc.append(arc[-1] + _norm(_seg(simp[i - 1], simp[i])))
    corner_arcs = [arc[i] for i in corners if 0.20 * L <= arc[i] <= 0.90 * L]
    corners = corner_arcs
    # 末端钩：看最后一段（或最后两段）是否陡峭上挑、或向左上回挑
    hv = _seg(pts[-2], pts[-1]) if len(pts) >= 2 else (0, 0)
    if _norm(hv) < 10 and len(pts) >= 3:
        hv = _seg(pts[-3], pts[-1])
    # 钩要同时满足：末端上挑 + 跟前一段（0.70L 处到倒数第二点）方向明显回折
    def _pt_at_arc(arc_pos):
        acc = 0.0
        for i in range(len(rs) - 1):
            seg = _norm(_seg(rs[i], rs[i + 1]))
            if acc + seg >= arc_pos:
                t = (arc_pos - acc) / seg if seg > 0 else 0
                return (rs[i][0] + (rs[i + 1][0] - rs[i][0]) * t,
                        rs[i][1] + (rs[i + 1][1] - rs[i][1]) * t)
            acc += seg
        return rs[-1]
    p_app = _pt_at_arc(0.70 * L)
    app = _seg(p_app, pts[-2] if len(pts) >= 2 else pts[-1])
    if _norm(app) < 8 and len(pts) >= 3:
        app = _seg(_pt_at_arc(0.5 * L), pts[-2])
    hook = False
    if hv[1] <= -8 and _norm(hv) >= 14:
        if (hv[1] <= -0.55 * abs(hv[0]) or hv[0] < 0) and _angle(hv, app) >= 55:
            hook = True
    p_init = _pt_at_arc(0.15 * L)
    init_ang = math.degrees(math.atan2(_seg(rs[0], p_init)[1], _seg(rs[0], p_init)[0]))
    # 首段方向：起点到第一个折点（无折点用整段弦）
    if corners:
        p_first = _pt_at_arc(corners[0])
        first_dir = _seg(rs[0], p_first)
        first_len = corners[0]
    else:
        first_dir = (dx, dy)
        first_len = L
    # 离弦最大偏离 / L（弯度）
    bend = 0.0
    D = math.hypot(dx, dy)
    if D > 1:
        for p in rs:
            cross = abs((p[0] - S[0]) * dy - (p[1] - S[1]) * dx) / D
            bend = max(bend, cross)
    return dict(pts=pts, L=L, dx=dx, dy=dy, w=w, h=h, area=area, rs=rs, n=n,
                corners=corners, hv=hv, hook=hook,
                first_dir=first_dir, first_len=first_len,
                bend=bend / max(L, 1), ang=math.degrees(math.atan2(dy, dx)), init_ang=init_ang,
                fdang=math.degrees(math.atan2(first_dir[1], first_dir[0])),
                tang=math.degrees(math.atan2(hv[1], hv[0])))


def classify(median, outline=''):
    f = features(median, outline)
    L, dx, dy = f['L'], f['dx'], f['dy']
    ang, tang, fdang, init_ang = f['ang'], f['tang'], f['fdang'], f['init_ang']
    corners = f['corners']
    hook = f['hook']
    hv = f['hv']
    fat = f['area'] / max(L * L, 1.0)
    # 1) 点：又短又胖（团块），且不成折、无钩
    if not hook and not corners and L < 330 and fat >= 0.29:
        if dx <= -0.4 * abs(dy) or tang > 112:
            return 'P'  # 短撇（向左下）
        return 'D'
    # 2) 带钩（含竖提）分支
    if hook:
        # 起笔是向右的横 → 横折钩 / 横折弯钩 / 横折折折钩（归折 V）
        if -40 <= init_ang <= 32 and f['first_len'] >= 55:
            return 'V'
        # 起笔向下：竖系
        if 58 <= fdang <= 122:
            # 竖折折钩：多次折且尾向左上 → 折；竖弯/竖钩尾上挑 → 钩
            if len(corners) >= 2 and tang > -180 and tang < -115:
                return 'V'
            if len(corners) >= 2 and tang > -115:
                return 'G'  # 竖弯钩
            if -45 <= tang <= -4 and hv[0] > 0 and abs(hv[1]) < 0.8 * abs(hv[0]):
                return 'U'  # 竖提
            return 'G'      # 竖钩 / 竖弯钩
        if 15 <= fdang < 58:
            return 'G'      # 斜钩 / 卧钩
        return 'V'
    # 3) 竖提（竖下来直接斜上提，无回钩）
    if 70 <= fdang <= 110 and hv[0] > 0 and -0.8 * abs(hv[0]) <= hv[1] <= -4 and corners:
        return 'U'
    # 4) 无钩但有明显硬折 → 折类（横折/横撇/竖折/撇折/撇点/竖弯/横斜钩）
    if corners:
        return 'V'
    # 5) 直笔按走向 + 长度
    if 58 <= ang <= 118:
        if dx < -25 and _norm(hv) >= 45 and hv[0] <= -25 and abs(hv[0]) >= 0.8 * abs(hv[1]) and tang > 105:
            return 'P'
        return 'U' if L >= 110 else 'D'
    if -20 <= ang <= 22:
        return 'H' if L >= 100 else 'D'
    if 22 < ang < 58:
        return 'N' if L >= 230 else 'D'
    if 118 < ang <= 180 or -180 <= ang < -118:
        return 'P'
    if -65 <= ang < -20:
        return 'P'  # 提归撇
    if -118 <= ang < -65:
        return 'P'
    return 'V'


def classify_stroke(median, outline=''):
    return classify(median, outline)


def classify_char(ch, strokes_dir):
    """返回 (每笔七类码列表, 笔画数)。数据文件缺失/损坏时抛异常，由调用方决定怎么兜。"""
    p = os.path.join(strokes_dir, f'{ord(ch):X}.json')
    with open(p, encoding='utf-8') as fh:
        j = json.load(fh)
    med = j.get('medians') or []
    sto = j.get('strokes') or []
    out = [classify_stroke(med[i], sto[i] if i < len(sto) else '') for i in range(len(med))]
    return out, len(med)


# 字表笔画名 → 七类码（按规则卡 §6）
NAME_TO_CODE = {
    '横': 'H', '竖': 'U', '撇': 'P', '捺': 'N', '点': 'D',
    '竖弯钩': 'G', '竖钩': 'G', '斜钩': 'G', '卧钩': 'G',
    '横折弯钩': 'V', '横折钩': 'V', '横撇/横钩': 'V', '横折': 'V',
    '撇点': 'V', '竖折折钩': 'V', '撇折': 'V', '横折折撇': 'V',
    '竖弯': 'V', '横折折折钩': 'V', '横斜钩': 'V',
    '竖提': 'U', '提': 'P',
}


if __name__ == '__main__':
    # 自校准：拿字表 规则=笔画 的 102 字前两笔对一遍分类器（缺缓存的跳过）
    import csv
    base = os.path.dirname(os.path.abspath(__file__))
    cache = os.path.join(base, 'data', 'strokes_cache')
    rows = [r for r in csv.DictReader(open(os.path.join(base, '..', 'docs', '09-块体系', '字表.tsv'), encoding='utf-8'), delimiter='\t')
            if r['规则'] == '笔画']
    tot = ok = 0
    bad = []
    for r in rows:
        ch = r['字']
        p = os.path.join(cache, f'{ord(ch):X}.json')
        if not os.path.exists(p):
            continue
        out, n = classify_char(ch, cache)
        for i, key in enumerate(['第一笔', '第二笔']):
            name = r[key]
            if not name or name == '—' or i >= len(out):
                continue
            tot += 1
            if out[i] == NAME_TO_CODE[name]:
                ok += 1
            else:
                bad.append((ch, i + 1, name, NAME_TO_CODE[name], out[i]))
    print(f'校准：{ok}/{tot} 正确')
    for b in bad[:80]:
        print('  错', b)