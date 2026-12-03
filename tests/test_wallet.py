"""Tests del wallet del sistema (Llaveros macOS / Secret Service Linux).

Usan un keyring en memoria inyectado por monkeypatch — no tocan el wallet
real del usuario."""
import getpass

from firmaec import wallet


class MemKeyring:
    priority = 1

    def __init__(self):
        self._d = {}

    def set_password(self, service, username, password):
        self._d[(service, username)] = password

    def get_password(self, service, username):
        return self._d.get((service, username))

    def delete_password(self, service, username):
        self._d.pop((service, username), None)


def test_wallet_cert_roundtrip(monkeypatch, tmp_path, test_p12):
    mem = MemKeyring()
    monkeypatch.setattr(wallet, "_keyring", lambda: mem)
    wallet.wallet_store_cert(str(test_p12))
    assert wallet.wallet_get_cert() == test_p12.read_bytes()


def test_wallet_cert_vacio(monkeypatch):
    monkeypatch.setattr(wallet, "_keyring", lambda: MemKeyring())
    assert wallet.wallet_get_cert() is None


def test_wallet_pin_store_get(monkeypatch):
    mem = MemKeyring()
    monkeypatch.setattr(wallet, "_keyring", lambda: mem)
    wallet.wallet_store_pin("4321")
    assert wallet.wallet_get_pin() == "4321"


def test_get_pin_desde_wallet(monkeypatch):
    from firmaec import cli
    mem = MemKeyring()
    mem.set_password(wallet.SERVICE_PIN, getpass.getuser(), "walletpin")
    monkeypatch.setattr(wallet, "_keyring", lambda: mem)
    monkeypatch.delenv("FIRMAEC_PIN", raising=False)
    monkeypatch.delenv("FIRMA_EC_PIN", raising=False)
    assert cli.get_pin(None, None) == "walletpin"


def test_wallet_delete(monkeypatch, tmp_path, test_p12):
    mem = MemKeyring()
    monkeypatch.setattr(wallet, "_keyring", lambda: mem)
    wallet.wallet_store_cert(str(test_p12))
    wallet.wallet_store_pin("4321")
    wallet.wallet_delete()
    assert wallet.wallet_get_cert() is None
    assert wallet.wallet_get_pin() is None
