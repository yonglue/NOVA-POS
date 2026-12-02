"""License 验签。

流程（严格按设计文档 2.4）：
  1. 读取 license.json → {payload, signature}
  2. 先用公钥验签 payload 的 canonical JSON
  3. 验签通过后才校验 machine_id / expires_at / license_id
  4. 任一失败 raise LicenseError
"""
from __future__ import annotations
import base64
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
except ImportError as e:
    raise RuntimeError("cryptography 未安装，无法进行 License 校验") from e

from app.license import LicenseError
from app.license.fingerprint import FingerprintError, verify_against

logger = logging.getLogger("tos.license.verifier")


def get_license_path() -> Path:
    from app.config import BASE_DIR
    return Path(BASE_DIR) / "license.json"


def get_public_key_path() -> Path:
    """当前签发公钥路径。保留此函数以兼容旧调用方。"""
    paths = get_public_key_paths()
    if not paths:
        raise LicenseError("公钥文件缺失：keys/license_public.pem")
    return paths[0]


def get_public_key_paths() -> list[Path]:
    """返回需要尝试的公钥路径：当前公钥优先，其次兼容旧版公钥。"""
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if not meipass:
            raise LicenseError("打包环境缺少 _MEIPASS，无法定位公钥")
        root = Path(meipass) / "keys"
    else:
        root = Path(__file__).resolve().parents[2] / "keys"
    return [p for p in (root / "license_public.pem", root / "license_public_legacy.pem") if p.exists()]


def _canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def _load_public_keys() -> list:
    paths = get_public_key_paths()
    if not paths:
        raise LicenseError("公钥文件缺失：keys/license_public.pem")
    keys = []
    for path in paths:
        try:
            keys.append(serialization.load_pem_public_key(path.read_bytes()))
        except Exception as e:
            raise LicenseError(f"公钥解析失败（{path}）：{e}") from e
    return keys


def _verify_signature(payload: dict, sig_b64: str, pub_keys: list) -> None:
    try:
        sig = base64.b64decode(sig_b64, validate=True)
    except Exception as e:
        raise LicenseError(f"签名 base64 解码失败：{e}") from e
    signed = _canonical(payload)
    last_error = None
    for pub_key in pub_keys:
        try:
            pub_key.verify(
                sig, signed,
                padding.PSS(mgf=padding.MGF1(hashes.SHA256()),
                            salt_length=padding.PSS.MAX_LENGTH),
                hashes.SHA256(),
            )
            return
        except InvalidSignature as e:
            last_error = e
    raise LicenseError("License 签名无效（可能被篡改，或非本产品签发）") from last_error


def _expiry_time(payload: dict) -> datetime:
    expires = payload.get("expires_at", "")
    try:
        return datetime.strptime(expires, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except Exception as e:
        raise LicenseError(f"expires_at 格式非法：{expires}") from e


def _is_expired(payload: dict) -> bool:
    return datetime.now(timezone.utc) > _expiry_time(payload)


def _check_expiry(payload: dict) -> None:
    if _is_expired(payload):
        expires = payload.get("expires_at", "")
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        raise LicenseError(f"License 已过期：{expires}（当前 UTC {now}）")


def _check_license_id(payload: dict) -> None:
    lid = payload.get("license_id", "")
    if not isinstance(lid, str) or len(lid) < 32:
        raise LicenseError(f"license_id 缺失或格式非法：{lid!r}")


def inspect_license_document(doc: dict) -> tuple[dict, bool]:
    """校验一份 License 文档，返回 (payload, expired)。

    签名、license_id、机器指纹必须通过；expires_at 过期只作为状态返回，
    不 raise。这样过期后仍可启动只读服务、导出数据并激活续期。
    """
    if not isinstance(doc, dict) or "payload" not in doc or "signature" not in doc:
        raise LicenseError("License 文件结构非法（缺少 payload/signature）")
    payload = doc["payload"]
    signature = doc["signature"]
    if not isinstance(payload, dict) or not isinstance(signature, str):
        raise LicenseError("License 字段类型非法")

    pub_keys = _load_public_keys()
    _verify_signature(payload, signature, pub_keys)

    # 验签通过后才信任 payload 内容
    _check_license_id(payload)
    try:
        verify_against(payload)
    except FingerprintError as e:
        raise LicenseError(str(e)) from e

    expired = _is_expired(payload)
    logger.info(
        "License 校验通过：customer=%s, expires=%s, edition=%s, expired=%s",
        payload.get("customer"), payload.get("expires_at"),
        payload.get("edition"), expired,
    )
    return payload, expired


def inspect_license() -> tuple[dict, bool]:
    """读取并校验 license.json，返回 (payload, expired)。"""
    path = get_license_path()
    if not path.exists():
        raise LicenseError(f"License 文件不存在：{path}\n请联系供应商获取 license.json")
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        raise LicenseError(f"License 文件解析失败：{e}") from e

    return inspect_license_document(doc)


def strict_verify() -> dict:
    """严格校验，成功返回 payload；过期或非法均 raise LicenseError。"""
    payload, expired = inspect_license()
    if expired:
        _check_expiry(payload)
    return payload


__all__ = ["strict_verify", "inspect_license", "inspect_license_document", "get_license_path", "get_public_key_path"]
