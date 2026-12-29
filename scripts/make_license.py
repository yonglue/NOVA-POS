"""NOVA POS License 签发工具。

两种用法：
1. 交互向导（推荐，日常签发）：
       .venv/bin/python scripts/make_license.py
   机器码/Sources 可直接粘贴客户 JSON、两行文本（Machine ID / Sources）、
   16 位机器码，或填写 JSON / machine_id.txt 的文件路径。
2. 批量参数（脚本/自动化）：
       .venv/bin/python scripts/make_license.py \
         --json release/machine_id.json \
         --customer "Cliente XXX" \
         --days 365 \
         --out release/license_ClienteXXX.json

   或显式传 --machine-id + --sources（缺 --sources 会直接报错，避免签出坏 License）。
"""
from __future__ import annotations

import argparse
import base64
import datetime
import json
import re
import sys
import uuid
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

DEFAULT_KEY = "keys/license_private.pem"
VALID_SOURCES = ("machine_guid", "baseboard", "cpu")
PUBLIC_KEY_NAMES = ("license_public.pem", "license_public_legacy.pem")


def _canonical_payload(payload):
    """与 app/license/verifier.py 的 _canonical 保持完全一致（含中文/重音客户名）。"""
    return json.dumps(
        payload, separators=(",", ":"), sort_keys=True, ensure_ascii=False
    ).encode("utf-8")


def _normalize_limit(value):
    if value is None or value == "":
        return None
    number = int(value)
    return number if number >= 0 else None


def build_payload(machine_id, customer_name, sources, days, edition,
                  features=None, limits=None):
    now = datetime.datetime.now(datetime.timezone.utc)
    payload = {
        "license_id": uuid.uuid4().hex,
        "machine_id": machine_id,
        "fingerprint_sources": sources,
        "customer": customer_name,
        "issued_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "expires_at": (now + datetime.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "features": list(features) if features else ["all"],
        "edition": edition,
    }
    if limits:
        cleaned = {key: _normalize_limit(val) for key, val in limits.items() if val is not None and val != ""}
        if cleaned:
            payload["limits"] = cleaned
    return payload


def sign_document(payload, key_path):
    with open(key_path, "rb") as f:
        private_key = serialization.load_pem_private_key(f.read(), password=None)

    payload_bytes = _canonical_payload(payload)
    signature = private_key.sign(
        payload_bytes,
        padding.PSS(
            mgf=padding.MGF1(hashes.SHA256()),
            salt_length=padding.PSS.MAX_LENGTH,
        ),
        hashes.SHA256(),
    )
    return {
        "payload": payload,
        "signature": base64.b64encode(signature).decode("utf-8"),
    }


def verify_document(doc, key_path):
    """用公钥自检签发出的文档；返回 ok / skipped，验签失败抛 RuntimeError。"""
    key_dir = Path(key_path).expanduser().resolve().parent
    candidates = [key_dir / name for name in PUBLIC_KEY_NAMES]
    if not any(p.is_file() for p in candidates):
        candidates = [Path("keys") / name for name in PUBLIC_KEY_NAMES]
    keys = [p for p in candidates if p.is_file()]
    if not keys:
        return "skipped"

    signed = _canonical_payload(doc["payload"])
    sig = base64.b64decode(doc["signature"], validate=True)
    for path in keys:
        pub = serialization.load_pem_public_key(path.read_bytes())
        try:
            pub.verify(
                sig,
                signed,
                padding.PSS(
                    mgf=padding.MGF1(hashes.SHA256()),
                    salt_length=padding.PSS.MAX_LENGTH,
                ),
                hashes.SHA256(),
            )
            return "ok"
        except InvalidSignature:
            continue
    raise RuntimeError("自检失败：生成的签名无法通过 keys/license_public.pem 验签")


