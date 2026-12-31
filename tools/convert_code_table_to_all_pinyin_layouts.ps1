# -*- coding: utf-8 -*-
<#
富贵码 · 双拼 / 全拼键位转换（工程辅助脚本 · 交互式）

何时用：基准小鹤码表（码表\富贵码-v<版本>.txt）改动后必须跑 -All 刷新 派生码表\，并用 -Check 校验一致；
发布脚本打包前也会调用它。只读基准码表，只写 派生码表\，不改基准表。

用途：
  富贵码的码表字母来自「块的名称声母」，基准键位是小鹤双拼：
    zh → V，ch → I，sh → U（其余声母、零声母首字母就是它自己的字母）。
  换成别的双拼方案或全拼时，声母键位约定不同（比如智能ABC 的 zh/ch/sh 是 A/E/V，
  紫光是 U/A/I，拼音加加是 V/U/I，汉心龙与乱序17 连其它声母也换键位，
  全拼取声母首字母 z/c/s）。
  本脚本只把码表里的字母按目标方案的声母键位对调；拆字、取码、行列顺序与
  优先级完全不变。输出是独立的派生码表，不改原表。

定位：
  这是工程里的辅助脚本（和 rebuild / validate / eval 并列），不是打包发布专用。
  生成好的各声母组码表统一存放在仓库根目录的 派生码表\ 下（入库追踪）：
    派生码表\富贵码-v<版本>-<所有适配方案中文名>.txt
    多方案共用的组以 -通用 结尾；只有一个方案的组就是方案名本身，不带 -通用：
      富贵码-v0.10-小鹤-自然码-微软-搜狗-国标-蓝天-万象-自然龙-通用.txt
      富贵码-v0.10-全拼.txt、富贵码-v0.10-智能ABC.txt …
  打包发布（tools\package_and_publish_release_to_gitee_and_github.ps1）时会重新调用这里的转换刷新 派生码表\，再按声母组分别打包。

用法：
  pwsh -File tools/convert_code_table_to_all_pinyin_layouts.ps1
      不带参数：进交互菜单。可选单个方案 → 看映射预演 → 确认后写到 派生码表\；
      也可输入 a 一次刷新全部内置方案。
  pwsh -File tools/convert_code_table_to_all_pinyin_layouts.ps1 -List
      只列出内置方案与键位。
  pwsh -File tools/convert_code_table_to_all_pinyin_layouts.ps1 -All
      非交互刷新 派生码表\ 里全部内置方案（打包发布也走这一步）。
  pwsh -File tools/convert_code_table_to_all_pinyin_layouts.ps1 -Check
      只读校验：用当前基准码表重算各声母组预期内容，与 派生码表\ 现文件比对；
      一致 exit 0，有缺失/不一致/多余文件则逐组列出并 exit 1（不写文件）。
  pwsh -File tools/convert_code_table_to_all_pinyin_layouts.ps1 -Target 全拼
      只转一个方案，默认写到 派生码表\富贵码-v<版本>-全拼.txt（多方案组才带 -通用，如 …-自然龙-通用.txt）。
  pwsh -File tools/convert_code_table_to_all_pinyin_layouts.ps1 -Target 智能ABC -OutputPath D:\out\fugui-abc.txt -Force

说明：
  - 源表固定按小鹤键位（V=zh、I=ch、U=sh）解读；重复转换请始终从原表转，
    不要拿已经转过的文件再转。
  - 键位对照取自万象 PRO 的 wanxiang_algebra.yaml）。
  - 本脚本也被 tools\package_and_publish_release_to_gitee_and_github.ps1 点源复用（Get-FuguiSchemes / Build-FuguiAllDerived /
    Convert-FuguiTable / Convert-FuguiChaifen3 / Convert-FuguiBlockTable / Convert-FuguiPlainLower）。
#>
[CmdletBinding()]
param(
    [string]$Target = '',
    [string]$InputPath = '',
    [string]$OutputPath = '',
    [switch]$Force,
    [switch]$Quiet,
    [switch]$List,
    [switch]$All,
    [switch]$Check,
    [switch]$NoPause
)

# ---- 路径 --------------------------------------------------------------------

$script:FuguiToolsDir = $PSScriptRoot
if (-not $script:FuguiToolsDir) { $script:FuguiToolsDir = Split-Path -Parent $MyInvocation.MyCommand.Path }
if (-not $script:FuguiRoot) { $script:FuguiRoot = Split-Path -Parent $script:FuguiToolsDir }
$script:FuguiTableDir = Join-Path $script:FuguiRoot '码表'
$script:FuguiDerivedDir = Join-Path $script:FuguiRoot '派生码表'
$script:FuguiAuxBase = 'fuguima'

