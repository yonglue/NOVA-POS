# 无人值守安装（静默 / 批量装机）

面向新门店装机、远程部署和多台分店批量安装：`NovaPOS_Setup_<version>.exe` 全程不弹向导、不需要点下一步，
所有安装期选择通过命令行参数传入。

> 适用版本：4.12.9 及之后（安装器内置 `/ROLE=`、`/PRINTHOST=` 参数解析）。
> 交互式双击安装的流程不变，见 `docs/WINDOWS_INSTALL_ACCEPTANCE.md`。

## 一分钟上手

把安装包装到任意目录（或 U 盘），以**管理员身份**的 PowerShell / CMD 执行（例：打印主机）：

```bat
NovaPOS_Setup_4.12.9.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART ^
  /PGPASSWORD=TuClaveDePostgres /ROLE=host
```

收银分机（热敏机插在主机 `192.168.0.8` 上）：

```bat
NovaPOS_Setup_4.12.9.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART ^
  /PGPASSWORD=TuClaveDePostgres /ROLE=client /PRINTHOST=192.168.0.8
```

不接热敏机（纯收银/管理，不装打印代理）：

```bat
NovaPOS_Setup_4.12.9.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART ^
  /PGPASSWORD=TuClaveDePostgres /ROLE=none
```

`/PGPASSWORD` 是 **postgres 超级用户密码**：

- 本机还没装 PostgreSQL 16 → 安装器会自动静默安装，并把 postgres 密码设成这个值；
- 本机已装 PostgreSQL → 填现有的 postgres 密码，安装器用它建库和建应用账号。

## 参数说明

| 参数 | 必填 | 说明 |
| --- | --- | --- |
| `/VERYSILENT` | 静默安装必填 | Inno Setup 标准参数：不显示向导界面 |
| `/SUPPRESSMSGBOXES` | 建议 | 静默模式下抑制提示框（失败信息会写入安装日志和 `logs\post_install.log`） |
| `/NORESTART` | 建议 | 安装器不自动重启电脑 |
| `/PGPASSWORD=<密码>` | **静默安装必填** | postgres 超级用户密码（不能含双引号 `"`） |
| `/ROLE=host\|client\|none` | 建议必填 | 打印代理角色：`host`=本机插 USB 热敏机（开 9100 中继）；`client`=经另一台打印主机打印（需配 `/PRINTHOST=`）；`none`=不装打印代理。**不传时沿用向导任务页的默认勾选（会要求打印主机 IP，容易失败）**，所以无人值守请始终显式传入 |
| `/PRINTHOST=<IPv4>` | `/ROLE=client` 必填 | 插热敏机那台打印主机的局域网 IP，例如 `192.168.0.8` |
| `/DIR="D:\NovaPOS"` | 可选 | Inno Setup 标准参数：改安装目录（默认 `C:\NovaPOS`） |
| `/LOG="C:\nova-install.log"` | 可选 | 把安装器日志写到指定文件，排查失败时很有用 |

所有应用级状态（数据库、`.env`、`license.json`、打印代理配置、备份）都在 `C:\NovaPOS`（或 `/DIR` 指定目录）下，
与安装器参数无关。

## 安装过程做了什么（与交互安装一致）

1. 若缺 WebView2 Runtime → 用随包引导程序静默安装；
2. 缺 PostgreSQL 16 → 静默安装 PG16；写 `.env`、随机生成业务库密码、JWT secret、superadmin 救援密码；
3. `NovaPOS.exe --init-db` 初始化数据库并校验应用账号连接；
4. 注册并启动 Windows 服务 `NovaPOS-Backend`（NSSM，自动启动、依赖 PostgreSQL 服务）；
5. 防火墙放行 TCP 8000；创建每日 03:00 备份计划任务 `NovaPOS-Backup`；
6. 按 `/ROLE=` 配置打印代理（host：探测 POS-80 队列、放行 9100；client：创建 TCP/IP 端口指向 `/PRINTHOST=`）并装登录自启；
7. 按 `/DIR` 写 `instance\lan_info.txt`（局域网访问地址 `http://<本机IP>:8000`）；
8. 首次安装会写 `instance\setup_required` 标记：首次打开页面进入创建店主账号向导（无人值守也一样，由店主首次打开时完成）。

## 判断安装成功

- **进程退出码**：`0` 为成功；非 0 表示失败，`/LOG=` 指定日志里能看到具体原因。
- **后端服务**：`sc query NovaPOS-Backend` 状态为 `RUNNING`；或浏览器打开 `http://<本机IP>:8000`。
- **日志**：`<安装目录>\logs\post_install.log` 末尾是 `[INFO] ... post_install done`；打印角色日志在 `logs\print-role.log`、`logs\print-agent-doctor.log`。
- **救援账号**：`<安装目录>\superadmin.txt`（仅本机 Administrators/SYSTEM 可读）记录 `superadmin` 随机密码，供无法登录时使用；`lan_info.txt` 记录局域网地址。

## 批量装机建议（PowerShell 循环示例）

把安装包放到共享目录或 U 盘，在每台目标机以管理员 PowerShell 运行（按实际 IP / 角色改参数）：

```powershell
$setup = "D:\install\NovaPOS_Setup_4.12.9.exe"
$common = @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/PGPASSWORD=TuClaveDePostgres")

# 主机（插热敏机）
$p = Start-Process -FilePath $setup -ArgumentList ($common + "/ROLE=host") -Wait -PassThru
if ($p.ExitCode -ne 0) { Write-Error "install failed: $($p.ExitCode)" }

# 分机（连主机 192.168.0.8）
# $p = Start-Process -FilePath $setup -ArgumentList ($common + "/ROLE=client", "/PRINTHOST=192.168.0.8") -Wait -PassThru
```

> 每台机器的 `superadmin.txt` 密码不同，装机完成后请分别留存；分机的打印主机 IP 必须是主机在路由器上
> 预留固定 IP 后的地址（否则路由器换 IP 后分机打印会失联）。

## 静默升级注意事项

- 静默升级（覆盖安装已有目录）同样要传 `/PGPASSWORD=`（现有 postgres 密码）和 `/ROLE=`（与当前这台机器的角色一致，
  否则打印角色会被改掉）；升级前会自动做数据库快照备份到 `backups\pre-upgrade-<时间>\`。
- 升级模式下不会重置业主账号，也不会显示 Setup 向导。
- 静默安装如果缺参数（缺 `/PGPASSWORD=`，或 `/ROLE=client` 缺 `/PRINTHOST=`，或 `/ROLE=` 值不是 host/client/none），
  安装器会在开始前直接失败退出，并把原因写进安装日志，不会装到一半。
- 每次安装/升级后 `post_install.bat` 会把 PostgreSQL 超级用户密码写到 `instance\pg_super.txt`（ACL 仅
  Administrators + SYSTEM），并删除一次性计划任务 `NovaPOS-Update`。应用内自动更新靠这份文件把 `/PGPASSWORD=`
  传给安装器（详见 `docs/IN_APP_UPDATE.md`）；它不替代上面的手动静默安装参数。

## 当前验证状态

- 安装器脚本改动（`/ROLE=`、`/PRINTHOST=`、静默参数校验、`Check: WantPrintAgent`）已通过 GitHub Actions 的
  Inno Setup 编译验证；**真机静默安装/升级的实际行为仍需在 Windows 机器上按本节命令实测**（见
  `docs/WINDOWS_INSTALL_ACCEPTANCE.md`）。