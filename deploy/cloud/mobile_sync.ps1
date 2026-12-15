#requires -Version 5.1
<#
  手机回款：云端收件箱 → 门店本地入账 → 回写云端状态。
  由 Windows 任务计划每分钟（或跟随 sync_push）调用。
  云端只保存待处理记录，不碰门店业务库；本地按 request_id 幂等入账。
#>
param(
    [string]$ConfigPath = (Join-Path $PSScriptRoot "sync.env.ps1")
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $ConfigPath)) {
    throw "找不到配置文件: $ConfigPath"
}
. $ConfigPath

$cloudBase = ([string]$CloudBaseUrl).TrimEnd("/")
$localBase = if ($LocalBaseUrl) {
    ([string]$LocalBaseUrl).TrimEnd("/")
} else {
    "http://127.0.0.1:8000"
}
$syncToken = [string]$MobileSyncToken
$syncToken = $syncToken.Trim()
if (-not $cloudBase -or -not $syncToken) {
    throw "sync.env.ps1 必须配置 CloudBaseUrl 和 MobileSyncToken"
}

function Write-MobileLog([string]$Message) {
    $line = "{0} [mobile] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Message
    Write-Host $line
    if ($LogPath) {
        Add-Content -Path $LogPath -Value $line -Encoding UTF8
    }
}

function Get-ErrorBody($ErrorRecord) {
    try {
        $response = $ErrorRecord.Exception.Response
        if (-not $response) { return "" }
        $stream = $response.GetResponseStream()
        if (-not $stream) { return "" }
        $reader = New-Object System.IO.StreamReader($stream)
        return $reader.ReadToEnd()
    } catch {
        return ""
    }
}

$headers = @{ "X-Mobile-Sync-Token" = $syncToken }

try {
    $pending = Invoke-RestMethod -Uri "$cloudBase/api/mobile/payments/pending?limit=100" `
        -Method Get -Headers $headers -TimeoutSec 30
} catch {
    Write-MobileLog "拉取待处理回款失败：$($_.Exception.Message)"
    exit 1
}

$items = @($pending.items)
if ($items.Count -eq 0) {
    Write-MobileLog "没有待处理回款"
    exit 0
}

$applied = 0
$rejected = 0
foreach ($p in $items) {
    $requestId = [string]$p.request_id
    if (-not $requestId) { continue }

    $body = @{
        client_id        = $p.client_id
        amount           = $p.amount
        currency         = $p.currency
        payment_method   = $p.payment_method
        bcv_rate         = $p.bcv_rate
        reference_no     = $p.reference_no
        notes            = $p.notes
        target_order_id  = $p.target_order_id
        request_id       = $requestId
        created_by       = $p.created_by
    } | ConvertTo-Json -Depth 6

    try {
        $result = Invoke-RestMethod -Uri "$localBase/api/mobile/payments/apply" `
            -Method Post -Headers $headers -ContentType "application/json; charset=utf-8" `
            -Body ([System.Text.Encoding]::UTF8.GetBytes($body)) -TimeoutSec 60

        $ackBody = @{
            local_payment_id = [int]$result.local_payment_id
            receipt_no       = [string]$result.receipt_no
        } | ConvertTo-Json
        Invoke-RestMethod -Uri "$cloudBase/api/mobile/payments/$requestId/ack" `
            -Method Post -Headers $headers -ContentType "application/json" `
            -Body $ackBody -TimeoutSec 30 | Out-Null
        $applied++
        Write-MobileLog "已入账 $requestId -> $($result.receipt_no)"
    } catch {
        $status = 0
        try { $status = [int]$_.Exception.Response.StatusCode } catch { }
        $detail = Get-ErrorBody $_
        if ($status -in @(401, 403, 503)) {
            # 本地/云端令牌不一致是配置问题，不能把客户回款判死；下轮修好再拉。
            Write-MobileLog "同步令牌被拒绝 $requestId（HTTP $status），请核对 TK_MOBILE_SYNC_TOKEN"
        }
        elseif ($status -ge 400 -and $status -lt 500) {
            # 业务拒绝（客户已删除、额度变了、单据已付清）不再重试，回写云端。
            $rejectBody = @{ error = "HTTP $status $detail" } | ConvertTo-Json
            try {
                Invoke-RestMethod -Uri "$cloudBase/api/mobile/payments/$requestId/reject" `
                    -Method Post -Headers $headers -ContentType "application/json" `
                    -Body $rejectBody -TimeoutSec 30 | Out-Null
            } catch {
                Write-MobileLog "回写拒绝状态失败 $requestId：$($_.Exception.Message)"
            }
            $rejected++
            Write-MobileLog "拒绝 $requestId：HTTP $status $detail"
        } else {
            Write-MobileLog "暂未入账 $requestId（可重试）：$($_.Exception.Message)"
        }
    }
}

Write-MobileLog "本轮完成：入账 $applied，拒绝 $rejected，待处理 $($items.Count)"
exit 0