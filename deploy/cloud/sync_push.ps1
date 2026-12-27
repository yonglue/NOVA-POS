#requires -Version 5.1
<#
  门店 → 云端只读镜像：导出、上传。
  由 Windows 任务计划每 5 分钟调用一次；失败重试 3 次，日志写 sync_push.log。
  配置放在同目录 sync.env.ps1（不要提交真实密码）。
#>
param(
    [string]$ConfigPath = (Join-Path $PSScriptRoot "sync.env.ps1"),
    [switch]$SkipUploads
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $ConfigPath)) {
    throw "找不到配置文件: $ConfigPath"
}
. $ConfigPath

function Write-SyncLog([string]$Message) {
    $line = "{0} {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Message
    Write-Host $line
    if ($LogPath) {
        Add-Content -Path $LogPath -Value $line -Encoding UTF8
    }
}

function Invoke-Checked([string]$FilePath, [string[]]$Arguments, [string]$Label) {
    & $FilePath @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Label 失败，退出码 $LASTEXITCODE"
    }
}

$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$workDir = Join-Path $env:TEMP "nova-sync-$stamp"
New-Item -ItemType Directory -Path $workDir -Force | Out-Null
$dumpPath = Join-Path $workDir "snapshot-$stamp.dump"
$manifestPath = Join-Path $workDir "snapshot-$stamp.json"

try {
    $dumpStartedAt = Get-Date
    $env:PGPASSWORD = $DbPassword

    Write-SyncLog "开始导出 $DbName"
    Invoke-Checked $PgDump @(
        "-Fc",
        "-h", $DbHost,
        "-p", "$DbPort",
        "-U", $DbUser,
        "-d", $DbName,
        "-f", $dumpPath
    ) "pg_dump"

    $hash = (Get-FileHash -Path $dumpPath -Algorithm SHA256).Hash.ToLower()
    $size = (Get-Item $dumpPath).Length

    $revision = (& $Psql -h $DbHost -p "$DbPort" -U $DbUser -d $DbName -tAc "SELECT version_num FROM alembic_version LIMIT 1").Trim()
    $orders = (& $Psql -h $DbHost -p "$DbPort" -U $DbUser -d $DbName -tAc "SELECT count(*) FROM orders").Trim()
    $inventory = (& $Psql -h $DbHost -p "$DbPort" -U $DbUser -d $DbName -tAc "SELECT count(*) FROM inventorytransaction").Trim()
    $products = (& $Psql -h $DbHost -p "$DbPort" -U $DbUser -d $DbName -tAc "SELECT count(*) FROM products").Trim()

    $manifest = [ordered]@{
        data_as_of        = $dumpStartedAt.ToString("o")
        finished_at       = (Get-Date).ToString("o")
        dump_name         = "snapshot-$stamp.dump"
        sha256            = $hash
        size              = $size
        alembic_revision  = $revision
        source_host       = $env:COMPUTERNAME
        counts            = [ordered]@{
            orders               = [int]$orders
            inventorytransaction = [int]$inventory
            products             = [int]$products
        }
    }
    $json = $manifest | ConvertTo-Json -Depth 6
    [System.IO.File]::WriteAllText($manifestPath, $json, (New-Object System.Text.UTF8Encoding($false)))

    $remote = "${RemoteUser}@${RemoteHost}:${RemoteDir}/"
    $uploaded = $false
    for ($attempt = 1; $attempt -le 3; $attempt++) {
        try {
            Write-SyncLog "上传快照，第 $attempt/3 次"
            Invoke-Checked $Scp @(
                "-i", $SshKey,
                "-P", "$SshPort",
                "-o", "StrictHostKeyChecking=accept-new",
                $dumpPath,
                $manifestPath,
                $remote
            ) "scp"
            $uploaded = $true
            break
        } catch {
            Write-SyncLog "上传失败: $($_.Exception.Message)"
            if ($attempt -lt 3) {
                Start-Sleep -Seconds (15 * $attempt)
            }
        }
    }
    if (-not $uploaded) {
        throw "快照连续 3 次上传失败"
    }

    if (-not $SkipUploads) {
        if ($RcloneRemote) {
            Write-SyncLog "同步商品图片到 $RcloneRemote"
            # 用 copy 而不是 sync：云端可能有早期只存在于云端的旧订单 PDF，
            # sync 会把它们当多余文件删除；copy 只上传/更新本地文件。
            # 图片同步失败（含 rclone 未安装）只记日志，不能把已完成的数据库快照判为失败。
            try {
                & $Rclone copy $UploadsDir $RcloneRemote --stats-one-line
                if ($LASTEXITCODE -ne 0) {
                    Write-SyncLog "图片同步失败，退出码 $LASTEXITCODE；数据库快照已成功"
                }
            } catch {
                Write-SyncLog "图片同步失败：$($_.Exception.Message)；数据库快照已成功"
            }
        } else {
            Write-SyncLog "未配置 RcloneRemote，跳过商品图片同步"
        }
    }

    # 顺手拉取手机回款；失败不影响本次数据库快照。
    $mobileScript = Join-Path $PSScriptRoot "mobile_sync.ps1"
    if (Test-Path $mobileScript) {
        try {
            & $mobileScript -ConfigPath $ConfigPath
        } catch {
            Write-SyncLog "手机回款同步失败：$($_.Exception.Message)"
        }
    }

    Write-SyncLog "完成：$($manifest.sha256.Substring(0, 12))… / $([math]::Round($size / 1MB, 2)) MB"
    exit 0
} catch {
    Write-SyncLog "失败：$($_.Exception.Message)"
    exit 1
} finally {
    Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue
    Remove-Item $workDir -Recurse -Force -ErrorAction SilentlyContinue
}
