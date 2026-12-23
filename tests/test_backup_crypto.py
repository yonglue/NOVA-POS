import pytest
from cryptography.exceptions import InvalidTag

from app.services import backup_crypto


def test_encrypt_and_decrypt_roundtrip(tmp_path, monkeypatch):
    key_path = tmp_path / ".backup_key"
    monkeypatch.setattr(backup_crypto, "KEY_PATH", key_path)

    src = tmp_path / "plain.bin"
    enc = tmp_path / "plain.enc"
    dec = tmp_path / "plain.dec"
    payload = b"nova-pos-secret-backup-payload-12345"
    src.write_bytes(payload)

    backup_crypto.encrypt_file(str(src), str(enc))
    blob = enc.read_bytes()
    assert blob.startswith(backup_crypto.MAGIC)
    assert payload not in blob

    backup_crypto.decrypt_file(str(enc), str(dec))
    assert dec.read_bytes() == payload


def test_decrypt_rejects_bad_magic(tmp_path, monkeypatch):
    monkeypatch.setattr(backup_crypto, "KEY_PATH", tmp_path / ".backup_key")
    bad = tmp_path / "bad.enc"
    bad.write_bytes(b"BADHDR" + b"0" * 32)
    with pytest.raises(ValueError, match="NOVA POS"):
        backup_crypto.decrypt_file(str(bad), str(tmp_path / "out.bin"))


def test_decrypt_detects_tampered_ciphertext(tmp_path, monkeypatch):
    monkeypatch.setattr(backup_crypto, "KEY_PATH", tmp_path / ".backup_key")
    src = tmp_path / "plain.bin"
    enc = tmp_path / "plain.enc"
    src.write_bytes(b"integrity-check-data")
    backup_crypto.encrypt_file(str(src), str(enc))

    tampered = bytearray(enc.read_bytes())
    tampered[-1] ^= 0xFF
    enc.write_bytes(bytes(tampered))

    with pytest.raises(InvalidTag):
        backup_crypto.decrypt_file(str(enc), str(tmp_path / "out.bin"))


def test_invalid_key_length_rejected(tmp_path, monkeypatch):
    key_path = tmp_path / ".backup_key"
    key_path.write_bytes(b"too-short")
    monkeypatch.setattr(backup_crypto, "KEY_PATH", key_path)
    with pytest.raises(ValueError, match="32"):
        backup_crypto._load_key()
