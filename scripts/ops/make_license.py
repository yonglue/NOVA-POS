import json
import base64
import datetime
import uuid
import sys
from pathlib import Path
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.asymmetric import padding

def main():
    print("=" * 50)
    print(" TOS ERP 授权文件生成工具")
    print("=" * 50)
    
    machine_id = input("1. 请输入客户的机器码 (16位，例如 88031962551DBD2D): ").strip().upper()
    if not machine_id:
        print("❌ 机器码不能为空！")
        sys.exit(1)
        
    customer_name = input("2. 请输入客户名称/备注 (可直接回车跳过): ").strip() or "Cliente Oficial"
    
    # 默认指纹源（如果没有基板，可以手动只留 ["machine_guid", "cpu"]）
    print("3. 请确认指纹源 (客户发来的 Fuentes，直接回车默认包含 machine_guid, baseboard, cpu):")
    sources_input = input("   输入 (或用逗号分隔): ").strip()
    if sources_input:
        sources = [s.strip() for s in sources_input.split(",")]
    else:
        sources = ["machine_guid", "baseboard", "cpu"]

    payload = {
        "license_id": uuid.uuid4().hex,
        "machine_id": machine_id,
        "fingerprint_sources": sources,
        "customer": customer_name,
        "issued_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "expires_at": (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=3650)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "features": ["all"]
    }

    try:
        with open("keys/license_private.pem", "rb") as f:
            private_key = serialization.load_pem_private_key(f.read(), password=None)

        payload_bytes = json.dumps(payload, separators=(',', ':'), sort_keys=True).encode('utf-8')
        signature = private_key.sign(
            payload_bytes,
            padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH),
            hashes.SHA256()
        )

        lic_data = {
            "payload": payload,
            "signature": base64.b64encode(signature).decode('utf-8')
        }
        
        out_path = Path.home() / "Desktop" / f"license_{machine_id}.json"
        out_path.write_text(json.dumps(lic_data, indent=2), encoding="utf-8")
        
        print("\n" + "=" * 50)
        print(f"✅ 签发成功！")
        print(f"👉 文件已保存到你的桌面: license_{machine_id}.json")
        print("=" * 50)
        
    except Exception as e:
        print(f"\n❌ 签发失败: {e}")

if __name__ == "__main__":
    main()
