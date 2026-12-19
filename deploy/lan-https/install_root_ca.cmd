@echo off
chcp 65001 >nul
setlocal
pushd "%~dp0"

echo ============================================
echo   NOVA POS - 安装根证书（每台电脑做一次）
echo ============================================
echo.

if not exist "rootCA-for-clients.cer" (
    echo [错误] 同目录下找不到 rootCA-for-clients.cer
    echo        请从服务器 C:\NovaHTTPS\ 目录把这个文件拷到本目录，再运行一次。
    echo.
    pause
    exit /b 1
)

net session >nul 2>&1
if errorlevel 1 (
    echo 需要管理员权限，正在请求提权……
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

echo 正在安装到「受信任的根证书颁发机构」...
certutil -addstore -f Root "rootCA-for-clients.cer"
if errorlevel 1 (
    echo.
    echo [失败] 安装出错，见上面的提示。
    pause
    exit /b 1
)

echo.
echo [完成] 根证书已安装。
echo        1) 关掉所有 Chrome 窗口再重新打开
echo        2) 访问 https://服务器IP  （地址栏应显示锁形图标）
echo        3) 地址栏右上出现安装图标，或 菜单 - 保存并分享 - 安装页面为应用
echo.
pause