def write_license(doc, out_path):
    out_path = Path(out_path).expanduser()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_name(out_path.name + ".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(out_path)
    return out_path


def _local_time(utc_text):
    dt = datetime.datetime.strptime(utc_text, "%Y-%m-%dT%H:%M:%SZ").replace(
        tzinfo=datetime.timezone.utc
    )
    return dt.astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")


def _print_summary(payload, out_path, self_check="skipped"):
    print("\n" + "=" * 56)
    print("✅ License 签发成功")
    print("=" * 56)
    print(f"客户：      {payload['customer']}")
    print(f"机器码：    {payload['machine_id']}")
    print(f"指纹源：    {', '.join(payload['fingerprint_sources'])}")
    print(f"类型：      {payload['edition']}")
    print(f"到期：      {payload['expires_at']}")
    print(f"本地到期：  {_local_time(payload['expires_at'])}")
    if self_check == "ok":
        print("自检：      ✅ 公钥验签通过")
    else:
        print("自检：      ⚠ 未找到公钥，跳过验签自检")
    print(f"文件：      {out_path}")
    print("=" * 56)
    if payload["edition"] == "full" and payload.get("expires_at"):
        try:
            expires = datetime.datetime.strptime(
                payload["expires_at"], "%Y-%m-%dT%H:%M:%SZ"
            ).replace(tzinfo=datetime.timezone.utc)
            days_left = (expires - datetime.datetime.now(datetime.timezone.utc)).total_seconds() / 86400
            if days_left <= 3:
                print(f"⚠ 短期授权：仅约 {max(days_left, 0):.1f} 天，请确认是否符合预期。")
        except Exception:
            pass
    print("\n发给客户后，二选一：")
    print("  1. 复制到 C:\\NovaPOS\\license.json，然后重启服务")
    print("  2. 打开软件里的“激活许可证”，粘贴 JSON 内容")
    print()


def _ask(prompt, default=None, required=True, validator=None):
    """循环询问，直到拿到合法值；空输入使用默认值。"""
    while True:
        suffix = f" [{default}]" if default else ""
        raw = input(f"{prompt}{suffix}: ").strip()
        value = raw or (default or "")
        if not value:
            if required:
                print("  不能为空，请重新输入。")
                continue
            return ""
        if validator:
            cleaned, error = validator(value)
            if error:
                print(f"  {error}")
                continue
            return cleaned
        return value


def _validate_machine_id(value):
    value = value.strip().upper().replace(" ", "")
    if not re.fullmatch(r"[A-F0-9]{16}", value):
        return value, "机器码应为 16 位十六进制，例如 A981BF80FC4C0AAA。"
    return value, None


def _validate_sources(value):
    if isinstance(value, (list, tuple)):
        parts = [str(p).strip() for p in value if str(p).strip()]
    else:
        text = str(value or "").strip()
        text = re.sub(
            r"^(?:Sources|Fuentes|fingerprint_sources|指纹源)\s*[:：]\s*",
            "",
            text,
            flags=re.IGNORECASE,
        )
        parts = [
            p.strip()
            for p in text.replace("，", ",").split(",")
            if p.strip()
        ]
    if not parts:
        return "", "Sources 不能为空，例如 machine_guid,cpu。"
    unknown = [p for p in parts if p not in VALID_SOURCES]
    if unknown:
        return "", f"未知指纹源：{', '.join(unknown)}；只能是 {', '.join(VALID_SOURCES)}。"
    return ",".join(parts), None


def _json_complete(text):
    """粗判 JSON 文本是否已闭合，用于支持多行粘贴。"""
    depth = 0
    in_str = False
    esc = False
    seen = False
    for ch in text:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in "{[":
            depth += 1
            seen = True
        elif ch in "}]":
            depth -= 1
    return seen and depth <= 0 and not in_str


def _extract_machine_info(data):
    """从 dict（/api/license/machine_id 返回、machine_id.json 或 license payload）取 machine_id/sources。"""
    if not isinstance(data, dict):
        return None
    if isinstance(data.get("payload"), dict):
        data = data["payload"]
    mid = None
    for key in ("machine_id", "machineId", "MachineId", "Machine ID", "machineID"):
        if data.get(key):
            mid = data[key]
            break
    if not mid:
        return None
    sources = None
    for key in ("sources", "fingerprint_sources", "Sources", "Fuentes", "指纹源"):
        if data.get(key) is not None:
            sources = data[key]
            break
    return str(mid), sources


def parse_machine_info(text):
    """解析客户机器信息（JSON / 两行文本 / 纯机器码 / 文件路径）。

    返回 (machine_id | None, sources_text | None, error | None)。
    """
    raw = (text or "").strip().lstrip("\ufeff")
    if not raw:
        return None, None, "输入不能为空。"

    if "\n" not in raw:
        path = Path(raw).expanduser()
        if path.is_file():
            try:
                raw = path.read_text(encoding="utf-8-sig").strip()
            except Exception as exc:
                return None, None, f"读取文件失败：{exc}"

    if raw.startswith("{"):
        try:
            data = json.loads(raw)
        except Exception as exc:
            return None, None, f"JSON 格式不正确：{exc}"
        extracted = _extract_machine_info(data)
        if not extracted:
            return None, None, "JSON 中找不到 machine_id 字段。"
        mid_raw, src_raw = extracted
        mid, err = _validate_machine_id(mid_raw)
        if err:
            return None, None, err
        if src_raw is None or src_raw == "":
            return mid, None, None
        src, err = _validate_sources(src_raw)
        if err:
            return None, None, err
        return mid, src, None

    mid_match = re.search(
        r"(?:Machine\s*ID|machine_id|机器码)\s*[:：]\s*([0-9A-Fa-f]{16})", raw
    )
    src_match = re.search(
        r"(?:Sources|Fuentes|fingerprint_sources|指纹源)\s*[:：]\s*([A-Za-z0-9_,， \t]+)",
        raw,
    )
    if mid_match:
        mid, err = _validate_machine_id(mid_match.group(1))
        if err:
            return None, None, err
        if src_match:
            src, err = _validate_sources(src_match.group(1).strip())
            if err:
                return None, None, err
            return mid, src, None
        return mid, None, None

    mid, err = _validate_machine_id(raw)
    if err:
        return (
            None,
            None,
            "无法识别：请粘贴 JSON、两行文本（Machine ID / Sources）、16 位机器码，或填写文件路径。",
        )
    return mid, None, None


def _validate_days(value):
    try:
        days = int(value)
    except ValueError:
        return value, "天数必须是整数。"
    if days < 1 or days > 36500:
        return value, "天数应在 1 到 36500 之间。"
    return days, None


def _safe_filename(value):
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", value).strip("_")
    return slug[:40] or "Cliente"


def interactive():
    print("=" * 56)
    print(" NOVA POS License 签发向导")
    print("=" * 56)
    print("直接回车使用方括号里的默认值。\n")

    key_path = _ask("1. 私钥路径", DEFAULT_KEY)
    if not Path(key_path).expanduser().is_file():
        print(f"\n❌ 找不到私钥：{key_path}")
        print("私钥只应保存在你自己的签发电脑上，不要发给客户。")
        return 2

    print("2. 客户机器信息：粘贴机器码 / 两行文本 / JSON，或填写文件路径")
    print('   JSON 示例：{"machine_id":"A981BF80FC4C0AAA","sources":["machine_guid","cpu"]}')
    while True:
        first = input("   机器信息: ").strip()
        if not first:
            print("  不能为空，请重新输入。")
            continue
        if first.startswith("{") and not _json_complete(first):
            print("  （检测到多行 JSON，继续粘贴直到 } 结束；Ctrl+C 取消）")
            lines = [first]
            while not _json_complete("\n".join(lines)):
                try:
                    lines.append(input("   ... "))
                except EOFError:
                    break
            raw_info = "\n".join(lines)
        else:
            raw_info = first
        machine_id, parsed_sources, err = parse_machine_info(raw_info)
        if err:
            print(f"  {err}")
            continue
        break

    if parsed_sources:
        sources_text = parsed_sources
        print(f"3. 客户 Sources：{sources_text}（已从输入读取）")
    else:
        sources_text = _ask(
            "3. 客户 Sources（逗号分隔，顺序必须一致）",
            default="machine_guid,cpu",
            validator=_validate_sources,
        )
    customer = _ask("4. 客户名称/备注", default="Cliente Oficial", required=False)

    print("\n5. 授权类型")
    print("   1) 30 天试用（trial）")
    print("   2) 正式授权 365 天（full）")
    print("   3) 正式授权，自定义天数（full）")
    choice = _ask("   选择", default="2", validator=lambda v: (v, None) if v in {"1", "2", "3"} else (v, "请输入 1、2 或 3。"))

    if choice == "1":
        days, edition = 30, "trial"
    elif choice == "2":
        days, edition = 365, "full"
    else:
        days = _ask("   有效天数", default="365", validator=_validate_days)
        edition = "full"

    safe_customer = _safe_filename(customer)
    default_out = f"release/license_{safe_customer}_{machine_id}.json"
    out_path = _ask("6. 输出文件", default=default_out)

    payload = build_payload(
        machine_id=machine_id,
        customer_name=customer,
        sources=[p.strip() for p in sources_text.split(",") if p.strip()],
        days=days,
        edition=edition,
    )

    print("\n" + "-" * 56)
    print("请确认：")
    print(f"  客户：    {customer}")
    print(f"  机器码：  {machine_id}")
    print(f"  指纹源：  {sources_text}")
    print(f"  类型：    {edition}")
    print(f"  有效：    {days} 天")
    print(f"  到期：    {payload['expires_at']}")
    print(f"  输出：    {out_path}")
    print("-" * 56)
    confirm = input("确认签发？(Y/n): ").strip().lower()
    if confirm not in {"", "y", "yes", "是"}:
        print("已取消。")
        return 1

    try:
        doc = sign_document(payload, key_path)
        self_check = verify_document(doc, key_path)
        saved = write_license(doc, out_path)
    except Exception as exc:
        print(f"\n❌ 签发失败：{exc}")
        return 2

    _print_summary(payload, saved, self_check)
    return 0


def batch(args):
    machine_id = None
    sources_text = None

    if args.machine_json:
        mid, src, err = parse_machine_info(args.machine_json)
        if err:
            print(f"❌ {err}")
            return 1
        machine_id, sources_text = mid, src

    if args.machine_id:
        mid, err = _validate_machine_id(args.machine_id)
        if err:
            print(f"❌ {err}")
            return 1
        if machine_id and machine_id != mid:
            print("❌ --machine-id 与 --json 里的 machine_id 不一致。")
            return 1
        machine_id = mid

    if args.sources:
        src, err = _validate_sources(args.sources)
        if err:
            print(f"❌ {err}")
            return 1
        if sources_text and sources_text != src:
            print("❌ --sources 与输入里的 Sources 不一致。")
            return 1
        sources_text = src

    if not machine_id:
        machine_id = _ask(
            "1. 客户机器码（Machine ID，16 位）",
            validator=_validate_machine_id,
        )

    if args.customer:
        customer_name = args.customer
    else:
        customer_name = "Cliente Trial" if args.trial else "Cliente Oficial"

    if not sources_text:
        if args.machine_id or args.machine_json:
            print("❌ 批量模式缺少 Sources，拒绝签发。")
            print("   Sources 必须与客户机完全一致，可从许可证页或 get_machine_id.ps1 获取。")
            print('   修复示例：--sources "machine_guid,cpu"   或   --json 客户机器信息.json')
            return 1
        sources_text = _ask(
            "2. 客户 Sources（逗号分隔，顺序必须一致）",
            default="machine_guid,cpu",
            validator=_validate_sources,
        )

    days = 30 if args.trial else args.days
    edition = "trial" if args.trial else args.edition
    if days < 1 or days > 36500:
        print("❌ 有效天数应在 1 到 36500 之间。")
        return 1
    sources = [p.strip() for p in sources_text.split(",") if p.strip()]
    features = [f.strip() for f in args.features.split(",") if f.strip()] if args.features else None
    limits = {
        "stores": args.stores,
        "terminals": args.terminals,
        "warehouses": args.warehouses,
    }
    payload = build_payload(
        machine_id, customer_name, sources, days, edition,
        features=features, limits=limits,
    )

    try:
        doc = sign_document(payload, args.key)
        self_check = verify_document(doc, args.key)
        out_path = Path(args.out) if args.out else Path.home() / "Desktop" / f"license_{machine_id}.json"
        saved = write_license(doc, out_path)
    except Exception as exc:
        print(f"\n❌ 签发失败：{exc}")
        return 2

    _print_summary(payload, saved, self_check)
    return 0


def main():
    # 不带任何参数 → 交互向导
    if len(sys.argv) == 1:
        return interactive()

    parser = argparse.ArgumentParser(description="NOVA POS 授权文件生成工具")
    parser.add_argument("--machine-id", help="客户机器码")
    parser.add_argument("--json", dest="machine_json", help="客户机器信息 JSON（文件路径或 JSON 字符串），含 machine_id 与 sources")
    parser.add_argument("--customer", help="客户名称/备注")
    parser.add_argument("--sources", help="指纹源，逗号分隔；必须与客户 Sources 完全一致")
    parser.add_argument("--days", type=int, default=3650, help="有效天数；试用默认 30")
    parser.add_argument("--edition", default="full", choices=["trial", "full", "basico"], help="授权类型")
    parser.add_argument("--features", help="功能码，逗号分隔；默认 all（全部功能）")
    parser.add_argument("--stores", type=int, help="授权门店数上限；不填表示不限")
    parser.add_argument("--terminals", type=int, help="授权收银终端数上限；不填表示不限")
    parser.add_argument("--warehouses", type=int, help="授权仓库数上限；不填表示不限")
    parser.add_argument("--trial", action="store_true", help="快捷签发 30 天 trial 授权")
    parser.add_argument("--out", help="输出文件路径")
    parser.add_argument("--key", default=DEFAULT_KEY, help="私钥路径；私钥不要放到客户机")
    args = parser.parse_args()

    return batch(args)


if __name__ == "__main__":
    sys.exit(main())
