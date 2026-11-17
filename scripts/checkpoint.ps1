param([Parameter(Mandatory=$true)][string]$Message)
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path $PSScriptRoot -Parent
Push-Location $repoRoot
try {
    $expectedOrigin = 'https://github.com/JasonKrentsel/vllm-ripple-optimization.git'
    $actualOrigin = & git config --get remote.origin.url
    if ($LASTEXITCODE -ne 0 -or $actualOrigin -cne $expectedOrigin) { throw 'Unexpected Git origin; refusing checkpoint.' }
    # gh may resolve an upstream repository from a linked worktree. Bind the
    # privacy check to the same explicit destination that git push will use.
    $privateRepo = & gh repo view 'JasonKrentsel/vllm-ripple-optimization' --json isPrivate --jq .isPrivate
    if ($LASTEXITCODE -ne 0 -or $privateRepo -ne 'true') { throw 'Cannot verify private GitHub destination.' }
    & git add -A
    if ($LASTEXITCODE -ne 0) { throw 'Staging failed.' }
    $staged = & git diff --cached --name-only
    foreach ($name in $staged) {
        if ($name -match '(^|/)(secrets|wheelhouse|models)/|(^|/)\.env$|\.(key|safetensors|nsys-rep|ncu-rep)$') {
            throw "Excluded artifact staged: $name. Review and unstage it."
        }
        if ((Test-Path -LiteralPath $name -PathType Leaf) -and (Get-Item -LiteralPath $name).Length -gt 50000000) {
            throw "Oversized artifact staged: $name. Archive separately."
        }
    }
    & git diff --cached --quiet
    if ($LASTEXITCODE -eq 1) {
        & git commit -m $Message
        if ($LASTEXITCODE -ne 0) { throw 'Commit failed.' }
    } elseif ($LASTEXITCODE -ne 0) { throw 'Cannot inspect staged changes.' }
    & git push origin HEAD
    if ($LASTEXITCODE -ne 0) { throw 'Push failed; local checkpoint remains saved.' }
    Write-Output 'Checkpoint saved locally and pushed. Review credentials before invoking this helper; filename checks do not scan content.'
} finally { Pop-Location }
