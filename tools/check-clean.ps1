# check-clean.ps1 — 提交前扫描凭据 / 隐私泄漏
#
# 用法（仓库根目录）：
#     powershell -NoProfile -ExecutionPolicy Bypass -File tools/check-clean.ps1
#     powershell -NoProfile -ExecutionPolicy Bypass -File tools/check-clean.ps1 -IncludeHistory
#
# 检查项：
#   1. 是否误把 cookies.json / config.json / *.local.json 纳入版本控制
#   2. 是否出现真实 cookie 值（__kps / __puus / tfstk … = "<长 token>"）
#   3. 是否出现真实用户目录（C:\Users\<英文用户名>\…）
#   4. GitHub token / 私钥
#
# 退出码：0 = 干净；1 = 发现问题（列出 file:line）
#
# 实现说明：
#   不用 `git grep -E <pattern>` —— PowerShell 5.1 调原生 exe 时会吞掉参数里的双引号，
#   而且 git 的 POSIX ERE 不认 \x 转义。改为用 .NET 正则逐行扫描文本文件，
#   历史扫描则通过 -f 模式文件传给 git grep，两边都能安全使用 ["'] 这类字符。

[CmdletBinding()]
param(
    [switch]$IncludeHistory
)

$ErrorActionPreference = 'Stop'
$repo = (git rev-parse --show-toplevel 2>$null)
if (-not $repo) { Write-Error "不在 git 仓库里"; exit 2 }
Set-Location $repo

function Write-Head($t) { Write-Host ""; Write-Host "== $t ==" -ForegroundColor Cyan }

$problems = New-Object System.Collections.Generic.List[string]

# ---------------------------------------------------------------- 1. 文件名
Write-Head "1) 受保护文件是否被跟踪"
$tracked = @(git ls-files)
$forbidden = $tracked | Where-Object {
    $_ -match '(^|/)(cookies|config)\.json$' -or $_ -match '\.local\.json$'
}
if ($forbidden) {
    foreach ($f in $forbidden) {
        $problems.Add("受保护文件被跟踪: $f")
        Write-Host "  [!] $f" -ForegroundColor Red
    }
} else {
    Write-Host "  ok  没有 cookies.json / config.json / *.local.json" -ForegroundColor Green
}

# ---------------------------------------------------------------- 2~4. 内容
$patterns = [ordered]@{
    '真实 cookie 值' = '(?i)\b(__kps|__puus|__kp|__pus|__uid|tfstk|b-user-id|kps|puus)\b["'']?\s*[:=]\s*["'']?[A-Za-z0-9+/=_.\-]{16,}'
    '真实用户目录'   = '[A-Za-z]:\\Users\\[A-Za-z0-9._\-]{2,}\\'
    'GitHub token'   = '(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})'
    '私钥'           = '-----BEGIN (RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----'
}

# 只扫文本类文件，跳过二进制与图片
$textExt = @('.md', '.py', '.json', '.ps1', '.bat', '.cmd', '.txt', '.yml',
             '.yaml', '.toml', '.cfg', '.ini', '.example', '.gitignore', '')
$scanFiles = $tracked | Where-Object {
    $ext = [System.IO.Path]::GetExtension($_).ToLower()
    ($textExt -contains $ext) -and (Test-Path -LiteralPath $_)
}

foreach ($label in $patterns.Keys) {
    Write-Head "扫描：$label"
    $rx = [regex]$patterns[$label]
    $hits = 0
    foreach ($f in $scanFiles) {
        try {
            $lines = [System.IO.File]::ReadAllLines((Resolve-Path -LiteralPath $f))
        } catch { continue }
        for ($i = 0; $i -lt $lines.Count; $i++) {
            $line = $lines[$i]
            if (-not $rx.IsMatch($line)) { continue }
            if ($line -match 'Users\\<|Users\\你|Users\\某') { continue }   # 文档占位符
            $hits++
            $msg = "$label -> ${f}:$($i + 1): $($line.Trim())"
            $problems.Add($msg)
            Write-Host "  [!] ${f}:$($i + 1): $($line.Trim())" -ForegroundColor Red
        }
    }
    if ($hits -eq 0) { Write-Host "  ok  未命中" -ForegroundColor Green }
}

# ---------------------------------------------------------------- 可选：历史
if ($IncludeHistory) {
    Write-Head "扫描历史提交（可能较慢）"
    $tmp = Join-Path $env:TEMP ("ksav_patterns_" + [guid]::NewGuid().ToString('N') + ".txt")
    $patterns.Values | Set-Content -Path $tmp -Encoding ASCII
    try {
        $hits = @()
        foreach ($rev in (git rev-list --all)) {
            $out = & git grep -I -l -E -f $tmp $rev 2>$null
            if ($LASTEXITCODE -eq 0 -and $out) { $hits += $out }
        }
        if ($hits) {
            $hits | Select-Object -Unique | ForEach-Object {
                $problems.Add("历史提交含敏感形态内容: $_")
                Write-Host "  [!] $_" -ForegroundColor Red
            }
        } else {
            Write-Host "  ok  历史里没有 cookie 形态的内容" -ForegroundColor Green
        }
    } finally {
        Remove-Item $tmp -Force -ErrorAction SilentlyContinue
    }
}

# ---------------------------------------------------------------- 汇总
Write-Host ""
Write-Host ("=" * 52)
if ($problems.Count -gt 0) {
    Write-Host "发现 $($problems.Count) 个问题，提交前请先处理：" -ForegroundColor Red
    $problems | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
    Write-Host ""
    Write-Host "提示：凭据类问题请改用占位符（见 cookies.example.json），不要提交真实值。" -ForegroundColor Yellow
    exit 1
}
Write-Host "干净：未发现凭据或隐私泄漏。" -ForegroundColor Green
exit 0
