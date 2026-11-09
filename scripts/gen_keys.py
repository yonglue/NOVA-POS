#!/usr/bin/env python3
"""离线生成 License RSA-4096 密钥对。私钥绝不进仓库。"""
import argparse
import hashlib
import sys
from pathlib import Path

try:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
except ImportError:
    print("需要 cryptography: pip install cryptography", file=sys.stderr)
    sys.exit(1)

def generate_keypair(private_path: Path, public_path: Path, force: bool) -> None:
    if not force:
        for p in (private_path, public_path):
            if p.exists():
                print(f"错误：{p} 已存在。用 --force 覆盖（会作废已签发 License）", file=sys.stderr)
                sys.exit(1)

    print("⏳ 生成 RSA-4096 密钥对（10-30 秒）...")
    key = rsa.generate_private_key(public_exponent=65537, key_size=4096)
    priv_pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    pub_pem = key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    private_path.parent.mkdir(parents=True, exist_ok=True)
    public_path.parent.mkdir(parents=True, exist_ok=True)
    private_path.write_bytes(priv_pem)
    private_path.chmod(0o600)
    public_path.write_bytes(pub_pem)

    fp = hashlib.sha256(pub_pem).hexdigest()[:32]
    print(f"✅ 私钥：{private_path}")
    print(f"✅ 公钥：{public_path}")
    print(f"   公钥指纹：{fp}")
    print()
    print("⚠️  私钥必须拷到 2 个离线介质，异地存放。绝不进 git、绝不发给客户。")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="生成 License RSA-4096 密钥对")
    ap.add_argument("--private-key", default="keys/license_private.pem")
    ap.add_argument("--public-key", default="keys/license_public.pem")
    ap.add_argument("--force", action="store_true", help="覆盖已存在密钥（危险）")
    a = ap.parse_args()
    generate_keypair(Path(a.private_key), Path(a.public_key), a.force)
