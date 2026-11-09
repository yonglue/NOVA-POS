# NSSM 放置说明

## 是什么
NSSM（Non-Sucking Service Manager）把普通程序注册为 Windows 服务。

## 为什么用它
Windows 自带的 sc create 无法配置工作目录、日志、崩溃自动重启。
NSSM 支持：崩溃自动重启、日志轮转、依赖其他服务。

## 下载
- 官网：https://nssm.cc/download
- 版本：2.24（最新稳定版）
- 文件：nssm-2.24.zip（约 300 KB）

## 解压取文件
解压后目录结构：
  nssm-2.24/win32/nssm.exe  <- 32 位，不要
  nssm-2.24/win64/nssm.exe  <- 64 位，要这个

只取 win64/nssm.exe。

## 放置位置
放到 C:\TOS-ERP\deploy\nssm.exe
即与 install_service.bat、uninstall_service.bat 同目录。

## 校验
命令行运行：
  nssm version

应输出：
  nssm 2.24

## 安全提示
- NSSM 是开源工具，无病毒
- 建议下载后核对 SHA256（官网有哈希）
- 2.24 是 2014 年发布，虽老但稳定，是行业事实标准
