# NOVA POS · 税控打印代理（Print Agent）

跑在**收银机**上。服务器够不到收银机的 COM 口，所以服务器只做 HTTP 转发，
这台机器上的 Agent 用同一套 `app.fiscal.drivers` 真打。

```
收银机浏览器 → 门店服务器 → (HTTP) → 本机 Agent → COM3 → 税控机
```

## 什么时候需要

- 一台收银机、打印机就插在服务器那台机器上 → **不需要**，后端直连即可
- 多台收银机、每台各接一台税控机 → **需要**，每台收银机装一个

## 安装

1. 在收银机上装 Python 3.12，把整个项目目录拷过去（或装打包好的 `NovaPOSAgent.exe`）
2. `pip install -r requirements-prod.txt`
3. 复制 `agent/agent.config.example.json` 为 `agent/agent.config.json`，改：

| 字段 | 说明 |
| :--- | :--- |
| `terminal_id` | 这台收银机的机器码，必须和浏览器里 `X-Terminal-Id` 一致（打开 POS，看「Caja (equipo)」那一栏） |
| `agent_key` | 与服务器终端配置里的 `agent_key` 一致；用 `POST /api/fiscal/agents/pairing-key` 生成 |
| `driver_key` | 真正的机器型号：`hka80` / `pp9` / `rigazsa_serial` / `rigazsa_dll` |
| `connection_config.port` | Windows 上是 `COM3` 这种；macOS 是 `/dev/cu.usbserial-*` |
| `server_url` | 门店服务器地址，用来发心跳（不填就不注册，只能本机调试） |
| `advertise_host` | 收银机在局域网里的 IP，服务器要能回连这个地址 |

4. 启动：

```
python agent/nova_print_agent.py --config agent/agent.config.json
```

Windows 开机自启建议用 NSSM（见 `deploy/nssm_setup.md` 同款做法），
服务名 `NovaPOSPrintAgent`，工作目录设为项目根。

## 服务器侧怎么指向 Agent

**推荐从界面配**：Sistema → Terminal fiscal → 机型选「Por agente de impresión (red)」，
填地址和密钥、选被代理的机型，点「Probar conexión」确认活着再保存。
密钥用同一张卡片上的「Generar clave」生成——明文只出现一次，直接贴进下面的
`agent.config.json`（`agent_key`）。生成新密钥会让旧密钥立刻失效。

也可以直接打 API：

```json
POST /api/fiscal/terminals
{
  "code": "CAJA1-HKA",
  "name": "Caja 1 · HKA80",
  "driver_key": "agent",
  "agent_url": "http://192.168.1.21:8765",
  "agent_key": "nva_...",
  "upstream_driver_key": "hka80"
}
```

`connection_type` 由服务器按驱动能力写成 `agent`，不用前端传。
`agent_key` 只写不读：留空表示沿用已存的值，传空串才会清掉。

生成/轮换密钥：

```json
POST /api/fiscal/agents/pairing-key
{"fiscal_terminal_id": 3}
```

保存前试连一台还没落库的 Agent（只打 `/health`，不碰串口）：

```json
POST /api/fiscal/agents/test
{"base_url": "http://192.168.1.21:8765", "agent_key": "nva_..."}
```

编辑已有终端时前端拿不到明文密钥，可以只传 `terminal_code`，由服务器取
库里那份去试。

再把这台终端绑到工位（P1）：

```json
POST /api/fiscal/bindings
{"terminal_id": "caja-1", "fiscal_terminal_id": 3, "label": "Caja 1"}
```

## 自检

```bash
curl -H "Authorization: Bearer <agent_key>" http://192.168.1.21:8765/health
```

返回 `{"status":"ok", ... "serial_ports":[...]}` 就通了。

`POST /probe` 能拿到机器状态；端口不对会返回
`{"detail":{"code":"CONNECTION","message":"No se pudo abrir el puerto ..."}}`。

## 安全

- 配了 `agent_key` 后，不带 Bearer 或带错的请求一律 401
- **没配** `agent_key` 时只接受 `127.0.0.1` 回环请求，局域网访问直接拒
- Agent 不做业务判断：金额、税率、发票号都以服务器传来的单据为准
