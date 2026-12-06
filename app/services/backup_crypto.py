"""备份包加密（AES-256-GCM）。

密钥保存在项目根目录 `.backup_key`（600）。该文件不进入备份包，
灾难恢复时需要和备份文件分开保管。
"""

import os
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import BASE_DIR

MAGIC = b"TOSBK1"
KEY_PATH = Path(BASE_DIR) / ".backup_key"


def _load_key() -> bytes:
    if KEY_PATH.exists():
        key = KEY_PATH.read_bytes()
        if len(key) != 32:
            raise ValueError("备份密钥长度无效（应为 32 字节）")
        return key
    key = AESGCM.generate_key(bit_length=256)
    KEY_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(KEY_PATH, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return KEY_PATH.read_bytes()
    with os.fdopen(fd, "wb") as f:
        f.write(key)
    return key


def encrypt_file(src: str, dst: str):
    key = _load_key()
    nonce = os.urandom(12)
    with open(src, "rb") as f:
        data = f.read()
    ciphertext = AESGCM(key).encrypt(nonce, data, None)
    with open(dst, "wb") as f:
        f.write(MAGIC + nonce + ciphertext)
    try:
        os.chmod(dst, 0o600)
    except OSError:
        pass


def decrypt_file(src: str, dst: str):
    key = _load_key()
    with open(src, "rb") as f:
        blob = f.read()
    if not blob.startswith(MAGIC):
        raise ValueError("El archivo no es un respaldo cifrado de NOVA POS")
    nonce = blob[len(MAGIC):len(MAGIC) + 12]
    ciphertext = blob[len(MAGIC) + 12:]
    data = AESGCM(key).decrypt(nonce, ciphertext, None)
    with open(dst, "wb") as f:
        f.write(data)
