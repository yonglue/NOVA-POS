#!/usr/bin/env python3
"""离线签发 TOS ERP License。私钥必须在本机 keys/license_private.pem。"""
import argparse
import base64
import csv
import json
import sys
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path

try:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
except ImportError:
    print("需要 cryptography: pip install cryptography", file=sys.stderr)
    sys.exit(1)

DEFAULT_PRIV = Path("keys/license_private.pem")
DEFAULT_LEDGER = Path("licenses/ledger.csv")

def canonical_json(payload: dict) -> bytes:
    """与 verifier 严格一致：sort_keys + 紧凑分隔符 + UTF-8。"""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

def sign_payload(payload: dict, priv_path: Path) -> str:
    priv = serialization.load_pem_private_key(priv_path.read_bytes(), password=None)
    sig = priv.sign(
        canonical_json(payload),
        padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH),
        hashes.SHA256(),
    )
    return base64.b64encode(sig).decode("ascii")

def append_ledger(ledger: Path, payload: dict) -> None:
    ledger.parent.mkdir(parents=True, exist_ok=True)
    new_file = not ledger.exists()
    with ledger.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["license_id", "customer", "machine_id", "issued_at", "expires_at", "edition", "max_clients"])
        w.writerow([payload["license_id"], payload["customer"], payload["machine_id"],
                    payload["issued_at"], payload["expires_at"], payload["edition"], payload["max_clients"]])

def parse_expires(s: str) -> str:
    s = s.strip()
    if s.lower() in ("perpetual", "forever", "永久"):
        return "2099-12-31T23:59:59Z"
    dt = datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")

def main() -> int:
    ap = argparse.ArgumentParser(description="签发 TOS ERP License")
    ap.add_argument("--machine-id", required=True, help="客户主机 machine_id（16 位）")
    ap.add_argument("--customer", required=True, help="客户名称")
    ap.add_argument("--expires", required=True, help="到期日 YYYY-MM-DD 或 perpetual")
    ap.add_argument("--features", default="pos,inventory,multi_currency,purchase,reports")
    ap.add_argument("--max-clients", type=int, default=5)
    ap.add_argument("--edition", default="standard", choices=["standard", "pro"])
    ap.add_argument("--sources", default="machine_guid,baseboard,cpu",
                    help="签发时客户提供的有效采集源，逗号分隔")
    ap.add_argument("--private-key", default=str(DEFAULT_PRIV))
    ap.add_argument("--out", required=True, help="输出 license.json 路径")
    ap.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    a = ap.parse_args()

    mid = a.machine_id.strip().upper()
    if len(mid) != 16 or not all(c in "0123456789ABCDEF" for c in mid):
        print(f"❌ machine_id 格式错误：{mid}（须为 16 位大写十六进制）", file=sys.stderr)
        return 1

    priv_path = Path(a.private_key)
    if not priv_path.exists():
        print(f"❌ 私钥不存在：{priv_path}", file=sys.stderr)
        return 1

    now = datetime.now(timezone.utc)
    payload = {
        "license_id": str(uuid.uuid4()),
        "customer": a.customer.strip(),
        "machine_id": mid,
        "fingerprint_sources": [s.strip() for s in a.sources.split(",") if s.strip()],
        "issued_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "expires_at": parse_expires(a.expires),
        "features": [f.strip() for f in a.features.split(",") if f.strip()],
        "max_clients": a.max_clients,
        "edition": a.edition,
    }

    signature = sign_payload(payload, priv_path)
    license_doc = {"payload": payload, "signature": signature}

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(license_doc, indent=2, ensure_ascii=False), encoding="utf-8")

    append_ledger(Path(a.ledger), payload)

    print(f"✅ License 已签发")
    print(f"   license_id : {payload['license_id']}")
    print(f"   customer   : {payload['customer']}")
    print(f"   machine_id : {payload['machine_id']}")
    print(f"   expires_at : {payload['expires_at']}")
    print(f"   输出       : {out}")
    print(f"   台账       : {a.ledger}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
