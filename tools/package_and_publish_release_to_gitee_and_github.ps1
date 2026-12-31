# -*- coding: utf-8 -*-
<#
富贵码 · 码表打包 / 发布脚本（交互式，中文）

何时用：定版发版时由维护者手动运行（交互式选 1/2/3/4），日常改码表不用它。
它会刷新派生码表、按声母组打包 zip、打 tag、推 main 与 tag 到 Gitee 和 GitHub，并在两边建 Release 上传附件。

⚠️ 本脚本是开发者手动用的打包发布工具，和 rebuild / 校验 / 评测这些脚本不是一回事。
   不带参数运行，按屏幕上的 1/2/3/4 选；不会一运行就打包或发布。

用法：
  pwsh -File tools/package_and_publish_release_to_gitee_and_github.ps1

第一问是「这一轮做到哪一步」：
  1) 演练       只做检查与预演：核对文件、打印将要刷新与打包的清单，
                不写文件、不碰仓库。
  2) 只打包     刷新派生码表 → 在 release/ 出快照包（文件名带 -dev），
                不提交、不打 tag、不推送。
  3) 定版并发布 校验工作区 → 打 tag → 刷新派生码表并打包正式包 → 推 main 分支与 tag
                到 Gitee 与 GitHub → 两边都建 Release 并上传附件（Gitee 默认/先发）。
  4) 只发布     续跑：本地已有 tag 与正式包时，推 main 分支与 tag + 建 Release（可重复执行）。

  3) / 4) 建 Release 前会先问一次「更新内容」（选填）：一行一条，可连续输入多行，
  空行结束；直接回车（不输入）＝不写更新内容，Release 说明只有「下载」表；
  写了则在下载表后多一节「更新内容」。
  说明里的「下载」表每组一行：拼音键位方案 | 压缩包 | 下载，链接直指该平台的附件直链
  （/releases/download/v<版本>/<zip>），点一下即下载、无需翻页面底部附件；两个平台各生成
  一份说明，Gitee 版链到 Gitee、GitHub 版链到 GitHub。
  由 AI 执行时：先看上一个 tag 到本版的提交差异（如 git log v0.9..v0.10 --oneline），
  提炼成面向用户的条目填进去。

打包方式：按「声母键位」分开压缩，只出各声母组的方案包，不合成一个大包，也不单独出文档包：
  压缩包名 = FuGuiMa-v<版本>[-dev]-<包内方案拼音，按常见使用热度排序>.zip，不带时间戳：
  FuGuiMa-v0.10-XiaoHe-ZiRanMa-WeiRuan-SouGou-GuoBiao-LanTian-WanXiang-ZiRanLong.zip
  FuGuiMa-v0.10-QuanPin.zip / -ZhiNengABC.zip / -ZiGuang.zip / -PinYinJiaJia.zip /
  -DaNiu.zip / -ShouDao.zip / -LuanXu17.zip / -HanXinLong.zip
  开发快照在版本号后多一段 -dev（FuGuiMa-v0.10-dev-...zip）。
  每个方案包里（直接位于压缩包根目录，无顶层文件夹）只有本组的文件：
    aux_code/fuguima-<组key>.txt
    拆解提示/富贵码-拆解提示-三列-<组简称>.txt
    码表/富贵码-v<版本>-<方案名或 多方案名-通用>.txt
    文档/用户手册-拆字查询表-<组简称>.md
    文档/用户手册-安装方式.md
    说明.txt
    空白标记文件（0 字节、无后缀：多方案组为 中文-中文…-通用，单方案组就是方案名如 全拼）
  README、使用说明、一列拆解提示、争议字清单与 tools\convert_code_table_to_all_pinyin_layouts.ps1 等脚本都留在仓库里，
  不随包复制、也不单独出文档压缩包。

版本号从 码表\富贵码-v<版本>.txt 读，脚本不改号；要发新版先把码表升到新版本号。
版本号按「点分段、每段整数」比较：0.9 → 0.10 → 0.11 依次递增（不是 1.0，也不是小数 0.9 + 0.1），
段数不限；码表目录里若有多个版本，按分段数值取最新的那一个。
两个远端固定按 URL 认（不按远端名认），默认仓库是 gitee：
  gitee.com   → Gitee   令牌 GITEE_TOKEN  或 ~/.git-credentials
  github.com  → GitHub  令牌 GITHUB_TOKEN 或 ~/.git-credentials
  git 侧默认已配：remote.pushDefault = gitee，branch.main.pushRemote = gitee。

转换脚本 tools\convert_code_table_to_all_pinyin_layouts.ps1 是工程辅助脚本（不是发布专用）：
  它把各声母组的码表生成到仓库根目录 派生码表\ 下（可单独随时跑）。
  打包前本脚本会调同一套转换重新生成一遍 派生码表\（9 个声母组），
  再按声母组分别打包。派生码表\ 里的文件也入库追踪，命名与包内 码表/ 一致：
  富贵码-v<版本>-<所有适配方案中文名>.txt；多方案共用的组以 -通用 结尾
  （如 富贵码-v0.10-小鹤-自然码-…-通用.txt），单方案组就是方案名（如 富贵码-v0.10-全拼.txt）。

要点（照 SSHFleet release.py 搬过来的坑）：
  - 打包前只清空工作区内的 release/；清空前核对它确实在工作区内、名字是 release。
  - 包名时间戳自己格式化，不用本地化日期（中文 Windows 会带斜杠）。
  - 每个 zip 打完按文件数与总大小回读校验，防止留下 0 字节文件或半截 zip。
  - 定版发布前先把 git 干净、两个远端、两个令牌、tag 是否存在全核一遍；
    缺东西在打 tag 之前就死，令牌还会先调 API 验一次，校验失败不动仓库。
  - 推送/建 Release 失败时本地 tag 与正式包会留着；修好后选 4) 只发布 继续
    （已建好的 Release 会沿用并更新说明；已上传的附件跳过，可重复执行）。
  - release/ 已写进 .gitignore，打包不会把工作区弄脏；派生码表/ 入库追踪（内容应由脚本生成）。
#>
[CmdletBinding()]
param(
    [switch]$NoPause,
    [Parameter(ValueFromRemainingArguments = $true)]
    [object[]]$ExtraArgs
)

$ErrorActionPreference = 'Stop'

$script:FgRoot = Split-Path -Parent $PSScriptRoot
$script:FgTools = $PSScriptRoot
$script:FgReleaseDir = Join-Path $script:FgRoot 'release'
$script:FgBaseName = '富贵码'
$script:FgDevSuffix = '-dev'
$script:FgTsFmt = 'yyyy-MM-dd_HH-mm-ss'
$script:FgAuxBase = 'fuguima'

# 点源复用转换脚本里的方案表、声母分组与转换函数（它检测到被点源时不会执行自己的交互入口）
$script:FuguiRoot = $script:FgRoot
$script:FuguiToolsDir = $script:FgTools
. (Join-Path $script:FgTools 'convert_code_table_to_all_pinyin_layouts.ps1')

# ---- 基础工具 ----------------------------------------------------------------

function Initialize-FgConsole {
    try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false) } catch { }
    try { $global:OutputEncoding = New-Object System.Text.UTF8Encoding($false) } catch { }
    try {
        $proto = [System.Net.ServicePointManager]::SecurityProtocol
        [System.Net.ServicePointManager]::SecurityProtocol = $proto -bor [System.Net.SecurityProtocolType]::Tls12
    } catch { }
}

function Read-FgInput {
    param([string]$Prompt = '> ')
    if ($Prompt) { Write-Host -NoNewline $Prompt }
    $s = Read-Host
    if ($null -eq $s) { return '' }
    return $s.Trim()
}

function Read-FgChangelog {
    # 选填的更新内容（写进 Release 说明的「更新内容」一节）。
    # 一行一条，可连续输入多行；空行（直接回车）结束，也代表不写。
    # 行首没有 Markdown 标记的自动补「- 」；输入内容原样保留，不做版本对比（由执行者/AI 自己对比后填入）。
    Write-Host ''
    Write-Host '更新内容（选填，写进 Release 说明的「更新内容」一节）：'
    Write-Host '  · 一行一条，可连续输入多行；空行结束'
    Write-Host '  · 直接回车（不输入）＝ 不写更新内容，Release 说明只有「下载」表（每组一行，含直接下载链接）'
    Write-Host '  · AI 执行时：先对比上一个 tag 到本版的提交差异（如 git log v0.9..v0.10 --oneline），提炼成面向用户的条目填进来'
    $lines = @()
    while ($true) {
        $s = Read-Host
        if ($null -eq $s) { break }
        $t = $s.Trim()
        if ($t -eq '') { break }
        if ($t -notmatch '^([-*+]\s+|#{1,6}\s|\||>\s|\d+\.\s)') { $t = '- ' + $t }
        $lines += $t
    }
    return $lines
}

