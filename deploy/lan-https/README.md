# 局域网 HTTPS 一键部署（自签 CA）

## 为什么需要
局域网里 `http://192.168.x.x:8000` 不是"安全上下文"，Chrome 不会给 PWA 安装提示。
本方案用 **mkcert 生成一个只在你公司内网有效的本地 CA**，再用 **Caddy 把 8000 反代成 https://<局域网IP>**，
Chrome 认为它是正规 https，安装图标就出来了。整个过程不联网申请证书、不改动 NOVA POS 本体和数据库。

## 文件说明
| 文件 | 用途 |
|---|---|
| `install_lan_https.ps1` | 在**服务器**上运行（管理员），一次装好 https |
| `uninstall_lan_https.ps1` | 需要撤销时在服务器上运行 |
| `install_root_ca.cmd` | 拷到**每台客户机**，和 `rootCA-for-clients.cer` 放同一目录，双击运行 |

## 服务器上执行
1. 把本目录整个拷到服务器，例如 `C:\NovaPOS\deploy\lan-https\`
2. 右键 `install_lan_https.ps1` → 使用 PowerShell 运行；会弹 UAC，点"是"
   （或管理员 PowerShell：`powershell -ExecutionPolicy Bypass -File .\install_lan_https.ps1`）
3. 脚本自动完成：探测局域网 IP → 下载 mkcert/Caddy → 生成本地 CA 并信任 → 签 IP 证书 →
   生成 `C:\NovaHTTPS\rootCA-for-clients.cer` → 放行防火墙 → 注册 `NovaHTTPS` 服务 → 自检
4. 结束后控制台会打印访问地址和客户机根证书路径

常用参数：
```
# 443 被 IIS 占用时换个端口
powershell -ExecutionPolicy Bypass -File .\install_lan_https.ps1 -HttpsPort 8443
# 多网卡/服务器 IP 特殊时手动指定
powershell -ExecutionPolicy Bypass -File .\install_lan_https.ps1 -LanIp 192.168.1.50
```

## 客户机上执行（每台一次）
1. 从服务器 `C:\NovaHTTPS\` 拷 `rootCA-for-clients.cer` 到客户机
2. 把它和 `install_root_ca.cmd` 放同一目录，双击 `install_root_ca.cmd`，UAC 点"是"
3. 关掉所有 Chrome 窗口，重开 → 访问 `https://<局域网IP>`
4. 地址栏有锁 + 出现安装图标（或 ⋮ → 保存并分享 → 安装页面为应用）

手机同理：把 `.cer` 发过去装一次；iPhone 装完还要去
「设置 → 通用 → 关于本机 → 证书信任设置」里把这张根证书打开。

## 注意
- **服务器 IP 变了证书就失效**，得重跑脚本；建议给服务器设固定 IP。
- 脚本只装 `NovaHTTPS` 一个服务和一条防火墙规则，NOVA POS 的 8000 端口保持不变。
- 日志：`C:\NovaHTTPS\logs\caddy.err.log`、`access.log`
- 如果 https 能打开但页面没数据：多半是前端构建把 API 写成了 `http://127.0.0.1:8000`，
  https 页面会被 mixed content 拦。正确做法是 `VITE_API_BASE` 留空、走相对路径 `/api`。
- 卸载：`uninstall_lan_https.ps1`；要连根证书一起撤，加 `-RemoveRootCA`（客户机上的旧根证书也要手动删）。
