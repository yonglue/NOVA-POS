"""NOVA POS License 签发工具。

两种用法：
1. 交互向导（推荐，日常签发）：
       .venv/bin/python scripts/make_license.py
2. 批量参数（脚本/自动化）：
       .venv/bin/python scripts/make_license.py \
         --machine-id A981BF80FC4C0AAA \
         --sources "machine_guid,cpu" \
         --customer "Cliente XXX" \
         --days 365 \
         --out release/license_ClienteXXX.json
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

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

DEFAULT_KEY = "keys/license_private.pem"
VALID_SOURCES = ("machine_guid", "baseboard", "cpu")


def build_payload(machine_id, customer_name, sources, days, edition):
    now = datetime.datetime.now(datetime.timezone.utc)
    return {
        "license_id": uuid.uuid4().hex,
        "machine_id": machine_id,
        "fingerprint_sources": sources,
        "customer": customer_name,
        "issued_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "expires_at": (now + datetime.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "features": ["all"],
        "edition": edition,
    }


def sign_document(payload, key_path):
    with open(key_path, "rb") as f:
        private_key = serialization.load_pem_private_key(f.read(), password=None)

    payload_bytes = json.dumps(
        payload, separators=(",", ":"), sort_keys=True
    ).encode("utf-8")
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


def write_license(doc, out_path):
    out_path = Path(out_path).expanduser()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_name(out_path.name + ".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(out_path)
    return out_path


def _print_summary(payload, out_path):
    print("\n" + "=" * 56)
    print("✅ License 签发成功")
    print("=" * 56)
    print(f"客户：      {payload['customer']}")
    print(f"机器码：    {payload['machine_id']}")
    print(f"指纹源：    {', '.join(payload['fingerprint_sources'])}")
    print(f"类型：      {payload['edition']}")
    print(f"到期：      {payload['expires_at']}")
    print(f"文件：      {out_path}")
    print("=" * 56)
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
    parts = [p.strip() for p in value.replace("，", ",").split(",") if p.strip()]
    if not parts:
        return "", "Sources 不能为空，例如 machine_guid,cpu。"
    unknown = [p for p in parts if p not in VALID_SOURCES]
    if unknown:
        return "", f"未知指纹源：{', '.join(unknown)}；只能是 {', '.join(VALID_SOURCES)}。"
    return ",".join(parts), None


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

    machine_id = _ask(
        "2. 客户机器码（Machine ID，16 位）",
        validator=_validate_machine_id,
    )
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
        days, _ = _ask("   有效天数", default="365", validator=_validate_days)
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
        saved = write_license(doc, out_path)
    except Exception as exc:
        print(f"\n❌ 签发失败：{exc}")
        return 2

    _print_summary(payload, saved)
    return 0


def batch(args):
    machine_id = (args.machine_id or input("1. 请输入客户的机器码 (16位，例如 88031962551DBD2D): ")).strip().upper()
    if not machine_id:
        print("❌ 机器码不能为空！")
        return 1

    if args.customer:
        customer_name = args.customer
    elif args.machine_id:
        customer_name = "Cliente Trial" if args.trial else "Cliente Oficial"
    else:
        customer_name = input("2. 请输入客户名称/备注 (可直接回车跳过): ").strip() or "Cliente Oficial"

    if args.sources:
        sources = [s.strip() for s in args.sources.split(",") if s.strip()]
    elif args.machine_id:
        # 批量模式默认 machine_guid；客户是双源/三源时必须显式 --sources。
        sources = ["machine_guid"]
    else:
        sources_input = input("3. 请确认指纹源 (逗号分隔，回车默认 machine_guid,baseboard,cpu): ").strip()
        sources = (
            [s.strip() for s in sources_input.split(",") if s.strip()]
            if sources_input
            else ["machine_guid", "baseboard", "cpu"]
        )

    days = 30 if args.trial else args.days
    edition = "trial" if args.trial else args.edition
    payload = build_payload(machine_id, customer_name, sources, days, edition)

    try:
        doc = sign_document(payload, args.key)
        out_path = Path(args.out) if args.out else Path.home() / "Desktop" / f"license_{machine_id}.json"
        saved = write_license(doc, out_path)
    except Exception as exc:
        print(f"\n❌ 签发失败：{exc}")
        return 2

    _print_summary(payload, saved)
    return 0


def main():
    # 不带任何参数 → 交互向导
    if len(sys.argv) == 1:
        return interactive()

    parser = argparse.ArgumentParser(description="NOVA POS 授权文件生成工具")
    parser.add_argument("--machine-id", help="客户机器码")
    parser.add_argument("--customer", help="客户名称/备注")
    parser.add_argument("--sources", help="指纹源，逗号分隔；必须与客户 Sources 完全一致")
    parser.add_argument("--days", type=int, default=3650, help="有效天数；试用默认 30")
    parser.add_argument("--edition", default="full", choices=["trial", "full"], help="授权类型")
    parser.add_argument("--trial", action="store_true", help="快捷签发 30 天 trial 授权")
    parser.add_argument("--out", help="输出文件路径")
    parser.add_argument("--key", default=DEFAULT_KEY, help="私钥路径；私钥不要放到客户机")
    args = parser.parse_args()

    return batch(args)


if __name__ == "__main__":
    sys.exit(main())