function Get-FgRel {
    param([string]$Path)
    $p = [IO.Path]::GetFullPath($Path)
    $root = [IO.Path]::GetFullPath($script:FgRoot).TrimEnd('\') + '\'
    if ($p.StartsWith($root, [StringComparison]::OrdinalIgnoreCase)) { return $p.Substring($root.Length) }
    return $p
}

function Format-FgGroupMembers {
    param([object]$Group)
    return (@($Group.Members | ForEach-Object { $_.Name }) -join '、')
}

function Get-FgGroupPinyin {
    param([object]$Group)
    return (@($Group.Members | ForEach-Object { $_.Pinyin }) -join '-')
}

function Get-FgGroupMarkerName {
    # 压缩包内的空文件标记（无后缀）：用本组所有适配方案的中文简称按热度连接；
    # 多个方案共用一个表时才加 -通用（如 小鹤-自然码-…-自然龙-通用），
    # 只有一个方案的组就是方案名本身（全拼 / 智能ABC / 紫光 …）。
    param([object]$Group)
    $names = @($Group.Members | ForEach-Object { $_.Short })
    $s = ($names -join '-')
    if ($Group.Members.Count -gt 1) { $s += '-通用' }
    return $s
}

function Get-FgZipName {
    # 压缩包名：FuGuiMa-v<版本>[-dev]-<包内方案拼音，按热度排序>.zip
    param([string]$Version, [string]$Suffix, [object]$Group)
    return ("FuGuiMa-v{0}{1}-{2}.zip" -f $Version, $Suffix, (Get-FgGroupPinyin $Group))
}

# ---- 版本与前置文件 -----------------------------------------------------------

function ConvertTo-FgVersionParts {
    # 版本号按点分段、每段当整数：0.9 → @(0,9)、0.10 → @(0,10)、0.11 → @(0,11)。
    # 不按小数算（0.10 不是 0.1，也不是 0.9 + 0.1），以后 0.11、0.12… 依此类推。
    param([string]$Version)
    if ($Version -notmatch '^\d+(?:\.\d+)*$') { throw ("版本号格式不合法：{0}（只允许数字与点，如 0.9、0.10、0.11）" -f $Version) }
    $parts = @()
    foreach ($seg in $Version.Split('.')) {
        $n = 0
        if (-not [int]::TryParse($seg, [ref]$n)) { throw ("版本号段不合法：{0}" -f $Version) }
        $parts += $n
    }
    return $parts
}

function Compare-FgVersion {
    # 逐段整数比较：返回 1（A 更新）、-1（A 更旧）、0（相同）；短的一段按 0 补齐
    param([string]$A, [string]$B)
    $pa = @(ConvertTo-FgVersionParts $A)
    $pb = @(ConvertTo-FgVersionParts $B)
    $n = [Math]::Max($pa.Count, $pb.Count)
    for ($i = 0; $i -lt $n; $i++) {
        $x = 0; if ($i -lt $pa.Count) { $x = $pa[$i] }
        $y = 0; if ($i -lt $pb.Count) { $y = $pb[$i] }
        if ($x -gt $y) { return 1 }
        if ($x -lt $y) { return -1 }
    }
    return 0
}

function Get-FgNextVersion {
    # 下一版：最后一段 +1（0.9 → 0.10，0.10 → 0.11，0.11 → 0.12），不按小数相加
    param([string]$Version)
    $parts = @(ConvertTo-FgVersionParts $Version)
    $parts[$parts.Count - 1] = $parts[$parts.Count - 1] + 1
    return ($parts -join '.')
}

function Get-FgVersionInfo {
    $dir = Join-Path $script:FgRoot '码表'
    if (-not (Test-Path -LiteralPath $dir -PathType Container)) { throw "找不到码表目录：$dir" }
    $hits = @()
    foreach ($f in (Get-ChildItem -LiteralPath $dir -File)) {
        if ($f.Name -match '^富贵码-v(\d+(?:\.\d+)*)\.txt$') {
            $hits += [pscustomobject]@{ Version = $matches[1]; Path = $f.FullName }
        }
    }
    if ($hits.Count -eq 0) { throw "码表目录里没有「富贵码-v<版本>.txt」：$dir" }
    $best = $hits[0]
    foreach ($h in $hits) {
        if ((Compare-FgVersion $h.Version $best.Version) -gt 0) { $best = $h }
    }
    return [pscustomobject]@{ Version = $best.Version; Path = $best.Path; Count = $hits.Count; NextVersion = (Get-FgNextVersion $best.Version) }
}

function Get-FgRequiredFiles {
    param([string]$Version)
    $items = @(
        @{ Rel = ("码表\富贵码-v{0}.txt" -f $Version); Desc = '码表' },
        @{ Rel = 'tools\chaifen\富贵码-拆解提示-三列.txt'; Desc = '三列拆解提示' },
        @{ Rel = 'tools\chaifen\富贵码-拆解提示-一列.txt'; Desc = '一列拆解提示' },
        @{ Rel = 'README.md'; Desc = 'README' },
        @{ Rel = '用户手册-拆字查询表.md'; Desc = '用户手册-拆字查询表' },
        @{ Rel = '用户手册-安装方式.md'; Desc = '用户手册-安装方式' },
        @{ Rel = 'tools\convert_code_table_to_all_pinyin_layouts.ps1'; Desc = '键位转换脚本' }
    )
    $out = @()
    foreach ($item in $items) {
        $p = Join-Path $script:FgRoot $item.Rel
        if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { throw ("找不到{0}：{1}" -f $item.Desc, $item.Rel) }
        if ((Get-Item -LiteralPath $p).Length -le 0) { throw ("{0} 是空文件：{1}" -f $item.Desc, $item.Rel) }
        $out += [pscustomobject]@{ Rel = $item.Rel; Path = $p; Desc = $item.Desc }
    }
    $disputeRel = "码表\争议字清单-v$Version.md"
    $disputePath = Join-Path $script:FgRoot $disputeRel
    if (Test-Path -LiteralPath $disputePath -PathType Leaf) {
        if ((Get-Item -LiteralPath $disputePath).Length -gt 0) {
            $out += [pscustomobject]@{ Rel = $disputeRel; Path = $disputePath; Desc = '争议字清单' }
        }
    } else {
        Write-Host ("[警告] 没找到争议字清单：{0}（仅仓库内文档，不影响打包）" -f $disputeRel)
    }
    return $out
}

# ---- 交互：模式 --------------------------------------------------------------

function Read-FgMode {
    while ($true) {
        Write-Host ''
        Write-Host '这一轮做到哪一步？'
        Write-Host '  1) 演练         只检查与预演，打印将要刷新/打包的清单，不写文件、不碰仓库'
        Write-Host '  2) 只打包       在 release/ 出快照包（文件名带 -dev），不提交、不打 tag、不推送'
        Write-Host '  3) 定版并发布   打 tag → 打包正式包 → 推 tag 到 Gitee + GitHub → 两边建 Release 传附件'
        Write-Host '  4) 只发布       续跑：本地已有 tag 与正式包时，只推 tag + 建 Release（可重复执行）'
        Write-Host '  5) 覆盖附件     不升版本号、不动 tag：重打正式包，原地删旧附件并重传同名附件（不改 Release 说明）'
        Write-Host '  0) 看完整说明'
        $s = Read-FgInput '> '
        if ($s -eq '0') { Write-Host ''; Show-FgHelp; continue }
        if ($s -eq '1' -or $s -eq '2' -or $s -eq '3' -or $s -eq '4' -or $s -eq '5') { return $s }
        throw "没看懂这个选项：$s"
    }
}

function Show-FgHelp {
    Write-Host ''
    Write-Host '富贵码 · 码表打包 / 发布'
    Write-Host ''
    Write-Host '1) 演练：只检查文件、打印将要刷新的声母组与各压缩包清单，不写任何文件、不碰 git。'
    Write-Host '2) 只打包：刷新 派生码表\ → 清空 release/ → 按声母组分别出快照包（带 -dev）；'
    Write-Host '   不提交、不打 tag、不推送。release/ 在 .gitignore 里；派生码表/ 入库追踪。'
    Write-Host '3) 定版并发布：先校验工作区干净、两个远端、两个令牌、tag 不存在、令牌可访问仓库；'
    Write-Host '   然后打 tag v<版本> → 刷新 派生码表\ 并分别打包正式包 →'
    Write-Host '   推 main 分支与 tag 到 gitee（默认/先发）与 github → 两边建 Release 并上传全部 zip。'
    Write-Host '4) 只发布：续跑用。本地已有 tag 且 release/ 里有正式包时，推 main 分支与 tag 并建 Release；'
    Write-Host '   已建的 Release 会沿用并更新说明（更新日志），同名附件会跳过，可重复执行。'
    Write-Host '5) 覆盖附件：不升版本号、不动 tag：重打正式包（当前工作区内容），在原 Release 上删旧同名附件再重传；不改 Release 说明。'
    Write-Host ''
    Write-Host 'Release 说明（更新日志）：开头是「下载」表（拼音键位方案 | 压缩包 | 下载），下载链接直指本平台的'
    Write-Host '  附件直链，点一下即下载、不用翻页面底部附件；Gitee 与 GitHub 各生成一份（各链自己的域名）。'
    Write-Host '  3) / 4) 在确认前会问「更新内容」（选填，一行一条，空行结束；直接回车＝不写）。'
    Write-Host '  写了：下载表后多一节「更新内容」；不写：只有下载表。'
    Write-Host '  由 AI 执行时：对比上一个 tag 到本版的 git 提交，把面向用户的更新条目填进去。'
    Write-Host ''
    Write-Host '打包规则：按声母键位分组、分开压缩、不合成一个大包；同键位方案共用一个包：'
    Write-Host '  （按常见使用热度排序；文件名 = FuGuiMa-v<版本>[-dev]-<包内方案拼音>.zip）'
    Write-Host '  方案包的 0 字节无后缀空白标记文件：多方案共用的组叫 小鹤-自然码-微软-…-自然龙-通用，'
    Write-Host '  单方案组就是方案名本身（全拼 / 智能ABC / 紫光 / 拼音加加 / 大牛 / 首道 / 乱序17 / 汉心龙）。'
    Write-Host '  README、使用说明、一列提示、争议字清单与脚本留在仓库，不随包复制，也不单独出文档包。'
    Write-Host ''
    Write-Host '版本号取自 码表\富贵码-v<版本>.txt，脚本不改号。'
    Write-Host '远端按 URL 认：含 gitee.com 的为 Gitee，含 github.com 的为 GitHub。'
    Write-Host '令牌：环境变量 GITEE_TOKEN / GITHUB_TOKEN，其次 ~/.git-credentials。'
}

# ---- 声母分组与派生码表 -------------------------------------------------------

function Get-FgDerivedGroupTables {
    param([string]$Version)
    $groups = @(Get-FuguiSchemeGroups)
    $dir = $script:FuguiDerivedDir
    $prefix = "富贵码-v$Version-"
    $items = @()
    $known = @{}
    foreach ($g in $groups) {
        $p = Join-Path $dir ("富贵码-v$Version-" + (Get-FuguiGroupStem $g) + ".txt")
        if (Test-Path -LiteralPath $p -PathType Leaf) {
            $items += [pscustomobject]@{ Group = $g; Path = $p }
            $known[(Split-Path -Leaf $p)] = $true
        }
    }
    if (Test-Path -LiteralPath $dir -PathType Container) {
        foreach ($f in @(Get-ChildItem -LiteralPath $dir -File -Filter '*.txt')) {
            if ($f.Name -match ('^' + [regex]::Escape($prefix) + '(.+)\.txt$') -and -not $known.ContainsKey($f.Name)) {
                Write-Host ("[警告] 派生码表里有多余文件，不属于任何声母组，忽略：{0}" -f $f.Name)
            }
        }
    }
    return $items
}

function Refresh-FgDerived {
    param([string]$BasePath)
    return @(Build-FuguiAllDerived -SourcePath $BasePath -Quiet)
}

# ---- 打包 --------------------------------------------------------------------

function Reset-FgReleaseDir {
    $rel = [IO.Path]::GetFullPath($script:FgReleaseDir).TrimEnd('\')
    $root = [IO.Path]::GetFullPath($script:FgRoot).TrimEnd('\')
    if (-not $rel.StartsWith($root + '\', [StringComparison]::OrdinalIgnoreCase)) { throw "release 目录不在工作区内：$rel" }
    if ([IO.Path]::GetFileName($rel) -ne 'release') { throw "release 目录名不对：$rel" }
    if (Test-Path -LiteralPath $rel) {
        foreach ($child in (Get-ChildItem -LiteralPath $rel -Force)) {
            try {
                Remove-Item -LiteralPath $child.FullName -Recurse -Force -ErrorAction Stop
            } catch {
                # 偶尔旧包被压缩软件/杀软占用；跳过并提示，不因为没有删掉旧文件就中断打包
                Write-Host ("[警告] release\ 下旧产物删不掉（可能被占用），先跳过：{0}" -f $child.Name)
            }
        }
    } else {
        [void][IO.Directory]::CreateDirectory($rel)
    }
}

function New-FgGroupNote {
    param([string]$Version, [object]$Group)
    $s = $Group.Scheme
    $members = Format-FgGroupMembers $Group
    $rel = '（其余字母不变）'
    if ($Group.SameKeys -and $Group.Key -eq 'xiaohe') { $rel = '（基准键位；同键位方案共用本表）' }
    elseif ($Group.SameKeys) { $rel = '（与小鹤同键位）' }
    $lines = @()
    $lines += "富贵码 v$Version · $($Group.Name) 声母组"
    $lines += ''
    $lines += "适用方案：$members"
    if ($Group.Members.Count -gt 1) { $lines += '（以上方案声母键位相同，共用这一张码表）' }
    $lines += ("键位：zh→{0}  ch→{1}  sh→{2}{3}" -f $s.Zh, $s.Ch, $s.Sh, $rel)
    $lines += ''
    $lines += '本包文件（都直接在压缩包根目录）：'
    $lines += ("  aux_code/{0}-{1}.txt                    小写纯数据（字=码），给 rime-lua-aux-code / 手心类导入" -f $script:FgAuxBase, $Group.Key)
    $lines += ("  拆解提示/富贵码-拆解提示-三列-{0}.txt   三列拆解提示（键位=首选码；有两套码的用 / 隔开）" -f $Group.Short)
    $lines += ("  码表/富贵码-v{0}-{1}.txt   完整码表（字=码，大写，带 # 文件头；万象 PRO / 其它平台）" -f $Version, (Get-FuguiGroupStem $Group))
    $lines += ("  文档/用户手册-拆字查询表-{0}.md   拆字 / 双码 / 单字双码查询（已按本方案键位转换）" -f $Group.Short)
    $lines += '  文档/用户手册-安装方式.md         安装与挂接说明（Rime 小狼毫 / 清风 WindInput）'
    $lines += '  说明.txt                                 本说明'
    $lines += ("  {0}   空白标记文件（0 字节、无后缀，名字列出本包适用方案）" -f (Get-FgGroupMarkerName $Group))
    $lines += ''
    $lines += 'README、使用说明、一列拆解提示、争议字清单和 tools\ 下的脚本都留在仓库，不随包复制，也不单独出文档压缩包。'
    return (($lines -join "`r`n") + "`r`n")
}

function New-FgZipVerified {
    param([string]$PkgDir, [string]$ZipPath, [string]$StageRoot)
    $stageFiles = @(Get-ChildItem -LiteralPath $PkgDir -Recurse -File)
    if ($stageFiles.Count -eq 0) { throw ("打包暂存目录里没有文件：{0}" -f $PkgDir) }
    $sumStage = 0L
    foreach ($f in $stageFiles) {
        # 空白标记文件（无后缀，如 全拼 / 小鹤-自然码-…-通用）允许 0 字节；其它文件不允许
        if ($f.Length -le 0 -and [string]::IsNullOrEmpty([IO.Path]::GetExtension($f.Name))) { continue }
        if ($f.Length -le 0) { throw ("暂存区出现 0 字节文件：{0}" -f $f.FullName) }
        $sumStage += $f.Length
    }
    $verifyDir = Join-Path $StageRoot ('.verify-' + [Guid]::NewGuid().ToString('N'))
    $prevProgress = $global:ProgressPreference
    $global:ProgressPreference = 'SilentlyContinue'
    try {
        # -Path <目录>\* 把内容直接放在压缩包根目录，不包一层顶层文件夹
        Compress-Archive -Path (Join-Path $PkgDir '*') -DestinationPath $ZipPath -Force
        Expand-Archive -LiteralPath $ZipPath -DestinationPath $verifyDir -Force
    } finally {
        $global:ProgressPreference = $prevProgress
    }
    try {
        $verifyFiles = @(Get-ChildItem -LiteralPath $verifyDir -Recurse -File)
        if ($verifyFiles.Count -ne $stageFiles.Count) {
            throw ("zip 回读文件数不一致：期望 {0}，实际 {1}（{2}）" -f $stageFiles.Count, $verifyFiles.Count, (Split-Path -Leaf $ZipPath))
        }
        $sumVerify = 0L
        foreach ($f in $verifyFiles) {
            if ($f.Length -le 0 -and -not [string]::IsNullOrEmpty([IO.Path]::GetExtension($f.Name))) { throw ("zip 里出现 0 字节文件：{0}" -f $f.Name) }
            $sumVerify += $f.Length
        }
        if ($sumVerify -ne $sumStage) {
            throw ("zip 回读总大小不一致：期望 {0}，实际 {1}（{2}）" -f $sumStage, $sumVerify, (Split-Path -Leaf $ZipPath))
        }
        $zipItem = Get-Item -LiteralPath $ZipPath
        if ($zipItem.Length -le 1000) {
            throw ("zip 太小（{0} 字节），疑似写到一半失败：{1}" -f $zipItem.Length, $ZipPath)
        }
        return [pscustomobject]@{ Size = $zipItem.Length; FileCount = $stageFiles.Count }
    } finally {
        if (Test-Path -LiteralPath $verifyDir) { Remove-Item -LiteralPath $verifyDir -Recurse -Force }
    }
}

function New-FgPackages {
    # 按声母组分别打包（每组一个 zip），只出方案包，不合成大包，也不单独出文档包。
    param(
        [string]$Version,
        [string]$BasePath,
        [object[]]$RequiredFiles,
        [string]$Stamp,
        [switch]$Formal
    )
    Reset-FgReleaseDir
    $suffix = $script:FgDevSuffix
    if ($Formal) { $suffix = '' }
    $stageRoot = Join-Path $script:FgReleaseDir ('.staging-' + [Guid]::NewGuid().ToString('N'))
    try {
        [void][IO.Directory]::CreateDirectory($stageRoot)
        $items = @(Get-FgDerivedGroupTables -Version $Version)
        if ($items.Count -eq 0) { throw '派生码表里没有任何声母组的码表' }
        $h3src = Join-Path $script:FgRoot 'tools\chaifen\富贵码-拆解提示-三列.txt'
        $btsrc = Join-Path $script:FgRoot '用户手册-拆字查询表.md'
        $packages = @()

        $emptyBytes = [byte[]]@()
        foreach ($it in $items) {
            $g = $it.Group
            $sc = $g.Scheme
            $pkgDir = Join-Path $stageRoot ("pkg-" + $g.Key)
            foreach ($sub in @('aux_code', '码表', '拆解提示', '文档')) {
                [void][IO.Directory]::CreateDirectory((Join-Path $pkgDir $sub))
            }
            $tableFileName = "富贵码-v$Version-" + (Get-FuguiGroupStem $g) + ".txt"
            [IO.File]::Copy($it.Path, (Join-Path $pkgDir ("码表\" + $tableFileName)), $true)
            $null = Convert-FuguiDerivedToPlainLower -DerivedPath $it.Path -OutputPath (Join-Path $pkgDir ("aux_code\" + $script:FgAuxBase + "-" + $g.Key + ".txt"))
            $label = $sc.Name + '键位'
            $null = Convert-FuguiChaifen3 -SourcePath $h3src -Map $sc.Map -OutputPath (Join-Path $pkgDir ("拆解提示\富贵码-拆解提示-三列-" + $g.Short + ".txt")) -SchemeLabel $label -SourceLabel '拆解提示\富贵码-拆解提示-三列.txt'
            $null = Convert-FuguiBlockTable -SourcePath $btsrc -Map $sc.Map -OutputPath (Join-Path $pkgDir ("文档\用户手册-拆字查询表-" + $g.Short + ".md")) -SchemeLabel $label
            $instSrc = Join-Path $script:FgRoot '用户手册-安装方式.md'
            $instText = [IO.File]::ReadAllText($instSrc, [Text.Encoding]::UTF8).Replace('(用户手册-拆字查询表.md)', '(用户手册-拆字查询表-' + $g.Short + '.md)')
            [IO.File]::WriteAllText((Join-Path $pkgDir '文档\用户手册-安装方式.md'), $instText, (New-Object System.Text.UTF8Encoding($false)))
            [IO.File]::WriteAllText((Join-Path $pkgDir '说明.txt'), (New-FgGroupNote -Version $Version -Group $g), (New-Object System.Text.UTF8Encoding($false)))
            # 空白标记文件：0 字节、无后缀、中文-中文…-通用（列出本包适用方案）
            [IO.File]::WriteAllBytes((Join-Path $pkgDir (Get-FgGroupMarkerName $g)), $emptyBytes)
            $zipName = Get-FgZipName -Version $Version -Suffix $suffix -Group $g
            $zipPath = Join-Path $script:FgReleaseDir $zipName
            $zinfo = New-FgZipVerified -PkgDir $pkgDir -ZipPath $zipPath -StageRoot $stageRoot
            $packages += [pscustomobject]@{ ZipPath = $zipPath; ZipName = $zipName; Size = $zinfo.Size; FileCount = $zinfo.FileCount; Group = $g }
        }
        return $packages
    } finally {
        if (Test-Path -LiteralPath $stageRoot) { Remove-Item -LiteralPath $stageRoot -Recurse -Force }
    }
}

function Get-FgGroupLabel {
    # 精简组名：多方案组「小鹤组(8方案)」，单方案组就是组简称（全拼等）
    param([object]$Group)
    if ($Group.Members.Count -gt 1) { return ("{0}组({1}方案)" -f $Group.Short.Trim(), $Group.Members.Count) }
    return $Group.Short.Trim()
}

function Get-FgGroupBrief {
    $labels = @()
    foreach ($g in @(Get-FuguiSchemeGroups)) { $labels += (Get-FgGroupLabel $g) }
    return ($labels -join '·')
}

function Show-FgPackageResult {
    param([object[]]$Packages)
    $total = ($Packages | Measure-Object -Property Size -Sum).Sum
    $parts = @()
    foreach ($p in $Packages) {
        $parts += ("{0} {1:N0} KB" -f (Get-FgGroupLabel $p.Group), ($p.Size / 1024))
    }
    Write-Host ("  {0} 个包，合计 {1:N1} KB（release/）：{2}" -f $Packages.Count, ($total / 1024), ($parts -join ' · '))
}

function Get-FgPlanLines {
    # 确认清单只留必要信息：一行把 9 组列全，不逐包刷文件名/适用/空白标记
    param([string]$Version, [string]$Suffix, [string[]]$HeadLines)
    $groups = @(Get-FuguiSchemeGroups)
    $lines = @()
    foreach ($h in $HeadLines) { $lines += $h }
    $lines += ("  压缩包 {0} 个（FuGuiMa-v{1}{2}-<组>.zip，按使用热度）：{3}" -f $groups.Count, $Version, $Suffix, (Get-FgGroupBrief))
    return $lines
}

function Show-FgDryRun {
    param([string]$Version)
    $groups = @(Get-FuguiSchemeGroups)
    $lines = Get-FgPlanLines -Version $Version -Suffix $script:FgDevSuffix -HeadLines @(
        ("将刷新派生码表并生成 {0} 个压缩包（按声母分组分开压缩，不合成大包、不出文档包；文件名不带时间戳）：" -f $groups.Count),
        ("  派生码表：派生码表\（{0} 个声母组，每组一张表，源：码表\富贵码-v{1}.txt）" -f $groups.Count, $Version)
    )
    Write-Host ''
    Write-Host '[演一遍] 只演不练，没有写任何文件、没有碰仓库：'
    foreach ($l in $lines) { Write-Host $l }
    Write-Host '  每包内容（直接放根目录，无顶层文件夹）：aux_code、拆解提示三列、码表、文档（用户手册-拆字查询表 + 用户手册-安装方式）、说明.txt、空白标记文件；不含 README 与 tools/ 脚本'
    Write-Host '  本次未执行：刷新 派生码表\、清空 release/、压缩 zip、打 tag、推送、建 Release。'
}

# ---- git / 远端 / 令牌 / HTTP ------------------------------------------------

function Invoke-FgGit {
    param([string[]]$GitArgs)
    $ErrorActionPreference = 'Continue'
    $out = & git -C $script:FgRoot @GitArgs 2>&1
    $code = $LASTEXITCODE
    $text = (@($out) | ForEach-Object { [string]$_ }) -join "`n"
    return [pscustomobject]@{ Code = $code; Out = $text.Trim() }
}

function Get-FgRemotes {
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw '找不到 git 命令，请先安装 git 并加入 PATH' }
    $r = Invoke-FgGit @('remote', '-v')
    if ($r.Code -ne 0) { throw ("git remote -v 失败：{0}" -f $r.Out) }
    $gitee = $null
    $github = $null
    foreach ($line in ($r.Out -split "`n")) {
        $t = $line.Trim()
        if ($t -notmatch '^(\S+)\s+(\S+)\s+\(push\)$') { continue }
        $name = $matches[1]
        $url = $matches[2]
        $hostKind = ''
        if ($url -match 'gitee\.com') { $hostKind = 'gitee' }
        elseif ($url -match 'github\.com') { $hostKind = 'github' }
        if ($hostKind -eq '') { continue }
        $owner = ''
        $repo = ''
        if ($url -match '^https?://[^/]+/([^/]+)/([^/]+?)(?:\.git)?/?$') {
            $owner = $matches[1]
            $repo = $matches[2]
        } elseif ($url -match '^git@[^:]+:([^/]+)/([^/]+?)(?:\.git)?$') {
            $owner = $matches[1]
            $repo = $matches[2]
        }
        if (-not $owner -or -not $repo) { continue }
        $entry = [pscustomobject]@{ Name = $name; Url = $url; Owner = $owner; Repo = $repo; Host = $hostKind }
        if ($hostKind -eq 'gitee') { $gitee = $entry } else { $github = $entry }
    }
    return [pscustomobject]@{ Gitee = $gitee; Github = $github }
}

function Get-FgToken {
    param([string]$EnvVar, [string]$HostName)
    $val = [Environment]::GetEnvironmentVariable($EnvVar)
    if ($val -and $val.Trim()) { return $val.Trim() }
    $cred = Join-Path $HOME '.git-credentials'
    if (Test-Path -LiteralPath $cred -PathType Leaf) {
        $raw = [IO.File]::ReadAllText($cred, [Text.Encoding]::UTF8)
        foreach ($line in ($raw -split "`r?`n")) {
            $t = $line.Trim()
            if ($t -notmatch '^https?://' -or $t -notmatch '@') { continue }
            $afterScheme = $t -replace '^https?://', ''
            $at = $afterScheme.LastIndexOf('@')
            if ($at -lt 0) { continue }
            $userinfo = $afterScheme.Substring(0, $at)
            $restHost = ($afterScheme.Substring($at + 1) -split '/')[0]
            $restHost = ($restHost -split ':')[0]
            if ($userinfo.Contains(':') -and $restHost -ieq $HostName) {
                return $userinfo.Substring($userinfo.IndexOf(':') + 1)
            }
        }
    }
    return ''
}

function Invoke-FgHttp {
    param(
        [string]$Method,
        [string]$Url,
        [byte[]]$Body = $null,
        [string]$ContentType = '',
        [string]$Accept = '',
        [hashtable]$Headers = @{}
    )
    $req = $null
    try { $req = [System.Net.HttpWebRequest]::Create($Url) } catch { throw "URL 无效：$Url" }
    $req.Method = $Method
    $req.UserAgent = 'FuGuiMa-Release'
    $req.Timeout = 180000
    $req.ReadWriteTimeout = 180000
    if ($Accept) { $req.Accept = $Accept }
    foreach ($k in $Headers.Keys) { $req.Headers[$k] = [string]$Headers[$k] }
    if ($null -ne $Body) {
        $req.ContentType = $ContentType
        $req.ContentLength = $Body.Length
        $stream = $req.GetRequestStream()
        $stream.Write($Body, 0, $Body.Length)
        $stream.Dispose()
    }
    $resp = $null
    try {
        $resp = $req.GetResponse()
    } catch [System.Net.WebException] {
        if ($_.Exception.Response) { $resp = $_.Exception.Response }
        else { throw ("网络请求失败：{0}（{1} {2}）" -f $_.Exception.Message, $Method, $Url) }
    }
    $code = [int]$resp.StatusCode
    $text = ''
    try {
        $rs = $resp.GetResponseStream()
        $sr = New-Object System.IO.StreamReader($rs, [System.Text.Encoding]::UTF8)
        $text = $sr.ReadToEnd()
        $sr.Dispose()
    } finally {
        $resp.Dispose()
    }
    return [pscustomobject]@{ Code = $code; Text = $text }
}

function ConvertFrom-FgJson {
    param([string]$Text)
    if (-not $Text -or -not $Text.Trim()) { return $null }
    try { return ($Text | ConvertFrom-Json) } catch { return $null }
}

function Get-FgBrief {
    param([string]$Text)
    if (-not $Text) { return '' }
    if ($Text.Length -gt 400) { return $Text.Substring(0, 400) }
    return $Text
}

function Assert-FgAuthAndRemotes {
    param([object]$Remotes)
    if (-not $Remotes.Gitee) { throw '没有指向 gitee.com 的远端（git remote add gitee <url>）' }
    if (-not $Remotes.Github) { throw '没有指向 github.com 的远端（git remote add github <url>）' }
    $giteeToken = Get-FgToken -EnvVar 'GITEE_TOKEN' -HostName 'gitee.com'
    if (-not $giteeToken) { throw '未找到 Gitee 令牌：设环境变量 GITEE_TOKEN，或写进 ~/.git-credentials' }
    $githubToken = Get-FgToken -EnvVar 'GITHUB_TOKEN' -HostName 'github.com'
    if (-not $githubToken) { throw '未找到 GitHub 令牌：设环境变量 GITHUB_TOKEN，或写进 ~/.git-credentials' }
    # 先调 API 验令牌与仓库访问，失败就不动本地仓库
    $gr = Invoke-FgHttp -Method 'GET' -Url ("https://gitee.com/api/v5/repos/{0}/{1}?access_token={2}" -f $Remotes.Gitee.Owner, $Remotes.Gitee.Repo, [Uri]::EscapeDataString($giteeToken)) -Accept 'application/json'
    if ($gr.Code -ne 200) {
        throw ("Gitee 令牌校验失败或仓库不可访问（HTTP {0}）：{1}" -f $gr.Code, (Get-FgBrief $gr.Text))
    }
    $hr = Invoke-FgHttp -Method 'GET' -Url ("https://api.github.com/repos/{0}/{1}" -f $Remotes.Github.Owner, $Remotes.Github.Repo) -Headers @{ Authorization = ('token ' + $githubToken) } -Accept 'application/vnd.github+json'
    if ($hr.Code -ne 200) {
        throw ("GitHub 令牌校验失败或仓库不可访问（HTTP {0}）：{1}" -f $hr.Code, (Get-FgBrief $hr.Text))
    }
    return [pscustomobject]@{ GiteeToken = $giteeToken; GithubToken = $githubToken }
}

function Assert-FgTagAbsent {
    param([string]$Tag, [object]$Remotes)
    $lt = Invoke-FgGit @('tag', '--list', $Tag)
    if ($lt.Out) {
        throw ("本地已存在 tag {0}：要发新版本先把码表升到新版本号；要重发请先删旧 tag（git tag -d {0}）" -f $Tag)
    }
    foreach ($remote in @($Remotes.Gitee, $Remotes.Github)) {
        $rt = Invoke-FgGit @('ls-remote', '--tags', $remote.Name, ("refs/tags/{0}" -f $Tag))
        if ($rt.Code -ne 0) { throw ("访问远端 {0} 失败：{1}" -f $remote.Name, $rt.Out) }
        if ($rt.Out) { throw ("远端 {0} 已存在 tag {1}，本次发布终止" -f $remote.Name, $Tag) }
    }
}

function Push-FgTag {
    param([string]$Tag, [object]$Remote)
    Write-Host ("[推送] git push {0} {1} ..." -f $Remote.Name, $Tag)
    $r = Invoke-FgGit @('push', $Remote.Name, $Tag)
    if ($r.Code -ne 0) { throw ("推送 tag {0} 到 {1} 失败：{2}" -f $Tag, $Remote.Name, $r.Out) }
}

function Push-FgBranch {
    # 同步推当前分支到远端：只推 tag 不推分支的话，网页上仓库看起来是空的/无分支
    param([object]$Remote)
    $branch = (Invoke-FgGit @('rev-parse', '--abbrev-ref', 'HEAD')).Out.Trim()
    if (-not $branch -or $branch -eq 'HEAD') { $branch = 'main' }
    Write-Host ("[推送] git push {0} {1} ..." -f $Remote.Name, $branch)
    $r = Invoke-FgGit @('push', $Remote.Name, ("refs/heads/{0}:refs/heads/{0}" -f $branch))
    if ($r.Code -ne 0) { throw ("推送分支 {0} 到 {1} 失败：{2}" -f $branch, $Remote.Name, $r.Out) }
}

# ---- Release 发布（Gitee 优先，再 GitHub；可重复执行：已有 Release 沿用并更新说明，已有附件跳过） ----

function Publish-FgGitee {
    param([string]$Version, [object]$Remote, [string]$Token, [string[]]$ZipPaths, [string]$Notes, [switch]$ReplaceAssets)
    $tag = "v$Version"
    $api = "https://gitee.com/api/v5/repos/{0}/{1}" -f $Remote.Owner, $Remote.Repo
    $esc = [Uri]::EscapeDataString($Token)

    Write-Host ("[Gitee] 发布 Release {0} ..." -f $tag)
    $branch = (Invoke-FgGit @('rev-parse', '--abbrev-ref', 'HEAD')).Out.Trim()
    if (-not $branch -or $branch -eq 'HEAD') { $branch = 'main' }
    $releaseName = $tag
    if ($ReplaceAssets) {
        # Gitee 删单个附件接口会 500：改为删整个 Release 后按原 tag / 名称 / 正文重建，再全量重传
        $exResp = Invoke-FgHttp -Method 'GET' -Url ("$api/releases/tags/{0}?access_token={1}" -f [Uri]::EscapeDataString($tag), $esc)
        $ex = ConvertFrom-FgJson $exResp.Text
        if ($exResp.Code -ne 200 -or -not $ex -or -not $ex.id) { throw ("Gitee 上找不到 Release {0}，无法原地覆盖（HTTP {1}）" -f $tag, $exResp.Code) }
        if (-not $Notes) { $Notes = [string]$ex.body }
        if ($ex.name) { $releaseName = [string]$ex.name }
        $delR = Invoke-FgHttp -Method 'DELETE' -Url ("$api/releases/$($ex.id)?access_token=$esc")
        if ($delR.Code -lt 200 -or $delR.Code -ge 300) { throw ("删除 Gitee 旧 Release {0}（id={1}）失败，HTTP {2}：{3}" -f $tag, $ex.id, $delR.Code, (Get-FgBrief $delR.Text)) }
    }
    $form = @(
        ('access_token=' + $esc),
        ('tag_name=' + [Uri]::EscapeDataString($tag)),
        ('target_commitish=' + [Uri]::EscapeDataString($branch)),
        ('name=' + [Uri]::EscapeDataString($releaseName)),
        ('body=' + [Uri]::EscapeDataString($Notes))
    ) -join '&'
    $bodyBytes = [Text.Encoding]::UTF8.GetBytes($form)
    $r = Invoke-FgHttp -Method 'POST' -Url "$api/releases" -Body $bodyBytes -ContentType 'application/x-www-form-urlencoded; charset=UTF-8'
    $data = ConvertFrom-FgJson $r.Text
    $rid = $null
    if ($data) { $rid = $data.id }
    if (($r.Code -ne 200 -and $r.Code -ne 201) -or -not $rid) {
        $existResp = Invoke-FgHttp -Method 'GET' -Url ("$api/releases/tags/{0}?access_token={1}" -f [Uri]::EscapeDataString($tag), $esc)
        $exist = ConvertFrom-FgJson $existResp.Text
        if ($exist -and $exist.id) {
            $rid = $exist.id
            $state = '已存在，沿用'
        } else {
            throw ("Gitee 建 Release 失败，HTTP {0}：{1}" -f $r.Code, (Get-FgBrief $r.Text))
        }
    } else {
        $state = '已建'
    }

    # 已存在的 Release：同步更新名称与说明（更新日志），避免 Gitee / GitHub 两边正文不一致
    if ($state -ne '已建' -and -not $ReplaceAssets) {
        $patchForm = @(
            ('access_token=' + $esc),
            ('tag_name=' + [Uri]::EscapeDataString($tag)),
            ('name=' + [Uri]::EscapeDataString($tag)),
            ('body=' + [Uri]::EscapeDataString($Notes))
        ) -join '&'
        $patchBytes = [Text.Encoding]::UTF8.GetBytes($patchForm)
        $pr = Invoke-FgHttp -Method 'PATCH' -Url "$api/releases/$rid" -Body $patchBytes -ContentType 'application/x-www-form-urlencoded; charset=UTF-8'
        if ($pr.Code -ne 200) {
            throw ("更新 Gitee Release 说明失败，HTTP {0}：{1}" -f $pr.Code, (Get-FgBrief $pr.Text))
        }
        $state = '已存在，已更新说明'
    }

    $chk = Invoke-FgHttp -Method 'GET' -Url ("$api/releases/{0}?access_token={1}" -f $rid, $esc)
    $chkData = ConvertFrom-FgJson $chk.Text
    $existing = @{}
    if ($chkData -and $chkData.assets) {
        foreach ($a in @($chkData.assets)) { $existing[[string]$a.name] = [string]$a.id }
    }

    $uploaded = 0; $skipped = 0; $replaced = 0
    foreach ($zipPath in $ZipPaths) {
        $fileName = Split-Path -Leaf $zipPath
        if ($existing.ContainsKey($fileName)) {
            if ($ReplaceAssets) {
                $del = Invoke-FgHttp -Method 'DELETE' -Url ("$api/releases/$rid/attach_files/$($existing[$fileName])?access_token=$esc")
                if ($del.Code -lt 200 -or $del.Code -ge 300) { throw ("删除 Gitee 旧附件 {0} 失败，HTTP {1}：{2}" -f $fileName, $del.Code, (Get-FgBrief $del.Text)) }
                $existing.Remove($fileName)
                $replaced++
            } else {
                $skipped++
                continue
            }
        }
        $fileBytes = [IO.File]::ReadAllBytes($zipPath)
        $boundary = 'FuGuiBoundary' + [Guid]::NewGuid().ToString('N')
        $ms = New-Object IO.MemoryStream
        $pre = "--$boundary`r`nContent-Disposition: form-data; name=`"access_token`"`r`n`r`n$Token`r`n--$boundary`r`nContent-Disposition: form-data; name=`"file`"; filename=`"$fileName`"`r`nContent-Type: application/octet-stream`r`n`r`n"
        $preBytes = [Text.Encoding]::UTF8.GetBytes($pre)
        $ms.Write($preBytes, 0, $preBytes.Length)
        $ms.Write($fileBytes, 0, $fileBytes.Length)
        $sufBytes = [Text.Encoding]::UTF8.GetBytes("`r`n--$boundary--`r`n")
        $ms.Write($sufBytes, 0, $sufBytes.Length)
        $mp = $ms.ToArray()
        $ms.Dispose()
        $up = Invoke-FgHttp -Method 'POST' -Url ("$api/releases/{0}/attach_files" -f $rid) -Body $mp -ContentType ("multipart/form-data; boundary=" + $boundary)
        if ($up.Code -ne 200 -and $up.Code -ne 201) {
            throw ("上传 {0} 到 Gitee 失败，HTTP {1}：{2}" -f $fileName, $up.Code, (Get-FgBrief $up.Text))
        }
        $uploaded++
        $existing[$fileName] = $true
    }
    Write-Host ("[Gitee] Release {0} {1}（id={2}）；附件 {3} 个：新传 {4}、替换 {5}、跳过 {6}" -f $tag, $state, $rid, $ZipPaths.Count, $uploaded, $replaced, $skipped)
}

function Publish-FgGithub {
    param([string]$Version, [object]$Remote, [string]$Token, [string[]]$ZipPaths, [string]$Notes, [switch]$ReplaceAssets)
    $tag = "v$Version"
    $api = "https://api.github.com/repos/{0}/{1}" -f $Remote.Owner, $Remote.Repo
    $accept = 'application/vnd.github+json'
    $headers = @{ Authorization = ('token ' + $Token); 'X-GitHub-Api-Version' = '2022-11-28' }

    Write-Host ("[GitHub] 发布 Release {0} ..." -f $tag)
    $payload = @{ tag_name = $tag; name = $tag; body = $Notes } | ConvertTo-Json -Depth 5
    $payloadBytes = [Text.Encoding]::UTF8.GetBytes($payload)
    $r = Invoke-FgHttp -Method 'POST' -Url "$api/releases" -Body $payloadBytes -ContentType 'application/json; charset=UTF-8' -Accept $accept -Headers $headers
    $data = ConvertFrom-FgJson $r.Text
    $rid = $null
    if ($data) { $rid = $data.id }
    if (($r.Code -ne 200 -and $r.Code -ne 201) -or -not $rid) {
        $existResp = Invoke-FgHttp -Method 'GET' -Url ("$api/releases/tags/{0}" -f [Uri]::EscapeDataString($tag)) -Accept $accept -Headers $headers
        $exist = ConvertFrom-FgJson $existResp.Text
        if ($existResp.Code -eq 200 -and $exist -and $exist.id) {
            $rid = $exist.id
            $state = '已存在，沿用'
            $relUrl = $exist.html_url
        } else {
            throw ("GitHub 建 Release 失败，HTTP {0}：{1}`n      已经发过同一个 tag 的话，先在网页删掉那个 Release 再重跑。" -f $r.Code, (Get-FgBrief $r.Text))
        }
    } else {
        $state = '已建'
        $relUrl = $data.html_url
    }

    # 已存在的 Release：同步更新名称与说明（更新日志），避免 Gitee / GitHub 两边正文不一致
    if ($state -ne '已建' -and -not $ReplaceAssets) {
        $patchPayload = @{ name = $tag; body = $Notes } | ConvertTo-Json -Depth 5
        $patchBytes = [Text.Encoding]::UTF8.GetBytes($patchPayload)
        $pr = Invoke-FgHttp -Method 'PATCH' -Url "$api/releases/$rid" -Body $patchBytes -ContentType 'application/json; charset=UTF-8' -Accept $accept -Headers $headers
        if ($pr.Code -ne 200) {
            throw ("更新 GitHub Release 说明失败，HTTP {0}：{1}" -f $pr.Code, (Get-FgBrief $pr.Text))
        }
        $state = '已存在，已更新说明'
    }

    $listResp = Invoke-FgHttp -Method 'GET' -Url ("$api/releases/{0}/assets" -f $rid) -Accept $accept -Headers $headers
    $existing = @{}
    $assets = ConvertFrom-FgJson $listResp.Text
    if ($assets) { foreach ($a in @($assets)) { $existing[[string]$a.name] = [string]$a.id } }

    $uploaded = 0; $skipped = 0; $replaced = 0
    foreach ($zipPath in $ZipPaths) {
        $fileName = Split-Path -Leaf $zipPath
        if ($existing.ContainsKey($fileName)) {
            if ($ReplaceAssets) {
                $del = Invoke-FgHttp -Method 'DELETE' -Url ("$api/releases/assets/$($existing[$fileName])") -Accept $accept -Headers $headers
                if ($del.Code -lt 200 -or $del.Code -ge 300) { throw ("删除 GitHub 旧附件 {0} 失败，HTTP {1}：{2}" -f $fileName, $del.Code, (Get-FgBrief $del.Text)) }
                $existing.Remove($fileName)
                $replaced++
            } else {
                $skipped++
                continue
            }
        }
        $fileBytes = [IO.File]::ReadAllBytes($zipPath)
        $upUrl = "https://uploads.github.com/repos/{0}/{1}/releases/{2}/assets?name={3}" -f $Remote.Owner, $Remote.Repo, $rid, [Uri]::EscapeDataString($fileName)
        $up = Invoke-FgHttp -Method 'POST' -Url $upUrl -Body $fileBytes -ContentType 'application/octet-stream' -Accept $accept -Headers $headers
        if ($up.Code -ne 200 -and $up.Code -ne 201) {
            throw ("上传 {0} 到 GitHub 失败，HTTP {1}：{2}" -f $fileName, $up.Code, (Get-FgBrief $up.Text))
        }
        $uploaded++
        $existing[$fileName] = $true
    }
    $urlPart = ''
    if ($relUrl) { $urlPart = ' → ' + $relUrl }
    Write-Host ("[GitHub] Release {0} {1}（id={2}）；附件 {3} 个：新传 {4}、替换 {5}、跳过 {6}{7}" -f $tag, $state, $rid, $ZipPaths.Count, $uploaded, $replaced, $skipped, $urlPart)
}

function New-FgReleaseNotes {
    # Release 说明（更新日志），按平台各生成一份（Gitee 说明只链 Gitee 附件、GitHub 说明只链 GitHub 附件）：
    #   开头是「下载」表：每组一行「拼音键位方案 | 压缩包 | 下载」，下载链接直指本平台的 Release 附件直链
    #   （.../releases/download/v<版本>/<压缩包名>），点一下即下载，不用翻页面底部的附件列表；
    #   有更新内容（Changelog 非空）→ 表后多一节「更新内容」；没有 → 只有下载表与包内容说明。
    param([string]$Version, [object[]]$Packages, [string[]]$Changelog = @(), [object]$Remote)
    if (-not $Remote -or -not $Remote.Owner -or -not $Remote.Repo) {
        throw 'New-FgReleaseNotes 需要 Remote（含 Owner / Repo / Host）才能生成附件直链'
    }
    $hostName = 'github.com'
    if ($Remote.Host -eq 'gitee') { $hostName = 'gitee.com' }
    $urlBase = "https://{0}/{1}/{2}/releases/download/v{3}/" -f $hostName, $Remote.Owner, $Remote.Repo, $Version
    $lines = @()
    $lines += "富贵码 v$Version"
    $lines += ''
    $lines += '单字辅助码表：按「第一眼」拆成首块 + 尾块，各取 1 位（两码制），覆盖通用规范汉字表 8105 字；基准键位为小鹤双拼（zh→V、ch→I、sh→U）。'
    $lines += ''
    $lines += '## 下载'
    $lines += ''
    $lines += '点击「下载」直接获取对应压缩包，无需再翻页面底部的附件列表。按声母键位分组、分开压缩，同键位的拼音键位方案共用一包（按常见使用热度排序）：'
    $lines += ''
    $lines += '| 拼音键位方案 | 压缩包 | 下载 |'
    $lines += '| --- | --- | --- |'
    foreach ($p in $Packages) {
        $memberNames = Format-FgGroupMembers $p.Group
        $url = $urlBase + [Uri]::EscapeDataString($p.ZipName)
        $lines += ("| {0} | {1} | [下载]({2}) |" -f $memberNames, $p.ZipName, $url)
    }
    $lines += ''
    $lines += '每个拼音键位方案包只带本组的 码表（大写带 # 文件头，万象 PRO / 其它平台）、aux_code（小写纯数据，rime-lua-aux-code 等）、三列拆解提示、用户手册-拆字查询表、说明.txt 与一个无后缀空白标记文件（多方案组以 -通用 结尾，单方案组就是方案名）；README、使用说明等文档与脚本留在仓库，不随包复制、不单独出文档包。'
    if ($Changelog -and $Changelog.Count -gt 0) {
        $lines += ''
        $lines += '## 更新内容'
        $lines += ''
        foreach ($c in $Changelog) { $lines += $c }
    }
    $lines += ''
    $lines += '发布阶段产物；对外分发前请核对字表与底稿许可。'
    return ($lines -join "`n")
}

function Get-FgFormalZipSet {
    # 正式包名固定（不带时间戳）：FuGuiMa-v<版本>-<包内方案拼音>.zip（只含各声母组的方案包）
    param([string]$Version)
    $expected = @()
    foreach ($g in @(Get-FuguiSchemeGroups)) {
        $expected += (Get-FgZipName -Version $Version -Suffix '' -Group $g)
    }
    $have = @()
    $missing = @()
    foreach ($n in $expected) {
        $p = Join-Path $script:FgReleaseDir $n
        if (Test-Path -LiteralPath $p -PathType Leaf) { $have += $p } else { $missing += $n }
    }
    if ($have.Count -eq 0) { return @() }
    if ($missing.Count -gt 0) { throw ("release\ 下正式包不齐，缺：{0}" -f ($missing -join '、')) }
    return $have
}

function Get-FgPackagesFromZipSet {
    # 4) 只发布：把 release\ 里的正式 zip 反查回声母组，供 New-FgReleaseNotes 生成同一套说明
    param([string]$Version, [string[]]$ZipPaths)
    $groups = @(Get-FuguiSchemeGroups)
    $out = @()
    foreach ($z in $ZipPaths) {
        $leaf = Split-Path -Leaf $z
        $g = $null
        foreach ($cand in $groups) {
            if ((Get-FgZipName -Version $Version -Suffix '' -Group $cand) -eq $leaf) { $g = $cand; break }
        }
        if (-not $g) { throw ("release\ 里的包名对不上任何拼音键位方案组：{0}" -f $leaf) }
        $out += [pscustomobject]@{ ZipName = $leaf; ZipPath = $z; Group = $g }
    }
    return $out
}

function Confirm-FgPlan {
    param([string[]]$Lines)
    Write-Host ''
    foreach ($l in $Lines) { Write-Host $l }
    $yn = Read-FgInput '回车执行，其他任意键取消：'
    return ($yn -eq '')
}

# ---- 主流程 ------------------------------------------------------------------

function Invoke-FgMain {
    Initialize-FgConsole
    if ($ExtraArgs -and $ExtraArgs.Count -gt 0) {
        throw '这个脚本不收参数：直接跑起来，按屏幕上的 1/2/3/4 选。'
    }
    $verInfo = Get-FgVersionInfo
    $version = $verInfo.Version
    $required = @(Get-FgRequiredFiles -Version $version)
    $groups = @(Get-FuguiSchemeGroups)

    Write-Host '============================================================'
    Write-Host ("  富贵码 · 码表打包发布（版本 v{0}）" -f $version)
    Write-Host '============================================================'
    Write-Host ("  码表：{0}" -f (Get-FgRel $verInfo.Path))
    if ($verInfo.Count -gt 1) { Write-Host '  （码表目录里有多个版本，按版本号取最新）' }
    Write-Host ("  打包：按声母分组分开压缩（只出 {0} 个方案包），不合成一个大包，也不出文档包。" -f $groups.Count)
    Write-Host '  版本号取自码表文件名，脚本不改号；两个远端：Gitee（默认/先发）+ GitHub。'
    Write-Host ("  版本号按点分段、逐段整数比较（0.9 → 0.10 → 0.11，不按小数）；当前 v{0}，下一版为 v{1}。" -f $version, $verInfo.NextVersion)

    while ($true) {
        $mode = Read-FgMode

        # ---------- 1) 演练 ----------
        if ($mode -eq '1') {
            Show-FgDryRun -Version $version
            return
        }

        # ---------- 2) 只打包 ----------
        if ($mode -eq '2') {
            $stamp = Get-Date -Format $script:FgTsFmt
            $plan = Get-FgPlanLines -Version $version -Suffix $script:FgDevSuffix -HeadLines @(
                "将刷新派生码表并生成快照包（release/ 里的旧产物会先清空）：",
                ("  派生码表：{0} 个声母组（同键位合并）" -f $groups.Count),
                "  说明：不提交、不打 tag、不推送"
            )
            if (-not (Confirm-FgPlan -Lines $plan)) { Write-Host '已取消，什么都没改。'; return }
            $refreshed = @(Refresh-FgDerived -BasePath $verInfo.Path)
            Write-Host ("[刷新] 派生码表：{0} 个声母组 → {1}" -f $refreshed.Count, (Get-FgRel $script:FuguiDerivedDir))
            $res = @(New-FgPackages -Version $version -BasePath $verInfo.Path -RequiredFiles $required -Stamp $stamp)
            Write-Host '[完成] 快照包（未提交、未打 tag、未推送）：'
            Show-FgPackageResult -Packages $res
            return
        }

        # ---------- 4) 只发布（续跑） ----------
        if ($mode -eq '4') {
            Invoke-FgPublishExisting
            return
        }

        # ---------- 5) 原地覆盖附件（不升版本号、不动 tag、不改说明） ----------
        if ($mode -eq '5') {
            $tag = "v$version"
            $remotes = Get-FgRemotes
            $auth = Assert-FgAuthAndRemotes -Remotes $remotes
            $plan = Get-FgPlanLines -Version $version -Suffix '' -HeadLines @(
                ("原地覆盖 {0} 两边 Release 的同名附件（不升版本号、不动 tag、不改 Release 说明）：" -f $tag),
                ("  重新打包正式包 {0} 个 → 删旧同名附件 → 重传" -f $groups.Count)
            )
            $plan += ("  远端：gitee {0} / github {1}" -f $remotes.Gitee.Url, $remotes.Github.Url)
            if (-not (Confirm-FgPlan -Lines $plan)) { Write-Host '已取消，什么都没改。'; return }
            $refreshed = @(Refresh-FgDerived -BasePath $verInfo.Path)
            Write-Host ("[刷新] 派生码表：{0} 个声母组 → {1}" -f $refreshed.Count, (Get-FgRel $script:FuguiDerivedDir))
            $res = @(New-FgPackages -Version $version -BasePath $verInfo.Path -RequiredFiles $required -Stamp '' -Formal)
            Write-Host '[完成] 重打正式包：'
            Show-FgPackageResult -Packages $res
            $zips = @($res | ForEach-Object { $_.ZipPath })
            Publish-FgGitee -Version $version -Remote $remotes.Gitee -Token $auth.GiteeToken -ZipPaths $zips -Notes '' -ReplaceAssets
            Publish-FgGithub -Version $version -Remote $remotes.Github -Token $auth.GithubToken -ZipPaths $zips -Notes '' -ReplaceAssets
            Write-Host ("[完成] {0} 两边 Release 附件已原地覆盖（tag 未动、说明未改）" -f $tag)
            return
        }

        # ---------- 3) 定版并发布 ----------
        # tag / Release 名统一带 v 前缀（如 v0.10）；$version 本身是 0.10（取自 码表\富贵码-v<版本>.txt，v 是前缀），
        # 拼接时别再补 v，否则会变成 vv0.10。
        $tag = "v$version"
        $clean = Invoke-FgGit @('status', '--porcelain')
        # git 扫描不了某些未跟踪目录时会向 stderr 打 warning，和 stdout 合并后不该当成“工作区有改动”。
        $dirty = @($clean.Out -split "`n" | Where-Object { $_.Trim() -and $_ -notmatch '^warning: ' })
        if ($dirty.Count -gt 0) {
            throw ("工作区有未提交的改动，先提交或还原再发布：`n" + ($dirty -join "`n"))
        }
        $remotes = Get-FgRemotes
        $auth = Assert-FgAuthAndRemotes -Remotes $remotes
        Assert-FgTagAbsent -Tag $tag -Remotes $remotes
        Write-Host ("[检查] 工作区干净；远端 gitee={0}/{1}、github={2}/{3}；令牌可用；tag {4} 不存在。" -f $remotes.Gitee.Owner, $remotes.Gitee.Repo, $remotes.Github.Owner, $remotes.Github.Repo, $tag)

        $changelog = @(Read-FgChangelog)
        $stamp = Get-Date -Format $script:FgTsFmt
        $plan = Get-FgPlanLines -Version $version -Suffix '' -HeadLines @(
            ("将发布 {0}（tag {0}）到 Gitee（默认/先发）+ GitHub：" -f $tag),
            ("  派生码表：重新转化刷新 {0} 个声母组；步骤：打 tag → 打包 → 推 main 分支与 tag → 两边建 Release 传 zip" -f $groups.Count)
        )
        $plan += ("  远端：gitee {0} / github {1}" -f $remotes.Gitee.Url, $remotes.Github.Url)
        if ($changelog.Count -gt 0) { $plan += ("  更新内容：{0} 行，写进 Release 说明的「更新内容」一节" -f $changelog.Count) }
        else { $plan += '  更新内容：没填，Release 说明只有「下载」表（含每个压缩包的直接下载链接）' }
        if (-not (Confirm-FgPlan -Lines $plan)) { Write-Host '已取消，什么都没改。'; return }

        $tr = Invoke-FgGit @('tag', $tag)
        if ($tr.Code -ne 0) { throw ("打 tag {0} 失败：{1}" -f $tag, $tr.Out) }
        Write-Host ("[完成] 已打 tag {0}" -f $tag)

        try {
            $refreshed = @(Refresh-FgDerived -BasePath $verInfo.Path)
            Write-Host ("[刷新] 派生码表：{0} 个声母组 → {1}" -f $refreshed.Count, (Get-FgRel $script:FuguiDerivedDir))
            $res = @(New-FgPackages -Version $version -BasePath $verInfo.Path -RequiredFiles $required -Stamp $stamp -Formal)
        } catch {
            $null = Invoke-FgGit @('tag', '-d', $tag)
            throw ("打包失败（已撤回本地 tag {0}）：{1}" -f $tag, $_.Exception.Message)
        }
        Write-Host '[完成] 正式包：'
        Show-FgPackageResult -Packages $res
        $zips = @($res | ForEach-Object { $_.ZipPath })
        # 两边各生成一份说明：Gitee 说明里的下载链接指向 Gitee、GitHub 说明里的指向 GitHub
        $notesGitee = New-FgReleaseNotes -Version $version -Packages $res -Changelog $changelog -Remote $remotes.Gitee
        $notesGithub = New-FgReleaseNotes -Version $version -Packages $res -Changelog $changelog -Remote $remotes.Github
        try {
            Push-FgBranch -Remote $remotes.Gitee
            Push-FgBranch -Remote $remotes.Github
            Push-FgTag -Tag $tag -Remote $remotes.Gitee
            Push-FgTag -Tag $tag -Remote $remotes.Github
            Publish-FgGitee -Version $version -Remote $remotes.Gitee -Token $auth.GiteeToken -ZipPaths $zips -Notes $notesGitee
            Publish-FgGithub -Version $version -Remote $remotes.Github -Token $auth.GithubToken -ZipPaths $zips -Notes $notesGithub
        } catch {
            Write-Host ''
            Write-Host ("[提示] 本地 tag {0} 与 {1} 个正式包已留在 release/；修好问题后可选 4) 只发布 继续。" -f $tag, $res.Count)
            throw
        }
        Write-Host ''
        Write-Host ("[完成] 全部完成：tag {0} 已推到 gitee + github，两边 Release 已建并上传 {1} 个 zip" -f $tag, $res.Count)
        return
    }
}

# 4) 只发布（续跑用）：release/ 里已有整套正式包、本地 tag 已在时，只推 tag + 建 Release

function Invoke-FgPublishExisting {
    $verInfo = Get-FgVersionInfo
    $version = $verInfo.Version
    $tag = "v$version"
    $zipSet = @(Get-FgFormalZipSet -Version $version)
    if ($zipSet.Count -eq 0) {
        throw ("release\ 下没有整套正式包（FuGuiMa-v{0}-*.zip）；正式包由 3) 定版并发布 生成" -f $version)
    }
    $lt = Invoke-FgGit @('tag', '--list', $tag)
    if (-not $lt.Out) { throw ("本地没有 tag {0}；先走 3) 定版并发布" -f $tag) }
    $remotes = Get-FgRemotes
    $auth = Assert-FgAuthAndRemotes -Remotes $remotes
    $total = (@($zipSet) | ForEach-Object { (Get-Item -LiteralPath $_).Length } | Measure-Object -Sum).Sum
    $changelog = @(Read-FgChangelog)
    $plan = @(
        ("将把 main 分支、已有 tag {0} 与 {1} 个正式包（{2:N1} KB）推到 Gitee（默认/先发）+ GitHub 并建 Release：" -f $tag, $zipSet.Count, ($total / 1024)),
        ("  包：{0}" -f (Get-FgGroupBrief)),
        ("  远端：gitee {0} / github {1}；已建 Release 会沿用并更新说明（更新日志）、同名附件跳过，可重复执行" -f $remotes.Gitee.Url, $remotes.Github.Url)
    )
    if ($changelog.Count -gt 0) { $plan += ("  更新内容：{0} 行，写进 Release 说明的「更新内容」一节" -f $changelog.Count) }
    else { $plan += '  更新内容：没填，Release 说明只有「下载」表（含每个压缩包的直接下载链接）' }
    if (-not (Confirm-FgPlan -Lines $plan)) { Write-Host '已取消，什么都没改。'; return }
    $pkgs = @(Get-FgPackagesFromZipSet -Version $version -ZipPaths $zipSet)
    # 两边各生成一份说明：Gitee 说明里的下载链接指向 Gitee、GitHub 说明里的指向 GitHub
    $notesGitee = New-FgReleaseNotes -Version $version -Packages $pkgs -Changelog $changelog -Remote $remotes.Gitee
    $notesGithub = New-FgReleaseNotes -Version $version -Packages $pkgs -Changelog $changelog -Remote $remotes.Github
    Push-FgBranch -Remote $remotes.Gitee
    Push-FgBranch -Remote $remotes.Github
    Push-FgTag -Tag $tag -Remote $remotes.Gitee
    Push-FgTag -Tag $tag -Remote $remotes.Github
    Publish-FgGitee -Version $version -Remote $remotes.Gitee -Token $auth.GiteeToken -ZipPaths $zipSet -Notes $notesGitee
    Publish-FgGithub -Version $version -Remote $remotes.Github -Token $auth.GithubToken -ZipPaths $zipSet -Notes $notesGithub
    Write-Host ("[完成] 已推送并发布：{0}（{1} 个正式包）" -f $tag, $zipSet.Count)
}

function Wait-FgExit {
    # 直接运行/双击时停住，避免窗口一闪而过看不到结果或错误；-NoPause / FUGUI_NO_PAUSE / 非交互重定向时不阻塞
    if ($NoPause -or $env:FUGUI_NO_PAUSE) { return }
    try {
        if ([Console]::IsInputRedirected) { return }
        Write-Host ''
        Write-Host '按任意键退出...'
        [void][Console]::ReadKey($true)
    } catch { }
}

if ($MyInvocation.InvocationName -ne '.') {
    $code = 0
    try {
        Invoke-FgMain
    } catch {
        $code = 1
        Write-Host ("[失败] " + $_.Exception.Message) -ForegroundColor Red
        [Console]::Error.WriteLine("[失败] " + $_.Exception.Message)
    }
    Wait-FgExit
    exit $code
}