function Get-FuguiRelPath {
    param([string]$Path)
    $p = [IO.Path]::GetFullPath($Path)
    $root = [IO.Path]::GetFullPath($script:FuguiRoot).TrimEnd('\') + '\'
    if ($p.StartsWith($root, [StringComparison]::OrdinalIgnoreCase)) { return $p.Substring($root.Length) }
    return $p
}

function ConvertTo-FuguiVersionParts {
    # 版本号按点分段、每段当整数：0.9 → @(0,9)、0.10 → @(0,10)、0.11 → @(0,11)。
    # 不按小数算（0.10 不是 0.1，也不是 0.9 + 0.1）。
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

function Compare-FuguiVersion {
    # 逐段整数比较：返回 1（A 更新）、-1（A 更旧）、0（相同）；短的一段按 0 补齐
    param([string]$A, [string]$B)
    $pa = @(ConvertTo-FuguiVersionParts $A)
    $pb = @(ConvertTo-FuguiVersionParts $B)
    $n = [Math]::Max($pa.Count, $pb.Count)
    for ($i = 0; $i -lt $n; $i++) {
        $x = 0; if ($i -lt $pa.Count) { $x = $pa[$i] }
        $y = 0; if ($i -lt $pb.Count) { $y = $pb[$i] }
        if ($x -gt $y) { return 1 }
        if ($x -lt $y) { return -1 }
    }
    return 0
}

function Get-FuguiBaseTablePath {
    $dir = $script:FuguiTableDir
    $hits = @()
    if (Test-Path -LiteralPath $dir -PathType Container) {
        foreach ($f in (Get-ChildItem -LiteralPath $dir -File)) {
            if ($f.Name -match '^富贵码-v(\d+(?:\.\d+)*)\.txt$') {
                $hits += [pscustomobject]@{ Version = $matches[1]; Path = $f.FullName }
            }
        }
    }
    if ($hits.Count -eq 0) { throw "找不到码表：$dir\富贵码-v<版本>.txt" }
    $best = $hits[0]
    foreach ($h in $hits) {
        if ((Compare-FuguiVersion $h.Version $best.Version) -gt 0) { $best = $h }
    }
    return $best.Path
}

# ---- 方案表 ------------------------------------------------------------------
# 语义键：声母（含零声母首字母 a/e/o）共 26 个：
#   a b c d e f g h j k l m n o p q r s t w x y z + zh ch sh
# 小鹤键位（源码表字母）→ 语义：V=zh，I=ch，U=sh，其余字母就是它自己的声母/首字母。
# 目标方案的 Map：语义 → 目标键字母（大写）。

$script:FuguiSemanticOrder = @('zh', 'ch', 'sh', 'a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'j', 'k', 'l', 'm', 'n', 'o', 'p', 'q', 'r', 's', 't', 'w', 'x', 'y', 'z')

function Get-FuguiSourceKey {
    param([string]$Sem)
    if ($Sem -eq 'zh') { return 'V' }
    if ($Sem -eq 'ch') { return 'I' }
    if ($Sem -eq 'sh') { return 'U' }
    return $Sem.ToUpperInvariant()
}

function New-FuguiScheme {
    param(
        [string]$Key,
        [string]$Short,
        [string]$Name,
        [string]$Zh,
        [string]$Ch,
        [string]$Sh,
        [hashtable]$Extra = @{},
        [string]$Note = '',
        [int]$Rank = 999,
        [string]$Pinyin = ''
    )
    $map = @{}
    foreach ($c in @('a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'j', 'k', 'l', 'm', 'n', 'o', 'p', 'q', 'r', 's', 't', 'w', 'x', 'y', 'z')) {
        $map[$c] = $c.ToUpperInvariant()
    }
    $zhU = $Zh.ToUpperInvariant()
    $chU = $Ch.ToUpperInvariant()
    $shU = $Sh.ToUpperInvariant()
    $map['zh'] = $zhU
    $map['ch'] = $chU
    $map['sh'] = $shU
    foreach ($k in $Extra.Keys) { $map[$k] = ([string]$Extra[$k]).ToUpperInvariant() }
    return [pscustomobject]@{
        Key = $Key
        Short = $Short
        Name = $Name
        Zh = $zhU
        Ch = $chU
        Sh = $shU
        Map = $map
        Note = $Note
        Rank = $Rank
        Pinyin = $Pinyin
    }
}

function Get-FuguiBaseMap {
    # 基准（小鹤）键位：zh→V、ch→I、sh→U，其余声母/零声母首字母不变
    return (New-FuguiScheme -Key 'xiaohe' -Short '小鹤' -Name '小鹤双拼' -Zh 'V' -Ch 'I' -Sh 'U').Map
}

function Get-FuguiSchemes {
    # Rank 决定「按常见使用热度」的排序：小鹤系一组排最前，其后 全拼 / 智能ABC / 紫光 /
    # 拼音加加 / 大牛 / 首道 / 乱序17 / 汉心龙；同键位的方案 Rank 相邻，归到同一组。
    if ($script:FuguiSchemeList) { return $script:FuguiSchemeList }
    $list = @()
    $list += New-FuguiScheme -Key 'xiaohe' -Short '小鹤' -Name '小鹤双拼' -Zh 'V' -Ch 'I' -Sh 'U' -Rank 10 -Pinyin 'XiaoHe' -Note '基准键位（zh→v ch→i sh→u）；原表就是它，派生里是同键位副本'
    $list += New-FuguiScheme -Key 'ziranma' -Short '自然码' -Name '自然码双拼' -Zh 'V' -Ch 'I' -Sh 'U' -Rank 11 -Pinyin 'ZiRanMa' -Note '与小鹤同键位（zh→v ch→i sh→u），字母不用改'
    $list += New-FuguiScheme -Key 'microsoft' -Short '微软' -Name '微软双拼' -Zh 'V' -Ch 'I' -Sh 'U' -Rank 12 -Pinyin 'WeiRuan' -Note '与小鹤同键位，字母不用改'
    $list += New-FuguiScheme -Key 'sogou' -Short '搜狗' -Name '搜狗双拼' -Zh 'V' -Ch 'I' -Sh 'U' -Rank 13 -Pinyin 'SouGou' -Note '与小鹤同键位，字母不用改'
    $list += New-FuguiScheme -Key 'guobiao' -Short '国标' -Name '国标双拼' -Zh 'V' -Ch 'I' -Sh 'U' -Rank 14 -Pinyin 'GuoBiao' -Note '与小鹤同键位，字母不用改'
    $list += New-FuguiScheme -Key 'lantian' -Short '蓝天' -Name '蓝天双拼' -Zh 'V' -Ch 'I' -Sh 'U' -Rank 15 -Pinyin 'LanTian' -Note '与小鹤同键位，字母不用改'
    $list += New-FuguiScheme -Key 'wanxiang' -Short '万象' -Name '万象双拼' -Zh 'V' -Ch 'I' -Sh 'U' -Rank 16 -Pinyin 'WanXiang' -Note '与小鹤同键位，字母不用改'
    $list += New-FuguiScheme -Key 'ziranlong' -Short '自然龙' -Name '自然龙' -Zh 'V' -Ch 'I' -Sh 'U' -Rank 17 -Pinyin 'ZiRanLong' -Note '与小鹤同键位，字母不用改'
    $list += New-FuguiScheme -Key 'quanpin' -Short '全拼' -Name '全拼' -Zh 'Z' -Ch 'C' -Sh 'S' -Rank 20 -Pinyin 'QuanPin' -Note '声母取全拼首字母：zh→z ch→c sh→s；其余字母不变'
    $list += New-FuguiScheme -Key 'znabc' -Short '智能ABC' -Name '智能ABC双拼' -Zh 'A' -Ch 'E' -Sh 'V' -Rank 30 -Pinyin 'ZhiNengABC' -Note 'zh→a ch→e sh→v；其余字母不变'
    $list += New-FuguiScheme -Key 'ziguang' -Short '紫光' -Name '紫光双拼' -Zh 'U' -Ch 'A' -Sh 'I' -Rank 40 -Pinyin 'ZiGuang' -Note 'zh→u ch→a sh→i；其余字母不变（循环对调 V→U→I→A）'
    $list += New-FuguiScheme -Key 'pyjj' -Short '拼音加加' -Name '拼音加加双拼' -Zh 'V' -Ch 'U' -Sh 'I' -Rank 50 -Pinyin 'PinYinJiaJia' -Note 'zh→v ch→u sh→i；其余字母不变（ch/sh 对调）'
    $list += New-FuguiScheme -Key 'daniu' -Short '大牛' -Name '大牛双拼' -Zh 'O' -Ch 'I' -Sh 'U' -Rank 60 -Pinyin 'DaNiu' -Note 'zh→o ch→i sh→u；其余字母不变'
    $list += New-FuguiScheme -Key 'shoudao' -Short '首道' -Name '首道双拼' -Zh 'V' -Ch 'I' -Sh 'E' -Rank 70 -Pinyin 'ShouDao' -Note 'zh→v ch→i sh→e；其余字母不变'
    $list += New-FuguiScheme -Key 'luanxu17' -Short '乱序17' -Name '乱序17' -Zh 'Z' -Ch 'C' -Sh 'S' -Rank 80 -Pinyin 'LuanXu17' -Note 'zh→z ch→c sh→s；另改 c→f k→j p→h r→n s→m z→w，零声母 a/e/o→q' -Extra @{ 'c' = 'F'; 'k' = 'J'; 'p' = 'H'; 'r' = 'N'; 's' = 'M'; 'z' = 'W'; 'a' = 'Q'; 'e' = 'Q'; 'o' = 'Q' }
    $list += New-FuguiScheme -Key 'hanxinlong' -Short '汉心龙' -Name '汉心龙' -Zh 'K' -Ch 'S' -Sh 'T' -Rank 90 -Pinyin 'HanXinLong' -Note '全部声母换键位：zh→k ch→s sh→t，其余 23 个声母/零声母也各换一键（见映射预演）' -Extra @{ 'a' = 'Q'; 'b' = 'I'; 'c' = 'X'; 'd' = 'H'; 'e' = 'B'; 'f' = 'V'; 'g' = 'L'; 'h' = 'M'; 'j' = 'E'; 'k' = 'U'; 'l' = 'D'; 'm' = 'P'; 'n' = 'Y'; 'o' = 'R'; 'p' = 'W'; 'q' = 'A'; 'r' = 'F'; 's' = 'Z'; 't' = 'O'; 'w' = 'G'; 'x' = 'C'; 'y' = 'J'; 'z' = 'N' }
    $script:FuguiSchemeList = $list
    return $list
}

function Get-FuguiSchemeGroups {
    # 按「声母键位」把方案分组：键位完全相同的方案合成一个组（共用一张码表、一个压缩包），
    # 组按热度（组内最靠前方案的 Rank）排序；组对象：
    #   Key/Short/Name = 代表方案的；Scheme = 代表方案；Members = 同键位的全部方案；Rank。
    if ($script:FuguiGroupList) { return $script:FuguiGroupList }
    $schemes = @(Get-FuguiSchemes | Sort-Object Rank)
    $groups = @()
    $bySig = @{}
    foreach ($s in $schemes) {
        $sig = ''
        foreach ($sem in $script:FuguiSemanticOrder) { $sig += ([string]$s.Map[$sem]) + '|' }
        if (-not $bySig.ContainsKey($sig)) {
            $g = [pscustomobject]@{
                Key     = $s.Key
                Short   = $s.Short
                Name    = $s.Name
                Scheme  = $s
                Members = @()
                Rank    = $s.Rank
                SameKeys = (Test-FuguiSameKeys -Map $s.Map)
            }
            $bySig[$sig] = $g
            $groups += $g
        }
        $bySig[$sig].Members += $s
    }
    $groups = @($groups | Sort-Object Rank)
    $script:FuguiGroupList = $groups
    return $groups
}

function Find-FuguiSchemeGroup {
    # 输入组 Key / 简称 / 组名 / 组内任一方案名（如 微软、自然码）都能落到它所属的声母组；支持编号。
    param([string]$Name, [object[]]$Groups)
    $t = $Name.Trim()
    if ($t -match '^\d+$') {
        $i = [int]$t
        if ($i -ge 1 -and $i -le $Groups.Count) { return $Groups[$i - 1] }
        return $null
    }
    foreach ($g in $Groups) {
        if ($g.Key -ieq $t -or $g.Short -eq $t -or $g.Name -eq $t) { return $g }
        foreach ($m in $g.Members) {
            if ($m.Key -ieq $t -or $m.Short -eq $t -or $m.Name -eq $t) { return $g }
        }
    }
    return $null
}

function Get-FuguiMapDiffs {
    param([hashtable]$Map)
    $diffs = @()
    foreach ($sem in $script:FuguiSemanticOrder) {
        $from = Get-FuguiSourceKey $sem
        $to = [string]$Map[$sem]
        if ($from -ne $to) {
            $diffs += [pscustomobject]@{ Sem = $sem; From = $from; To = $to }
        }
    }
    return $diffs
}

function Test-FuguiSameKeys {
    # 目标方案与小鹤键位完全一致（自然码/微软/搜狗/国标/蓝天/万象双拼/自然龙）：
    # 数据行一字不用改，生成时只换个文件名/头部标注，不必逐行转换。
    param([hashtable]$Map)
    foreach ($sem in $script:FuguiSemanticOrder) {
        if ((Get-FuguiSourceKey $sem) -ne ([string]$Map[$sem])) { return $false }
    }
    return $true
}

function Format-FuguiMapDiffs {
    param($Diffs, [string]$Sep = '  ')
    $items = @()
    foreach ($d in $Diffs) { $items += ("{0}→{1}({2})" -f $d.From, $d.To, $d.Sem) }
    return ($items -join $Sep)
}

function Get-FuguiLetterSemantic {
    param([string]$Letter)
    $u = $Letter.ToUpperInvariant()
    if ($u -eq 'V') { return 'zh' }
    if ($u -eq 'I') { return 'ch' }
    if ($u -eq 'U') { return 'sh' }
    return $u.ToLowerInvariant()
}

function Convert-FuguiCode {
    param([string]$Code, [hashtable]$Map)
    if ($Code -notmatch '^[A-Za-z]{1,2}$') { throw "码格式不对（应为 1～2 位字母）：$Code" }
    $sb = New-Object System.Text.StringBuilder
    foreach ($ch in $Code.ToUpperInvariant().ToCharArray()) {
        $sem = Get-FuguiLetterSemantic ([string]$ch)
        if (-not $Map.ContainsKey($sem)) { throw "方案缺少声母「$sem」的键位" }
        [void]$sb.Append([string]$Map[$sem])
    }
    return $sb.ToString()
}

function New-FuguiCodeLookup {
    # 预生成 1～2 位大写字母码（26 + 676 = 702 个）的映射表，转换时每行只查一次哈希，
    # 不在逐行循环里反复拼 StringBuilder / 调函数（Windows PowerShell 5.1 下差别很大）。
    param([hashtable]$Map)
    $trans = @{}
    foreach ($a in 65..90) {
        $ch = [string][char]$a
        $sem = Get-FuguiLetterSemantic $ch
        if (-not $Map.ContainsKey($sem)) { throw "方案缺少声母「$sem」的键位" }
        $trans[$ch] = [string]$Map[$sem]
    }
    $lookup = @{}
    foreach ($a in 65..90) {
        $sa = [string][char]$a
        $ta = $trans[$sa]
        $lookup[$sa] = $ta
        foreach ($b in 65..90) {
            $sb = [string][char]$b
            $lookup[$sa + $sb] = $ta + $trans[$sb]
        }
    }
    return $lookup
}

# ---- 码表 / 提示 / 对照表 转换 ------------------------------------------------

function Convert-FuguiTable {
    param(
        [string]$SourcePath,
        [hashtable]$Map,
        [string]$OutputPath = '',
        [string]$SchemeLabel = '',
        [string]$SourceLabel = '',
        [switch]$NoWrite
    )
    if (-not (Test-Path -LiteralPath $SourcePath -PathType Leaf)) { throw "找不到源码表：$SourcePath" }
    $raw = [System.IO.File]::ReadAllText($SourcePath, [System.Text.Encoding]::UTF8)
    if ($raw.Length -eq 0) { throw "源码表是空文件：$SourcePath" }
    $nl = "`n"
    if ($raw.Contains("`r`n")) { $nl = "`r`n" }
    $lines = $raw -split [regex]::Escape($nl)
    $hasTrail = $false
    if ($lines.Length -gt 0 -and $lines[$lines.Length - 1] -eq '') {
        $hasTrail = $true
        $lines = $lines[0..($lines.Length - 2)]
    }
    $diffs = @(Get-FuguiMapDiffs -Map $Map)
    $diffText = Format-FuguiMapDiffs -Diffs $diffs -Sep ' '
    $headerExtra = @()
    if ($SchemeLabel) {
        if ($diffs.Count -gt 0) {
            $headerExtra += ("# 键位: {0}（{1}；源=小鹤双拼 zh→V ch→I sh→U）" -f $SchemeLabel, $diffText)
        } else {
            $headerExtra += ("# 键位: {0}（与小鹤双拼同键位，字母不变）" -f $SchemeLabel)
        }
    }
    $srcNote = $SourceLabel
    if (-not $srcNote) { $srcNote = Split-Path -Leaf $SourcePath }
    $headerExtra += ("# 转换: tools/convert_code_table_to_all_pinyin_layouts.ps1 ← {0}（派生文件，勿手改）" -f $srcNote)

    # 同键位方案：只换文件名 + 文件头标注，数据行原样搬过去（不逐行转）
    if (Test-FuguiSameKeys -Map $Map) {
        $mFirst = [regex]::Match($raw, '(?m)^(?!#)[^\r\n]')
        if (-not $mFirst.Success) { throw "源码表没有数据行：$SourcePath" }
        $dataPart = $raw.Substring($mFirst.Index)
        $dataLines = [regex]::Matches($dataPart, '(?m)^[^=\r\n]+=').Count
        if ($dataLines -eq 0) { throw "源码表没有数据行：$SourcePath" }
        $headerBlock = $raw.Substring(0, $mFirst.Index)
        if ($SchemeLabel -and $headerBlock -notmatch [regex]::Escape($SchemeLabel)) {
            $headerBlock = [regex]::Replace($headerBlock, '(?m)^(#\s*name:\s*)([^\r\n]+?)(\r?)$', ('$1$2（' + $SchemeLabel + '）$3'))
        }
        if ($headerBlock.Length -gt 0 -and -not $headerBlock.EndsWith($nl)) { $headerBlock += $nl }
        $text = $headerBlock + (($headerExtra -join $nl) + $nl) + $dataPart
        $single = [regex]::Matches($dataPart, '(?m)=[A-Z]\r?$').Count
        $double = [regex]::Matches($dataPart, '(?m)=[A-Z]{2}\r?$').Count
        if (-not $NoWrite -and $OutputPath) {
            $dir = Split-Path -Parent $OutputPath
            if ($dir -and -not (Test-Path -LiteralPath $dir)) { [void][System.IO.Directory]::CreateDirectory($dir) }
            [System.IO.File]::WriteAllText($OutputPath, $text, (New-Object System.Text.UTF8Encoding($false)))
        }
        return [pscustomobject]@{
            Text           = $text
            DataLines      = $dataLines
            ChangedLines   = 0
            ChangedLetters = 0
            TotalLetters   = ($single + 2 * $double)
            Samples        = @()
            Diffs          = @()
        }
    }

    $outLines = New-Object 'System.Collections.Generic.List[string]'
    $lookup = New-FuguiCodeLookup -Map $Map
    $dataLines = 0
    $changedLines = 0
    $changedLetters = 0
    $totalLetters = 0
    $samples = @()
    $headerOpen = $true
    foreach ($line in $lines) {
        if ($headerOpen -and ($line.StartsWith('#') -or $line.Trim() -eq '')) {
            if ($line.StartsWith('#') -and $SchemeLabel -and $line -match '^#\s*name:\s*(.+?)\s*$') {
                $nm = $matches[1]
                if ($nm -notmatch [regex]::Escape($SchemeLabel)) { $line = "# name: $nm（$SchemeLabel）" }
            }
            $outLines.Add($line)
            continue
        }
        if ($headerOpen) {
            foreach ($h in $headerExtra) { $outLines.Add($h) }
            $headerOpen = $false
        }
        if ($line.Trim() -eq '') { $outLines.Add($line); continue }
        if ($line.StartsWith('#')) { $outLines.Add($line); continue }
        $eq = $line.IndexOf('=')
        if ($eq -lt 1) { throw "码表行格式不对（应为 字=码）：$line" }
        $ch = $line.Substring(0, $eq)
        $code = $line.Substring($eq + 1).Trim()
        $codeU = $code.ToUpperInvariant()
        if (-not $lookup.ContainsKey($codeU)) { throw "码格式不对（应为 1～2 位字母）：$code" }
        $newCode = [string]$lookup[$codeU]
        $dataLines++
        if ($newCode -ne $codeU) {
            $changedLines++
            for ($i = 0; $i -lt $codeU.Length; $i++) {
                if ($codeU[$i] -ne $newCode[$i]) { $changedLetters++ }
            }
            if ($samples.Count -lt 6) {
                $samples += ("{0}={1} → {0}={2}" -f $ch, $codeU, $newCode)
            }
        }
        $totalLetters += $codeU.Length
        $outLines.Add("$ch=$newCode")
    }
    if ($headerOpen) { foreach ($h in $headerExtra) { $outLines.Add($h) } }
    if ($dataLines -eq 0) { throw "源码表没有数据行：$SourcePath" }
    $text = ($outLines -join $nl)
    if ($hasTrail) { $text += $nl }
    if (-not $NoWrite -and $OutputPath) {
        $dir = Split-Path -Parent $OutputPath
        if ($dir -and -not (Test-Path -LiteralPath $dir)) { [void][System.IO.Directory]::CreateDirectory($dir) }
        [System.IO.File]::WriteAllText($OutputPath, $text, (New-Object System.Text.UTF8Encoding($false)))
    }
    return [pscustomobject]@{
        Text           = $text
        DataLines      = $dataLines
        ChangedLines   = $changedLines
        ChangedLetters = $changedLetters
        TotalLetters   = $totalLetters
        Samples        = $samples
        Diffs          = $diffs
    }
}

function Convert-FuguiChaifen3 {
    param(
        [string]$SourcePath,
        [hashtable]$Map,
        [string]$OutputPath,
        [string]$SchemeLabel = '',
        [string]$SourceLabel = ''
    )
    if (-not (Test-Path -LiteralPath $SourcePath -PathType Leaf)) { throw "找不到三列拆解提示：$SourcePath" }
    $raw = [System.IO.File]::ReadAllText($SourcePath, [System.Text.Encoding]::UTF8)
    if ($raw.Length -eq 0) { throw "三列拆解提示是空文件：$SourcePath" }
    $nl = "`n"
    if ($raw.Contains("`r`n")) { $nl = "`r`n" }
    $lines = $raw -split [regex]::Escape($nl)
    $hasTrail = $false
    if ($lines.Length -gt 0 -and $lines[$lines.Length - 1] -eq '') {
        $hasTrail = $true
        $lines = $lines[0..($lines.Length - 2)]
    }
    $diffs = @(Get-FuguiMapDiffs -Map $Map)
    $diffText = Format-FuguiMapDiffs -Diffs $diffs -Sep ' '
    if (-not $SourceLabel) { $SourceLabel = Split-Path -Leaf $SourcePath }
    $headerExtra = @()
    if ($diffs.Count -gt 0) {
        $headerExtra += ("# 键位: {0}（{1}；拆字、名称与行序不变）" -f $SchemeLabel, $diffText)
    } else {
        $headerExtra += ("# 键位: {0}（与小鹤双拼同键位，字母不变）" -f $SchemeLabel)
    }
    $headerExtra += ("# 转换: tools/convert_code_table_to_all_pinyin_layouts.ps1 ← {0}（派生文件，勿手改）" -f $SourceLabel)

    # 同键位方案：数据行原样，只改文件头标注
    if (Test-FuguiSameKeys -Map $Map) {
        $mFirst = [regex]::Match($raw, '(?m)^(?!#)[^\r\n]')
        if (-not $mFirst.Success) { throw "三列拆解提示没有数据行：$SourcePath" }
        $dataPart = $raw.Substring($mFirst.Index)
        $dataLines = [regex]::Matches($dataPart, '(?m)^[^\t\r\n]+\t').Count
        if ($dataLines -eq 0) { throw "三列拆解提示没有数据行：$SourcePath" }
        $headerBlock = $raw.Substring(0, $mFirst.Index)
        if ($headerBlock.Length -gt 0 -and -not $headerBlock.EndsWith($nl)) { $headerBlock += $nl }
        $text = $headerBlock + (($headerExtra -join $nl) + $nl) + $dataPart
        if ($OutputPath) {
            $dir = Split-Path -Parent $OutputPath
            if ($dir -and -not (Test-Path -LiteralPath $dir)) { [void][System.IO.Directory]::CreateDirectory($dir) }
            [System.IO.File]::WriteAllText($OutputPath, $text, (New-Object System.Text.UTF8Encoding($false)))
        }
        return [pscustomobject]@{ Text = $text; DataLines = $dataLines; ChangedLines = 0 }
    }

    $outLines = New-Object 'System.Collections.Generic.List[string]'
    $lookup = New-FuguiCodeLookup -Map $Map
    $dataLines = 0
    $changedLines = 0
    $headerOpen = $true
    foreach ($line in $lines) {
        if ($headerOpen -and ($line.StartsWith('#') -or $line.Trim() -eq '')) {
            $outLines.Add($line)
            continue
        }
        if ($headerOpen) {
            foreach ($h in $headerExtra) { $outLines.Add($h) }
            $headerOpen = $false
        }
        if ($line.Trim() -eq '') { $outLines.Add($line); continue }
        $tab = $line.IndexOf("`t")
        if ($tab -lt 1) { throw "三列提示行格式不对（缺 TAB）：$line" }
        $ch = $line.Substring(0, $tab)
        $val = $line.Substring($tab + 1)
        # 格式固定为「字形 键位 名称」，有两套码的字每一列用 / 并排：口人/冂大 KR/XD 口人/下大
        $i1 = $val.IndexOf(' ')
        $i2 = $val.LastIndexOf(' ')
        if ($i1 -lt 0 -or $i2 -le $i1) { throw "三列提示行格式不对（应为 字形 键位 名称）：$line" }
        $comp = $val.Substring(0, $i1)
        $keyCol = $val.Substring($i1 + 1, $i2 - $i1 - 1)
        $name = $val.Substring($i2 + 1)
        $newKeys = New-Object 'System.Collections.Generic.List[string]'
        foreach ($oldKey in $keyCol.Split('/')) {
            if (-not $lookup.ContainsKey($oldKey)) { throw "三列提示行格式不对（应为 字形 键位 名称）：$line" }
            $newKey = [string]$lookup[$oldKey]
            $dataLines++
            if ($newKey -ne $oldKey) { $changedLines++ }
            $newKeys.Add($newKey)
        }
        $outLines.Add(("{0}`t{1} {2} {3}" -f $ch, $comp, ($newKeys -join '/'), $name))
    }
    if ($headerOpen) { foreach ($h in $headerExtra) { $outLines.Add($h) } }
    if ($dataLines -eq 0) { throw "三列拆解提示没有数据行：$SourcePath" }
    $text = ($outLines -join $nl)
    if ($hasTrail) { $text += $nl }
    if ($OutputPath) {
        $dir = Split-Path -Parent $OutputPath
        if ($dir -and -not (Test-Path -LiteralPath $dir)) { [void][System.IO.Directory]::CreateDirectory($dir) }
        [System.IO.File]::WriteAllText($OutputPath, $text, (New-Object System.Text.UTF8Encoding($false)))
    }
    return [pscustomobject]@{ Text = $text; DataLines = $dataLines; ChangedLines = $changedLines }
}

function Convert-FuguiBlockTable {
    param(
        [string]$SourcePath,
        [hashtable]$Map,
        [string]$OutputPath,
        [string]$SchemeLabel = ''
    )
    if (-not (Test-Path -LiteralPath $SourcePath -PathType Leaf)) { throw "找不到拆字查询表：$SourcePath" }
    $raw = [System.IO.File]::ReadAllText($SourcePath, [System.Text.Encoding]::UTF8)
    if ($raw.Length -eq 0) { throw "拆字查询表是空文件：$SourcePath" }
    $nl = "`n"
    if ($raw.Contains("`r`n")) { $nl = "`r`n" }
    $lines = $raw -split [regex]::Escape($nl)
    $hasTrail = $false
    if ($lines.Length -gt 0 -and $lines[$lines.Length - 1] -eq '') {
        $hasTrail = $true
        $lines = $lines[0..($lines.Length - 2)]
    }
    $diffs = @(Get-FuguiMapDiffs -Map $Map)
    $diffText = Format-FuguiMapDiffs -Diffs $diffs -Sep ' '
    if ($diffs.Count -gt 0) {
        $note = ("> 键位：{0}（{1}；拆字、读音、备注未改；小鹤原版见 用户手册-拆字查询表.md）" -f $SchemeLabel, $diffText)
    } else {
        $note = ("> 键位：{0}（与小鹤双拼同键位，字母不变）" -f $SchemeLabel)
    }
    # 同键位方案：表体原样，只在标题下加一行键位说明
    if (Test-FuguiSameKeys -Map $Map) {
        $titleMatch = [regex]::Match($raw, '(?m)^# [^\r\n]*\r?$')
        if ($titleMatch.Success) {
            $insertAt = $titleMatch.Index + $titleMatch.Value.Length
            $text = $raw.Substring(0, $insertAt) + $nl + $nl + $note + $raw.Substring($insertAt)
        } else {
            $text = $note + $nl + $nl + $raw
        }
        if (-not $text.EndsWith($nl)) { $text += $nl }
        # 新格式拆字查询表（表头含「键」列，键列不一定在第 1/2 列）：按表头定位键列再数数据行
        $dataRows = 0
        $probeKeyIdx = -1
        foreach ($line in $lines) {
            $trim = $line.Trim()
            if (-not $trim.StartsWith('|')) { $probeKeyIdx = -1; continue }
            $cells = @($trim.Trim('|').Split('|'))
            $isSep = $true
            foreach ($c in $cells) { if ($c.Trim() -notmatch '^:?-{2,}:?$') { $isSep = $false; break } }
            if ($isSep) { continue }
            $hdr = -1
            for ($j = 0; $j -lt $cells.Length; $j++) { if ($cells[$j].Trim() -eq '键') { $hdr = $j; break } }
            if ($hdr -ge 0) { $probeKeyIdx = $hdr; continue }
            if ($probeKeyIdx -ge 0 -and $probeKeyIdx -lt $cells.Length -and ($cells[$probeKeyIdx].Trim() -match '^[A-Z]$')) { $dataRows++ }
        }
        if ($dataRows -eq 0) { throw "拆字查询表里没有找到键位列：$SourcePath" }
        if ($OutputPath) {
            $dir = Split-Path -Parent $OutputPath
            if ($dir -and -not (Test-Path -LiteralPath $dir)) { [void][System.IO.Directory]::CreateDirectory($dir) }
            [System.IO.File]::WriteAllText($OutputPath, $text, (New-Object System.Text.UTF8Encoding($false)))
        }
        return [pscustomobject]@{ Text = $text; DataRows = $dataRows; ChangedRows = 0 }
    }
    $outLines = New-Object 'System.Collections.Generic.List[string]'
    $lookup = New-FuguiCodeLookup -Map $Map
    $keyCols = @()
    $replaced = 0
    $titleDone = $false
    $dataRows = 0
    foreach ($line in $lines) {
        $trim = $line.Trim()
        if ($trim.StartsWith('|')) {
            $cells = @($trim.Trim('|').Split('|'))
            $isSep = $true
            foreach ($c in $cells) {
                if ($c.Trim() -notmatch '^:?-{2,}:?$') { $isSep = $false; break }
            }
            if ($isSep) { $outLines.Add($line); continue }
            $isHeader = $false
            $found = @()
            for ($j = 0; $j -lt $cells.Length; $j++) {
                $h = $cells[$j].Trim()
                if ($h -eq '字块' -or $h -eq '字形（各种写法）' -or $h -eq '字') { $isHeader = $true }
                if ($h -eq '键' -or $h -eq '本音键' -or $h -eq '双码键' -or $h -eq '默认码' -or $h -eq '补码') { $found += $j }
            }
            if ($isHeader) { $keyCols = $found; $outLines.Add($line); continue }
            if ($keyCols.Count -gt 0) {
                $segs = $line.Split('|')
                $rowCounted = $false
                foreach ($idx in $keyCols) {
                    if (($idx + 1) -lt $segs.Length) {
                        $cell = $segs[$idx + 1]
                        $ct = $cell.Trim()
                        if ($ct.Length -gt 0) {
                            if (-not $rowCounted) { $dataRows++; $rowCounted = $true }
                            $sb = New-Object System.Text.StringBuilder
                            foreach ($chr in $cell.ToCharArray()) {
                                $cs = [string]$chr
                                if ($cs -cmatch '^[A-Z]$') { [void]$sb.Append([string]$lookup[$cs]) } else { [void]$sb.Append($cs) }
                            }
                            $newCell = $sb.ToString()
                            if ($newCell -ne $cell) { $segs[$idx + 1] = $newCell; $replaced++ }
                        }
                    }
                }
                $line = ($segs -join '|')
            }
            $outLines.Add($line)
        } else {
            if (-not $titleDone -and $trim.StartsWith('# ')) {
                $outLines.Add($line)
                $outLines.Add('')
                $outLines.Add($note)
                $titleDone = $true
            } else {
                $outLines.Add($line)
            }
        }
    }
    if ($dataRows -eq 0) { throw "拆字查询表里没有找到键位列：$SourcePath" }
    $text = ($outLines -join $nl)
    if ($hasTrail) { $text += $nl }
    if ($OutputPath) {
        $dir = Split-Path -Parent $OutputPath
        if ($dir -and -not (Test-Path -LiteralPath $dir)) { [void][System.IO.Directory]::CreateDirectory($dir) }
        [System.IO.File]::WriteAllText($OutputPath, $text, (New-Object System.Text.UTF8Encoding($false)))
    }
    return [pscustomobject]@{ Text = $text; DataRows = $dataRows; ChangedRows = $replaced }
}

# ---- 给 rime-lua-aux-code / 手心类导入用的纯数据码表（小写、无注释头） ----
# 插件源码不跳过 # 注释行，且按小写字母解析输入；所以这一份必须是：
#   纯数据行 字=码（小写）、一字多码各占一行、整份文件不带任何注释或空等号行。

function Convert-FuguiPlainLower {
    param(
        [string]$SourcePath,
        [hashtable]$Map,
        [string]$OutputPath
    )
    if (-not (Test-Path -LiteralPath $SourcePath -PathType Leaf)) { throw "找不到源码表：$SourcePath" }
    $raw = [System.IO.File]::ReadAllText($SourcePath, [System.Text.Encoding]::UTF8)
    if ($raw.Length -eq 0) { throw "源码表是空文件：$SourcePath" }
    $nl = "`n"
    if ($raw.Contains("`r`n")) { $nl = "`r`n" }
    $lines = $raw -split [regex]::Escape($nl)
    $outLines = New-Object 'System.Collections.Generic.List[string]'
    $lookup = New-FuguiCodeLookup -Map $Map
    $dataLines = 0
    foreach ($line in $lines) {
        $t = $line.Trim()
        if ($t -eq '' -or $t.StartsWith('#')) { continue }
        $eq = $t.IndexOf('=')
        if ($eq -lt 1) { throw "码表行格式不对（应为 字=码）：$line" }
        $ch = $t.Substring(0, $eq)
        $code = $t.Substring($eq + 1).Trim().ToUpperInvariant()
        if (-not $lookup.ContainsKey($code)) { throw "码格式不对（应为 1～2 位字母）：$code" }
        $newCode = ([string]$lookup[$code]).ToLowerInvariant()
        $outLines.Add(($ch + '=' + $newCode))
        $dataLines++
    }
    if ($dataLines -eq 0) { throw "源码表没有数据行：$SourcePath" }
    $text = ($outLines -join $nl) + $nl
    if ($OutputPath) {
        $dir = Split-Path -Parent $OutputPath
        if ($dir -and -not (Test-Path -LiteralPath $dir)) { [void][System.IO.Directory]::CreateDirectory($dir) }
        [System.IO.File]::WriteAllText($OutputPath, $text, (New-Object System.Text.UTF8Encoding($false)))
    }
    return [pscustomobject]@{ Text = $text; DataLines = $dataLines }
}

# 派生码表（已带 # 注释头的完整码表）→ 小写纯数据：整段去注释再整体转小写，
# 一次 .NET 正则扫完，不走逐行 PowerShell 循环（PS 5.1 下快很多）。
function Convert-FuguiDerivedToPlainLower {
    param(
        [string]$DerivedPath,
        [string]$OutputPath
    )
    if (-not (Test-Path -LiteralPath $DerivedPath -PathType Leaf)) { throw "找不到派生码表：$DerivedPath" }
    $raw = [System.IO.File]::ReadAllText($DerivedPath, [System.Text.Encoding]::UTF8)
    if ($raw.Length -eq 0) { throw "派生码表是空文件：$DerivedPath" }
    $nl = "`n"
    if ($raw.Contains("`r`n")) { $nl = "`r`n" }
    $text = [regex]::Replace($raw, '(?m)^#[^\r\n]*(?:\r?\n|$)', '')
    $text = $text.TrimStart("`r", "`n")
    $text = $text.ToLowerInvariant()
    $bad = [regex]::Match($text, '(?m)^(?![^=\r\n]+=[a-z]{1,2}\r?$)[^\r\n]+$')
    if ($bad.Success) { throw ("派生码表里有没有转成 字=小写码 的行：{0}" -f $bad.Value) }
    $dataLines = [regex]::Matches($text, '(?m)^[^=\r\n]+=').Count
    if ($dataLines -eq 0) { throw "派生码表没有数据行：$DerivedPath" }
    if (-not $text.EndsWith($nl)) { $text += $nl }
    if ($OutputPath) {
        $dir = Split-Path -Parent $OutputPath
        if ($dir -and -not (Test-Path -LiteralPath $dir)) { [void][System.IO.Directory]::CreateDirectory($dir) }
        [System.IO.File]::WriteAllText($OutputPath, $text, (New-Object System.Text.UTF8Encoding($false)))
    }
    return [pscustomobject]@{ Text = $text; DataLines = $dataLines }
}

# ---- 派生码表目录（仓库根目录 派生码表\） ------------------------------------

function Get-FuguiDerivedDir {
    if (-not (Test-Path -LiteralPath $script:FuguiDerivedDir)) {
        [void][IO.Directory]::CreateDirectory($script:FuguiDerivedDir)
    }
    return $script:FuguiDerivedDir
}

function Get-FuguiGroupStem {
    # 用本组所有适配方案的简称（按热度）拼成文件名主干：
    #   多方案共用（小鹤组）：小鹤-自然码-微软-搜狗-国标-蓝天-万象-自然龙-通用
    #   只有一个方案（全拼等）：全拼（不带 -通用）
    param([object]$Group)
    $names = @($Group.Members | ForEach-Object { $_.Short })
    $s = ($names -join '-')
    if ($Group.Members.Count -gt 1) { $s += '-通用' }
    return $s
}

function Get-FuguiDefaultDerivedPath {
    # 派生码表\富贵码-v<版本>-<所有适配方案名>-通用.txt
    param([string]$SourcePath, [object]$Group)
    $dir = Get-FuguiDerivedDir
    $baseName = [IO.Path]::GetFileNameWithoutExtension($SourcePath)
    return (Join-Path $dir ($baseName + '-' + (Get-FuguiGroupStem $Group) + '.txt'))
}

function Build-FuguiGroupDerived {
    param([string]$SourcePath, [object]$Group, [switch]$Quiet)
    $out = Get-FuguiDefaultDerivedPath -SourcePath $SourcePath -Group $Group
    $sc = $Group.Scheme
    $res = Convert-FuguiTable -SourcePath $SourcePath -Map $sc.Map -OutputPath $out -SchemeLabel ($sc.Name + '键位') -SourceLabel (Get-FuguiRelPath $SourcePath)
    if (-not $Quiet) {
        $aliasNames = @($Group.Members | Where-Object { $_.Key -ne $sc.Key } | ForEach-Object { $_.Name })
        $aliasText = ''
        if ($aliasNames.Count -gt 0) { $aliasText = '；同组：' + ($aliasNames -join '、') }
        if ($Group.SameKeys) {
            Write-Host ("  已生成 {0}  （{1}：基准/同键位，直接副本，未逐行转换{2}）" -f (Get-FuguiRelPath $out), $Group.Name, $aliasText)
        } else {
            Write-Host ("  已生成 {0}  （{1}：改动 {2} 行 / {3} 个字母{4}）" -f (Get-FuguiRelPath $out), $Group.Name, $res.ChangedLines, $res.ChangedLetters, $aliasText)
        }
    }
    return [pscustomobject]@{ Group = $Group; Scheme = $sc; Path = $out; Result = $res; SameKeys = $Group.SameKeys }
}

function Build-FuguiAllDerived {
    # 刷新 派生码表\：按声母分组，每组只生成一张码表（同键位方案不再复制多份）。
    # 打包发布（package_and_publish_release_to_gitee_and_github.ps1）也调用这里重新生成。
    param([string]$SourcePath = '', [switch]$Quiet)
    if (-not $SourcePath) { $SourcePath = Get-FuguiBaseTablePath }
    if (-not (Test-Path -LiteralPath $SourcePath -PathType Leaf)) { throw "找不到源码表：$SourcePath" }
    $groups = @(Get-FuguiSchemeGroups)
    $dir = Get-FuguiDerivedDir
    $baseName = [IO.Path]::GetFileNameWithoutExtension($SourcePath)
    # 清掉同版本旧派生文件（派生码表\ 是生成目录，旧方案别名不再保留）
    $stalePattern = '^' + [regex]::Escape($baseName) + '-.+\.txt$'
    foreach ($f in @(Get-ChildItem -LiteralPath $dir -File -Filter '*.txt')) {
        if ($f.Name -match $stalePattern) { Remove-Item -LiteralPath $f.FullName -Force }
    }
    if (-not $Quiet) {
        Write-Host ("刷新派生码表 → {0}（{1} 个声母组，源：{2}）" -f (Get-FuguiRelPath $dir), $groups.Count, (Get-FuguiRelPath $SourcePath))
    }
    $results = @()
    foreach ($g in $groups) {
        $results += Build-FuguiGroupDerived -SourcePath $SourcePath -Group $g -Quiet:$Quiet
    }
    return $results
}

# ---- 交互 --------------------------------------------------------------------

function Read-FuguiInput {
    param([string]$Prompt = '> ')
    if ($Prompt) { Write-Host -NoNewline $Prompt }
    $s = Read-Host
    if ($null -eq $s) { return '' }
    return $s.Trim()
}

function Initialize-FuguiConsole {
    try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false) } catch { }
    try { $global:OutputEncoding = New-Object System.Text.UTF8Encoding($false) } catch { }
}

function Show-FuguiSchemeList {
    $groups = @(Get-FuguiSchemeGroups)
    Write-Host ''
    Write-Host '内置键位方案（按声母键位分组，同键位的方案共用一个码表；按常见使用热度排序）：'
    for ($i = 0; $i -lt $groups.Count; $i++) {
        $g = $groups[$i]
        $s = $g.Scheme
        $members = ''
        if ($g.Members.Count -gt 1) {
            $aliasNames = @($g.Members | Where-Object { $_.Key -ne $s.Key } | ForEach-Object { $_.Name })
            $members = '  含：' + ($aliasNames -join '、') + '（同键位）'
        }
        Write-Host ("  {0,2}) {1} —— zh→{2} ch→{3} sh→{4}{5}" -f ($i + 1), $g.Name, $s.Zh, $s.Ch, $s.Sh, $members)
        if (-not $g.SameKeys -and $s.Note) { Write-Host ("      {0}" -f $s.Note) }
    }
    Write-Host '   0) 自定义键位（手动输入 zh / ch / sh 三个键）'
    Write-Host '   a) 刷新全部声母组（一次写到 派生码表\，打包发布也用这一套）'
}

function Read-FuguiCustomScheme {
    while ($true) {
        $zh = (Read-FuguiInput '  zh 的键位（单个字母，直接回车取消）：').ToUpperInvariant()
        if ($zh -eq '') { return $null }
        if ($zh -notmatch '^[A-Z]$') { Write-Host '[警告] 请输入单个字母 A-Z'; continue }
        $ch = (Read-FuguiInput '  ch 的键位（单个字母，直接回车取消）：').ToUpperInvariant()
        if ($ch -eq '') { return $null }
        if ($ch -notmatch '^[A-Z]$') { Write-Host '[警告] 请输入单个字母 A-Z'; continue }
        $sh = (Read-FuguiInput '  sh 的键位（单个字母，直接回车取消）：').ToUpperInvariant()
        if ($sh -eq '') { return $null }
        if ($sh -notmatch '^[A-Z]$') { Write-Host '[警告] 请输入单个字母 A-Z'; continue }
        if ($zh -eq $ch -or $zh -eq $sh -or $ch -eq $sh) {
            Write-Host '[警告] zh / ch / sh 三个键位必须互不相同，请重输。'
            continue
        }
        $name = "自定义(zh=$zh ch=$ch sh=$sh)"
        $short = "自定义-$zh$ch$sh"
        $note = "自定义键位：zh→$($zh.ToLowerInvariant()) ch→$($ch.ToLowerInvariant()) sh→$($sh.ToLowerInvariant())；其余字母不变"
        return New-FuguiScheme -Key 'custom' -Short $short -Name $name -Zh $zh -Ch $ch -Sh $sh -Note $note
    }
}

function Invoke-FuguiInteractiveConvert {
    param([object]$Group, [string]$SourcePath)
    $Scheme = $Group.Scheme
    $diffs = @(Get-FuguiMapDiffs -Map $Scheme.Map)
    Write-Host ''
    Write-Host ("目标声母组：{0}" -f $Group.Name)
    if ($Group.Members.Count -gt 1) {
        Write-Host ("  同组方案（同键位，共用这张表）：{0}" -f (($Group.Members | ForEach-Object { $_.Name }) -join '、'))
    }
    if ($diffs.Count -eq 0) {
        Write-Host '映射变化：无 —— 此组与小鹤键位完全一致，直接生成同键位副本（不逐行转换）。'
    } else {
        Write-Host ("映射变化：{0}" -f (Format-FuguiMapDiffs -Diffs $diffs -Sep '  '))
    }
    $preview = Convert-FuguiTable -SourcePath $SourcePath -Map $Scheme.Map -SchemeLabel ($Scheme.Name + '键位') -SourceLabel (Get-FuguiRelPath $SourcePath) -NoWrite
    Write-Host ("预演：码表 {0} 行，改动 {1} 行 / {2} 个字母（共 {3} 个字母）。" -f $preview.DataLines, $preview.ChangedLines, $preview.ChangedLetters, $preview.TotalLetters)
    if ($preview.Samples.Count -gt 0) { Write-Host ("例：{0}" -f ($preview.Samples -join '；')) }

    if ($diffs.Count -eq 0) {
        $yn = Read-FuguiInput '此组不用改字母（同键位副本）。仍要输出吗？(y/N) '
        if ($yn -notmatch '^[yY]') { Write-Host '已跳过，没有写文件。'; return }
    }

    $defaultOut = Get-FuguiDefaultDerivedPath -SourcePath $SourcePath -Group $Group
    $prompt = "输出文件（回车= {0}）：" -f (Get-FuguiRelPath $defaultOut)
    $typed = Read-FuguiInput $prompt
    $outPath = $defaultOut
    if ($typed -ne '') {
        $typed = $typed.Trim('"')
        if ([IO.Path]::IsPathRooted($typed)) { $outPath = [IO.Path]::GetFullPath($typed) }
        else { $outPath = [IO.Path]::GetFullPath((Join-Path $script:FuguiRoot $typed)) }
    }
    if ((Test-Path -LiteralPath $outPath) -and -not $Force) {
        $yn = Read-FuguiInput ("文件已存在：{0}`n覆盖？(y/N) " -f (Get-FuguiRelPath $outPath))
        if ($yn -notmatch '^[yY]') { Write-Host '已取消，没有覆盖。'; return }
    }
    $res = Convert-FuguiTable -SourcePath $SourcePath -Map $Scheme.Map -OutputPath $outPath -SchemeLabel ($Scheme.Name + '键位') -SourceLabel (Get-FuguiRelPath $SourcePath)
    Write-Host ''
    Write-Host ("[完成] 已写出：{0}" -f (Get-FuguiRelPath $outPath))
    Write-Host ("       码表 {0} 行；改动 {1} 行 / {2} 个字母。原表未改。" -f $res.DataLines, $res.ChangedLines, $res.ChangedLetters)
}

function Test-FuguiDerivedAll {
    # 只读校验 派生码表\ 是否与当前基准码表同步：逐组重算预期文本与磁盘文件比对。
    # 返回问题条数（缺失/不一致/多余各算 1）；不写任何文件。
    param([string]$SourcePath = '')
    if (-not $SourcePath) { $SourcePath = Get-FuguiBaseTablePath }
    if (-not (Test-Path -LiteralPath $SourcePath -PathType Leaf)) { throw "找不到源码表：$SourcePath" }
    $groups = @(Get-FuguiSchemeGroups)
    $dir = Get-FuguiDerivedDir
    $baseName = [IO.Path]::GetFileNameWithoutExtension($SourcePath)
    $expected = @{}
    $bad = 0
    if (-not (Test-Path -LiteralPath $dir -PathType Container)) {
        Write-Host ("[不一致] 派生目录不存在：{0}" -f (Get-FuguiRelPath $dir))
        return 1
    }
    Write-Host ("校验派生码表 → {0}（{1} 个声母组，源：{2}）" -f (Get-FuguiRelPath $dir), $groups.Count, (Get-FuguiRelPath $SourcePath))
    foreach ($g in $groups) {
        $out = Get-FuguiDefaultDerivedPath -SourcePath $SourcePath -Group $g
        $sc = $g.Scheme
        $res = Convert-FuguiTable -SourcePath $SourcePath -Map $sc.Map -SchemeLabel ($sc.Name + '键位') -SourceLabel (Get-FuguiRelPath $SourcePath) -NoWrite
        $name = [IO.Path]::GetFileName($out)
        $expected[$name] = $true
        $rel = Get-FuguiRelPath $out
        if (-not (Test-Path -LiteralPath $out -PathType Leaf)) {
            Write-Host ("  [缺失] {0}（{1}）" -f $rel, $g.Name)
            $bad++
            continue
        }
        $disk = [System.IO.File]::ReadAllText($out, [System.Text.Encoding]::UTF8)
        if ($disk -cne $res.Text) {
            $expLines = $res.Text -split "`r?`n"
            $disLines = $disk -split "`r?`n"
            $sample = ''
            $max = [Math]::Max($expLines.Length, $disLines.Length)
            for ($i = 0; $i -lt $max; $i++) {
                $a = if ($i -lt $disLines.Length) { $disLines[$i] } else { '<无>' }
                $b = if ($i -lt $expLines.Length) { $expLines[$i] } else { '<无>' }
                if ($a -cne $b) { $sample = ("第 {0} 行：现 {1} / 应 {2}" -f ($i + 1), $a, $b); break }
            }
            Write-Host ("  [不一致] {0}（{1}；{2}）" -f $rel, $g.Name, $sample)
            $bad++
        } else {
            Write-Host ("  [一致] {0}（{1} 个数据行）" -f $rel, $res.DataLines)
        }
    }
    $stalePattern = '^' + [regex]::Escape($baseName) + '-.+\.txt$'
    foreach ($f in @(Get-ChildItem -LiteralPath $dir -File -Filter '*.txt')) {
        if ($f.Name -match $stalePattern -and -not $expected.ContainsKey($f.Name)) {
            Write-Host ("  [多余] 派生码表\{0}（当前方案组不再产出此文件）" -f $f.Name)
            $bad++
        }
    }
    return $bad
}

function Invoke-FuguiMain {
    Initialize-FuguiConsole
    $groups = @(Get-FuguiSchemeGroups)

    if ($List) {
        Show-FuguiSchemeList
        return
    }

    $srcPath = $InputPath
    if (-not $srcPath) { $srcPath = Get-FuguiBaseTablePath }
    elseif (-not [IO.Path]::IsPathRooted($srcPath)) { $srcPath = Join-Path $script:FuguiRoot $srcPath }
    $srcPath = [IO.Path]::GetFullPath($srcPath)
    if ($srcPath -and -not (Test-Path -LiteralPath $srcPath -PathType Leaf)) { throw "找不到源码表：$srcPath" }

    if ($Check) {
        $bad = Test-FuguiDerivedAll -SourcePath $srcPath
        if ($bad -gt 0) {
            throw ("派生码表校验未通过：{0} 处过期/缺失/多余，请运行 -All 刷新后再提交" -f $bad)
        }
        Write-Host ("[通过] 派生码表与基准码表一致（{0} 个声母组）" -f $groups.Count)
        return
    }

    if ($All) {
        $results = @(Build-FuguiAllDerived -SourcePath $srcPath -Quiet:$Quiet)
        if (-not $Quiet) {
            Write-Host ("[完成] 已刷新派生码表：{0} 个声母组 → {1}" -f $results.Count, (Get-FuguiRelPath $script:FuguiDerivedDir))
        }
        return
    }

    if ($Target) {
        $g = Find-FuguiSchemeGroup -Name $Target -Groups $groups
        if (-not $g) {
            $names = ($groups | ForEach-Object { $_.Name }) -join '、'
            throw "未知方案/声母组：$Target（可用：$names；同键位的别名如 自然码/微软/搜狗 也可；或先运行 -List 查看编号）"
        }
        $sc = $g.Scheme
        $out = $OutputPath
        if (-not $out) {
            $out = Get-FuguiDefaultDerivedPath -SourcePath $srcPath -Group $g
        } elseif (-not [IO.Path]::IsPathRooted($out)) {
            $out = Join-Path $script:FuguiRoot $out
        }
        $out = [IO.Path]::GetFullPath($out)
        if ((Test-Path -LiteralPath $out) -and -not $Force) {
            throw "输出文件已存在：$out（加 -Force 覆盖）"
        }
        $res = Convert-FuguiTable -SourcePath $srcPath -Map $sc.Map -OutputPath $out -SchemeLabel ($sc.Name + '键位') -SourceLabel (Get-FuguiRelPath $srcPath)
        if (-not $Quiet) {
            Write-Host ("[完成] {0} → {1}：{2} 声母组" -f (Get-FuguiRelPath $srcPath), (Get-FuguiRelPath $out), $g.Name)
            if ($g.Members.Count -gt 1) {
                Write-Host ("       同组方案（同键位，共用此表）：{0}" -f (($g.Members | ForEach-Object { $_.Name }) -join '、'))
            }
            Write-Host ("       码表 {0} 行；改动 {1} 行 / {2} 个字母。" -f $res.DataLines, $res.ChangedLines, $res.ChangedLetters)
        }
        return
    }

    Write-Host ''
    Write-Host '============================================================'
    Write-Host '  富贵码 · 双拼 / 全拼键位转换'
    Write-Host '============================================================'
    Write-Host ("源码表：{0}" -f (Get-FuguiRelPath $srcPath))
    Write-Host ("派生目录：{0}（按声母分组，每组一张表）" -f (Get-FuguiRelPath $script:FuguiDerivedDir))
    Write-Host '源键位：小鹤双拼（zh→V  ch→I  sh→U）'
    Write-Host '只改字母键位，拆字、取码、行列顺序与优先级不变；不覆盖原表。'

    while ($true) {
        Show-FuguiSchemeList
        Write-Host ''
        $sel = Read-FuguiInput '选择目标声母组编号（0 自定义，a 全部刷新，回车或 q 退出）：'
        if ($sel -eq '' -or $sel -ieq 'q') { Write-Host '已退出。'; break }
        if ($sel -ieq 'a') {
            try {
                $results = @(Build-FuguiAllDerived -SourcePath $srcPath)
                Write-Host ''
                Write-Host ("[完成] 已刷新派生码表：{0} 个声母组 → {1}" -f $results.Count, (Get-FuguiRelPath $script:FuguiDerivedDir))
            } catch {
                Write-Host ("[失败] {0}" -f $_.Exception.Message)
            }
            continue
        }
        if ($sel -eq '0') {
            $sc = Read-FuguiCustomScheme
            if ($null -eq $sc) { Write-Host '已取消。'; continue }
            $g = [pscustomobject]@{
                Key = 'custom'; Short = $sc.Short; Name = $sc.Name; Scheme = $sc
                Members = @($sc); Rank = 999; SameKeys = (Test-FuguiSameKeys -Map $sc.Map)
            }
        } else {
            if ($sel -notmatch '^\d+$') { Write-Host ("[失败] 没看懂这个选项：{0}" -f $sel); continue }
            $idx = [int]$sel
            if ($idx -lt 1 -or $idx -gt $groups.Count) { Write-Host ("[失败] 没看懂这个选项：{0}" -f $sel); continue }
            $g = $groups[$idx - 1]
        }
        try {
            Invoke-FuguiInteractiveConvert -Group $g -SourcePath $srcPath
        } catch {
            Write-Host ("[失败] {0}" -f $_.Exception.Message)
        }
    }
}

function Wait-FuguiExit {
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
        Invoke-FuguiMain
    } catch {
        $code = 1
        Write-Host ("[失败] " + $_.Exception.Message) -ForegroundColor Red
        [Console]::Error.WriteLine("[失败] " + $_.Exception.Message)
    }
    Wait-FuguiExit
    exit $code
}
