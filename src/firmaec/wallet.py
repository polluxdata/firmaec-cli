"""Wallet del sistema para el certificado .p12 y el PIN.

Soporta el Llaveros de macOS y el Secret Service de Linux (gnome-keyring,
KWallet vía D-Bus) a través de la librería `keyring`. Instalar con:

    pip install "firmaec-cli[wallet]"

El certificado se guarda como base64 en el ítem de password del servicio
'firmaec-p12'; el PIN en el servicio 'firmaec'. Ambos quedan cifrados por el
wallet del sistema y bloqueados con la sesión del usuario.
"""
import argparse
import base64
import getpass
import sys
from pathlib import Path

SERVICE_CERT = "firmaec-p12"
SERVICE_PIN = "firmaec"


def _keyring():
    try:
        import keyring
    except ImportError:
        raise RuntimeError(
            "El wallet requiere la librería 'keyring': "
            'pip install "firmaec-cli[wallet]"')
    return keyring


def _user():
    return getpass.getuser()


def _set_password(service, value):
    """Escribe en el wallet con manejo de errores amigable."""
    try:
        _keyring().set_password(service, _user(), value)
    except Exception as e:
        msg = str(e)
        if "-25308" in msg or "interaction" in msg.lower():
            sys.exit(
                "El Llaveros de macOS exige una sesión gráfica desbloqueada "
                "para escribir. Corre este comando desde Terminal en tu "
                "sesión de escritorio, o guarda el ítem manualmente:\n"
                f"  security add-generic-password -a $USER -s {service} -w")
        sys.exit(f"NO SE PUDO escribir en el wallet: {e}")


def wallet_store_cert(p12_path):
    """Guarda el .p12 (base64) en el wallet del sistema."""
    p12 = Path(p12_path).expanduser()
    if not p12.exists():
        sys.exit(f"NO EXISTE el certificado: {p12}")
    data = p12.read_bytes()
    _set_password(SERVICE_CERT, base64.b64encode(data).decode())
    print(f"Certificado {p12} guardado en el wallet (servicio '{SERVICE_CERT}')")


def wallet_store_pin(pin=None):
    """Guarda el PIN en el wallet del sistema."""
    if pin is None:
        pin = getpass.getpass("PIN a guardar en el wallet: ")
    if not pin:
        sys.exit("PIN vacío")
    _set_password(SERVICE_PIN, pin)
    print(f"PIN guardado en el wallet (servicio '{SERVICE_PIN}')")


def wallet_get_cert():
    """Devuelve los bytes del .p12 desde el wallet, o None si no hay nada."""
    try:
        val = _keyring().get_password(SERVICE_CERT, _user())
    except RuntimeError:
        raise
    except Exception as e:
        print(f"AVISO: wallet del sistema no disponible ({e})", file=sys.stderr)
        return None
    return base64.b64decode(val) if val else None


def wallet_get_pin():
    """Devuelve el PIN desde el wallet, o None si no hay / no está disponible."""
    try:
        return _keyring().get_password(SERVICE_PIN, _user())
    except RuntimeError:
        raise
    except Exception:
        return None


def wallet_delete():
    """Borra certificado y PIN del wallet."""
    for service in (SERVICE_CERT, SERVICE_PIN):
        try:
            _keyring().delete_password(service, _user())
            print(f"borrado del wallet: {service}")
        except RuntimeError:
            raise
        except Exception:
            pass


def wallet_main(argv):
    ap = argparse.ArgumentParser(
        prog="firmaec wallet",
        description="Administra certificado .p12 y PIN en el wallet del "
                    "sistema (Llaveros macOS / Secret Service Linux).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sc = sub.add_parser("store-cert", help="guardar un .p12 en el wallet")
    sc.add_argument("p12", help="ruta al archivo .p12")
    sub.add_parser("store-pin", help="guardar el PIN (lo pregunta, no va en argv)")
    sub.add_parser("delete", help="borrar certificado y PIN del wallet")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "store-cert":
            wallet_store_cert(args.p12)
        elif args.cmd == "store-pin":
            wallet_store_pin()
        elif args.cmd == "delete":
            wallet_delete()
    except RuntimeError as e:
        sys.exit(str(e))
