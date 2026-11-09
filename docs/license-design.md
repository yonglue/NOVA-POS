# TOS ERP License 授权方案设计（v1.0）
> 状态：已签字锁定　日期：2026-11-08　作者：技术合伙人

## 1. 威胁模型
- 防：反编译拿公钥、改系统时间、改 License 文件、重置试用、License 拷贝到其他机器
- 不防：RSA-4096 暴力破解、内存 dump。拐点：拷贝成本 > 购买成本

## 2. 机器指纹
- 源：MachineGuid（注册表）、主板序列号、CPU ID（PowerShell CIM，弃用 wmic）
- 不用 MAC（虚拟网卡/VPN 漂移率太高）
- 组合：有效源 ≥ 2 -> join(0x1f) -> SHA256 -> 前 16 位大写
- 不足 2 个源：直接报错

## 3. RSA 密钥
- 算法：RSA-4096 + PSS + SHA-256
- 私钥 keys/license_private.pem：离线保管，gitignore，绝不进交付包
- 公钥 keys/license_public.pem：随 exe 打包
- 签名对象：payload 的 canonical JSON UTF-8 字节

## 4. License 文件格式
文件路径：BASE_DIR/license.json
payload 字段：license_id, customer, machine_id, fingerprint_sources, issued_at, expires_at, features, max_clients, edition
signature：base64(RSA-PSS-SHA256(payload_canonical_json))
校验顺序：先验签 -> 重算指纹 -> 查到期 -> 任一失败拒绝

## 5. 校验时机
- 启动强校验：lifespan 第一步 verify_license，失败 raise，NSSM 标记 FAILED
- 心跳：每 30 分钟重读+验签+重算+时间漂移检测，失败仅告警不杀进程

## 6. 时间漂移
BASE_DIR/.last_check 加密记录上次 UTC。now < last-1天：日志+前端提示，不杀。

## 7. 试用锚点（仅演示版）
双锚点：HKLM\SOFTWARE\TOS-ERP\FirstRun + C:\ProgramData\TOS-ERP\.first_run
试用 License 同样走 RSA 签发，expires_at = 签发日+30天，无特殊代码路径

## 8. 工具
- scripts/gen_keys.py：离线生成密钥对
- scripts/issue_license.py：签发
- scripts/get_machine_id.ps1：客户侧取机器码

## 9. 落地清单
- 新增：app/license/{__init__,fingerprint,verifier,heartbeat}.py
- 改：app/main.py（lifespan 插 verify_license + FileResponse import + dist 路径改 TK_RESOURCE_DIR）
- 改：app/config.py（write_text/mkdir 包 try/except，失败降级 %LOCALAPPDATA%）
- 新增：keys/license_public.pem、build.spec、docs/license-design.md

## 10. desktop_app.py 处置
正式交付不走。授权逻辑作废。保留 scripts/dev/ 作参考。

## 11. 不做的事
- 不做在线激活服务器（离线局域网交付，单点故障）
- 不做功能位运行时开关（v1 只验签+到期）
