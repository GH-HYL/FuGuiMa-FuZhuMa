import urllib.request, json

url = "https://api.github.com/repos/GH-HYL/FuGuiMa-FuZhuMa/releases"
req = urllib.request.Request(url, headers={"User-Agent": "download-counter"})
data = json.loads(urllib.request.urlopen(req).read())

MAX_NAME = 40  # 文件名最大显示长度（含省略号）

def short_name(name):
    if len(name) <= MAX_NAME:
        return name
    keep = MAX_NAME - 3  # 留出 "..."
    return name[:keep] + "..."

# 按版本分组
releases = []
for release in data:
    tag = release["tag_name"]
    assets = release["assets"]
    raw_total = sum(a["download_count"] for a in assets)
    adj_total = sum(max(a["download_count"] - 1, 0) for a in assets)
    releases.append((tag, assets, raw_total, adj_total))

# 列宽
name_w = MAX_NAME

print(f"{'版本':<6} {'附件':<{name_w}} {'原始':>4} {'减1后':>5}")
print("-" * (6 + 1 + name_w + 1 + 4 + 1 + 5))

grand_raw = grand_adj = 0
for tag, assets, raw_total, adj_total in releases:
    print(f"\n[{tag}]  原始总计: {raw_total}  减1后总计: {adj_total}")
    for a in assets:
        raw = a["download_count"]
        adj = max(raw - 1, 0)
        if adj == 0 and raw == 1:
            continue
        print(f"  {short_name(a['name']):<{name_w}} {raw:>4} {adj:>5}")
    grand_raw += raw_total
    grand_adj += adj_total

print("\n" + "=" * (6 + 1 + name_w + 1 + 4 + 1 + 5))
print(f"{'合计':<6} {'':<{name_w}} {grand_raw:>4} {grand_adj:>5}")