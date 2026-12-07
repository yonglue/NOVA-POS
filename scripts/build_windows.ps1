# NOVA POS - Windows 一键构建脚本
# 用法：在项目根目录执行
#   powershell -ExecutionPolicy Bypass -File .\scripts\build_windows.ps1
# 输出：dist\NovaPOS\NovaPOS.exe

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
Write-Host "NOVA POS Windows build" -ForegroundColor Cyan
Write-Host "Root: $Root" -ForegroundColor DarkGray

if (-not (Test-Path "keys\license_public.pem")) {
  throw "keys\license_public.pem 不存在，无法打包 License 校验。"
}

# 1. Python 虚拟环境
if (-not (Test-Path ".venv\Scripts\python.exe")) {
  Write-Host "[1/4] 创建 Python 虚拟环境..." -ForegroundColor Yellow
  $py = Get-Command py -ErrorAction SilentlyContinue
  if ($py) { & py -3 -m venv .venv } else { & python -m venv .venv }
}
$Python = Join-Path $Root ".venv\Scripts\python.exe"
Write-Host "[1/4] 安装 Python 依赖..." -ForegroundColor Yellow
& $Python -m pip install --upgrade pip
& $Python -m pip install -r requirements-prod.txt pyinstaller
if ($LASTEXITCODE -ne 0) { throw "Python 依赖安装失败。" }

# 2. 前端构建
Write-Host "[2/4] 构建前端..." -ForegroundColor Yellow
Push-Location "$Root\frontend"
try {
  & npm ci
  if ($LASTEXITCODE -ne 0) { throw "npm ci 失败。" }
  & npm run build
  if ($LASTEXITCODE -ne 0) { throw "npm run build 失败。" }
} finally {
  Pop-Location
}

if (-not (Test-Path "frontend\dist\index.html")) {
  throw "frontend\dist 构建失败，缺少 index.html。"
}

# 3. 清理旧产物
# 只清 PyInstaller 的产物：dist\win（print-agent 载荷）和 dist\.cache（node 缓存）
# 必须保留，否则 build_setup.bat 要重新下载 node，断网现场直接卡死。
Write-Host "[3/4] 清理旧 build\ 与 dist\NovaPOS..." -ForegroundColor Yellow
if (Test-Path "build") { Remove-Item "build" -Recurse -Force }
if (Test-Path "dist\NovaPOS") { Remove-Item "dist\NovaPOS" -Recurse -Force }

# 4. PyInstaller（onedir）
Write-Host "[4/4] 打包 NovaPOS..." -ForegroundColor Yellow
& $Python -m PyInstaller --noconfirm --clean NovaPOS.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller 打包失败。" }

$Exe = Join-Path $Root "dist\NovaPOS\NovaPOS.exe"
if (-not (Test-Path $Exe)) {
  throw "未找到 $Exe。检查 NovaPOS.spec 的 COLLECT 输出目录。"
}

# 防止 assets 被 PyInstaller 重复打进 dist；安装器会单独复制 assets 到 {app}\assets
$DistAssets = Join-Path $Root "dist\NovaPOS\assets"
if (Test-Path $DistAssets) {
  throw "检测到 dist\NovaPOS\assets：assets 只应由安装器复制，不应被 PyInstaller 重复打包。"
}

$DistDir = Join-Path $Root "dist\NovaPOS"
$DistBytes = (Get-ChildItem $DistDir -Recurse -File | Measure-Object -Property Length -Sum).Sum
Write-Host ("  dist\NovaPOS 体积: {0:N1} MB" -f ($DistBytes / 1MB)) -ForegroundColor Green
Write-Host ""
Write-Host "构建成功：" -ForegroundColor Green
Write-Host "  $Exe" -ForegroundColor Green
Write-Host ""
Write-Host "下一步：" -ForegroundColor Cyan
Write-Host "  1. 运行 deploy\build_setup.bat 生成安装器（需要 Inno Setup）"
Write-Host "  2. 或手动把 dist\NovaPOS\* 复制到 C:\NovaPOS\"
Write-Host "  3. 以管理员运行 deploy\install_all.bat"
Write-Host ""
