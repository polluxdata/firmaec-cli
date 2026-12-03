#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""firmaec-cli — firma PDFs con tu certificado .p12 de firma electrónica Ecuador.

Replica el flujo criptográfico de FirmaEC (entorno MINTEL, GPLv3):
- PAdES-BES con PKCS#7/CMS (vía pyHanko).
- Sello de tiempo RFC 3161 contra la TSA oficial de Uanataca
  (https://tsa.uanatacaec.com/tsa/timestamp), autenticada con la
  identificación del firmante: usuario = contraseña = cédula (persona
  natural) o RUC (representante legal / persona jurídica).
- Estampa visible opcional estilo FirmaEC: QR a la izquierda + bloque de
  texto a la derecha.

La validez LEGAL la da el certificado X.509 emitido por una entidad
certificadora acreditada por ARCOTEL (Security Data, Banco Central, Dátil,
Uanataca, ...), no la herramienta con la que firmas. Esta herramienta hace
la misma operación criptográfica que la app oficial FirmaEC.

Uso:
  firmaec entrada.pdf salida_firmado.pdf --p12 certificado.p12 \
      --nombre "NOMBRE APELLIDO" --id 1234567890

El PIN nunca se pasa como argumento en el uso normal: se lee del entorno
(FIRMAEC_PIN), del Llaveros de macOS (servicio "firmaec") o se pregunta de
forma interactiva.
"""
import argparse
import datetime as dt
import getpass
import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import qrcode
from PIL import Image, ImageDraw, ImageFont
from pyhanko.sign import signers, fields
from pyhanko.sign.timestamps import HTTPTimeStamper
from pyhanko.stamp import NoOpStampStyle
from pypdf import PdfReader, PdfWriter, Transformation

PT = 72 / 25.4  # mm -> puntos PDF

TSA_URL = "https://tsa.uanatacaec.com/tsa/timestamp"

# Fuentes monoespaciadas multiplataforma (macOS / Linux / fallback PIL).
MONO = [
    "/System/Library/Fonts/Supplemental/Courier New.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
]
MONO_BOLD = [
    "/System/Library/Fonts/Supplemental/Courier New Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
]


def _font(paths, size):
    for p in paths:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    return ImageFont.load_default()


def get_pin(cli_pin, pin_file):
    """Orden de lectura: CLI > FIRMAEC_PIN/FIRMA_EC_PIN > pin-file > wallet
    del sistema (keyring) > Llaveros macOS nativo > prompt interactivo."""
    if cli_pin:
        return cli_pin
    for var in ("FIRMAEC_PIN", "FIRMA_EC_PIN"):
        if os.environ.get(var):
            return os.environ[var]
    if pin_file:
        p = Path(pin_file)
        if not p.exists():
            sys.exit(f"NO EXISTE el archivo de PIN: {p}")
        val = p.read_text().strip()
        if val:
            return val
    try:
        from firmaec import wallet as wallet_mod
        pin = wallet_mod.wallet_get_pin()
        if pin:
            print("PIN: leído del wallet del sistema")
            return pin
    except RuntimeError as e:
        print(f"AVISO: {e}", file=sys.stderr)
    except Exception:
        pass
    if sys.platform == "darwin":
        try:
            out = subprocess.check_output(
                ["security", "find-generic-password",
                 "-a", getpass.getuser(), "-s", "firmaec", "-w"],
                text=True).strip()
            if out:
                return out
        except (subprocess.CalledProcessError, FileNotFoundError):
            pass
    return getpass.getpass("PIN del certificado .p12: ")


def get_identificacion(cli_id):
    """Identificación para la TSA: cédula (persona natural) o RUC
    (representante legal). La TSA usa usuario = contraseña = identificación."""
    if cli_id:
        return cli_id
    for var in ("FIRMAEC_ID", "FIRMA_EC_ID"):
        if os.environ.get(var):
            return os.environ[var]
    return None


def cert_info(p12_data, pin):
    """Carga el .p12 (bytes) con `cryptography` y devuelve (cert, nombre_cn).
    Sirve para mostrar vigencia y derivar el nombre del firmante."""
    from cryptography.hazmat.primitives.serialization import pkcs12
    from cryptography.x509.oid import NameOID
    _, cert, _ = pkcs12.load_key_and_certificates(
        p12_data, pin.encode())
    if cert is None:
        return None, None
    cns = cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
    nombre = cns[0].value if cns else None
    return cert, nombre


def make_stamp(nombre, ubicacion, w_mm=66):
    """Estampa visible estilo FirmaEC (QrAppereance): QR izquierda + texto
    derecha. El QR codifica el bloque de datos al estilo de la app oficial."""
    scale = 12
    qr_mm = 21
    qr_px = qr_mm * scale
    qr = qrcode.QRCode(border=1, box_size=4)
    texto_qr = (f"FIRMADO POR: {nombre}\n"
                f"LOCALIZACION: {ubicacion}\n"
                f"FECHA: {dt.datetime.now().strftime('%Y-%m-%d %H:%M')}\n"
                f"VALIDAR CON: www.firmadigital.gob.ec")
    qr.add_data(texto_qr)
    qr.make(fit=True)
    img_qr = qr.make_image(fill_color="black", back_color="white").convert("RGBA")
    img_qr = img_qr.resize((qr_px, qr_px), Image.NEAREST)

    pad = 5
    text_w_px = int((w_mm - qr_mm - 2) * scale)
    lines = [
        ("Firmado electrónicamente por:", False, 2.4),
        (nombre.upper(), True, 3.0),
        (f"Lugar: {ubicacion}", False, 2.2),
    ]
    y = pad
    pieces = []
    # auto-ajuste: escalar fuentes para que la línea más larga quepa
    trial = []
    for text, bold, size_mm in lines:
        f = _font(MONO_BOLD if bold else MONO, int(size_mm * scale))
        trial.append(f.getbbox(text)[2])
    max_px = max(trial) if trial else 1
    shrink = min(1.0, text_w_px / max_px)
    for (text, bold, size_mm), _ in zip(lines, trial):
        size = max(1.8, size_mm * shrink)
        f = _font(MONO_BOLD if bold else MONO, int(size * scale))
        bbox = f.getbbox("Áfgjpqy")
        h = int((bbox[3] - bbox[1]) * 1.3) + 2
        img = Image.new("RGBA", (text_w_px, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.text((0, 0), text, font=f, fill=(0, 0, 0, 255))
        pieces.append((img, y))
        y += h + 2
    H = max(y + pad, qr_px + 2 * pad)
    out = Image.new("RGBA", (int(w_mm * scale), H), (0, 0, 0, 0))
    out.alpha_composite(img_qr, (pad, (H - qr_px) // 2))
    ty = (H - (y - pad)) // 2
    for img, yy in pieces:
        out.alpha_composite(img, (qr_px + 2 * pad, ty + yy))
    d = ImageDraw.Draw(out)
    d.rectangle([0, 0, out.width - 1, out.height - 1], outline=(0, 0, 0, 255), width=2)
    return _wrap_pdf(out, w_mm, H / scale)


def _wrap_pdf(img_rgba, w_mm, h_mm):
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
        png = Path(tf.name)
    try:
        img_rgba.save(png)
        from reportlab.pdfgen import canvas as rl_canvas
        w_pt, h_pt = w_mm * PT, h_mm * PT
        buf = io.BytesIO()
        c = rl_canvas.Canvas(buf, pagesize=(w_pt, h_pt))
        c.drawImage(str(png), 0, 0, width=w_pt, height=h_pt, mask="auto")
        c.showPage()
        c.save()
        buf.seek(0)
        return buf, h_pt
    finally:
        png.unlink(missing_ok=True)


def anchor_xy(pdf_path, anchor_text, stamp_h_mm, gap_mm=2):
    """Ubica la estampa justo debajo de anchor_text en la última página.
    Devuelve (x_mm, y_mm) con origen abajo-izquierda."""
    import fitz
    doc = fitz.open(pdf_path)
    page = doc[-1]
    rects = page.search_for(anchor_text)
    if not rects:
        sys.exit(f"NO ENCONTRE el texto ancla: {anchor_text!r}")
    r = rects[0]
    ph = page.rect.height
    y0_bottom = ph - (r.y1 + gap_mm * PT) - stamp_h_mm * PT
    return r.x0 / PT, y0_bottom / PT


def overlay_stamp(src_path, stamp_pdf, x_pt, y_pt):
    reader = PdfReader(src_path)
    writer = PdfWriter()
    writer.append(reader)
    spage = PdfReader(stamp_pdf).pages[0]
    writer.pages[-1].merge_transformed_page(
        spage, Transformation().translate(x_pt, y_pt))
    buf = io.BytesIO()
    writer.write(buf)
    buf.seek(0)
    return buf


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "wallet":
        from firmaec.wallet import wallet_main
        wallet_main(sys.argv[2:])
        return
    if len(sys.argv) > 1 and sys.argv[1] == "validate":
        from firmaec.validate import validate_main
        validate_main(sys.argv[2:])
        return
    ap = argparse.ArgumentParser(
        prog="firmaec",
        description="Firma PDFs con certificado .p12 de firma electrónica "
                    "Ecuador (PAdES + sello de tiempo TSA, flujo FirmaEC). "
                    "'firmaec wallet ...' administra certificado y PIN en el "
                    "wallet del sistema.")
    ap.add_argument("entrada", help="PDF de entrada")
    ap.add_argument("salida", help="PDF firmado de salida")
    ap.add_argument("--p12", default=os.environ.get("FIRMAEC_P12"),
                    help="certificado .p12 (o variable FIRMAEC_P12)")
    ap.add_argument("--p12-wallet", action="store_true",
                    help="leer el certificado del wallet del sistema "
                         "(Llaveros macOS / Secret Service Linux; requiere "
                         '"firmaec-cli[wallet]"; guardarlo con '
                         "'firmaec wallet store-cert')")
    ap.add_argument("--pin", default=None,
                    help="PIN (mejor: FIRMAEC_PIN, --pin-file o prompt)")
    ap.add_argument("--pin-file", default=None,
                    help="archivo de texto con el PIN (chmod 600)")
    ap.add_argument("--nombre", default=None,
                    help="nombre del firmante (default: subject del certificado)")
    ap.add_argument("--ubicacion", default="Ecuador",
                    help="lugar que aparece en la estampa (default: Ecuador)")
    ap.add_argument("--motivo", default="Firma electrónica",
                    help="motivo (va en los atributos CMS)")
    ap.add_argument("--id", default=None,
                    help="identificación para la TSA: cédula (persona natural) "
                         "o RUC (representante legal). Sin --id no se aplica "
                         "sello de tiempo (no recomendado).")
    ap.add_argument("--anchor-text", default=None,
                    help="colocar la estampa justo debajo de este texto "
                         "(última página)")
    ap.add_argument("--x-mm", type=float, default=20,
                    help="posición X de la estampa en mm (default: 20)")
    ap.add_argument("--y-mm", type=float, default=40,
                    help="posición Y de la estampa en mm (default: 40)")
    ap.add_argument("--w-mm", type=float, default=66,
                    help="ancho de la estampa en mm (default: 66)")
    ap.add_argument("--no-stamp", action="store_true",
                    help="firmar sin estampa visible")
    ap.add_argument("--no-tsa", action="store_true",
                    help="firmar sin sello de tiempo (solo pruebas)")
    args = ap.parse_args()

    if args.p12_wallet:
        from firmaec import wallet as wallet_mod
        try:
            p12_bytes = wallet_mod.wallet_get_cert()
        except RuntimeError as e:
            sys.exit(str(e))
        if p12_bytes is None:
            sys.exit("NO HAY certificado en el wallet. Guárdalo con: "
                     "firmaec wallet store-cert <ruta-al-.p12>")
        print("Certificado: leído del wallet del sistema")
    else:
        if not args.p12:
            sys.exit("FALTA --p12 (ruta al .p12 de tu EC acreditada) "
                     "o --p12-wallet (certificado en el wallet)")
        p12 = Path(args.p12).expanduser()
        if not p12.exists():
            sys.exit(f"NO EXISTE el certificado: {p12}")
        p12_bytes = p12.read_bytes()

    pin = get_pin(args.pin, args.pin_file)

    try:
        cert, cert_nombre = cert_info(p12_bytes, pin)
    except ValueError:
        sys.exit("PIN incorrecto o archivo .p12 corrupto (el MAC no distingue "
                 "entre ambos). Verifica el PIN del correo de emisión de tu EC.")
    if cert is not None:
        nombre_default = cert_nombre
        try:
            nvb = cert.not_valid_before_utc
            nva = cert.not_valid_after_utc
            print(f"Certificado: {cert.subject.rfc4514_string()}")
            print(f"Vigencia: {nvb:%Y-%m-%d} → {nva:%Y-%m-%d}")
            if not (nvb <= dt.datetime.now(dt.timezone.utc) <= nva):
                sys.exit("CERTIFICADO VENCIDO o aún no vigente")
        except AttributeError:
            pass
    else:
        nombre_default = None

    # pyHanko solo acepta ruta: volcar los bytes a un tempfile efímero
    # (NamedTemporaryFile crea con permisos 0600 en POSIX).
    with tempfile.NamedTemporaryFile(suffix=".p12", delete=False) as tf:
        tf.write(p12_bytes)
        tmp_p12 = Path(tf.name)
    try:
        signer = signers.SimpleSigner.load_pkcs12(
            str(tmp_p12), passphrase=pin.encode())
    finally:
        tmp_p12.unlink(missing_ok=True)

    nombre = args.nombre or nombre_default
    if not nombre:
        sys.exit("FALTA --nombre (no se pudo leer del certificado)")

    timestamper = None
    if not args.no_tsa:
        ident = get_identificacion(args.id)
        if ident:
            timestamper = HTTPTimeStamper(TSA_URL, auth=(ident, ident), timeout=20)
            print(f"TSA: {TSA_URL} (identificación: {ident[:4]}...)")
        else:
            print("AVISO: sin --id no hay sello de tiempo. FirmaEC siempre "
                  "sella con TSA; para validez equiparable pasa --id "
                  "(cédula o RUC).")

    if args.no_stamp:
        src, stamp_h_pt = args.entrada, 0
        x_mm, y_mm = args.x_mm, args.y_mm
    else:
        stamp_pdf, stamp_h_pt = make_stamp(nombre, args.ubicacion, args.w_mm)
        stamp_h_mm = stamp_h_pt / PT
        if args.anchor_text:
            x_mm, y_mm = anchor_xy(args.entrada, args.anchor_text, stamp_h_mm)
            print(f"ancla '{args.anchor_text}' -> estampa en "
                  f"({x_mm:.1f}, {y_mm:.1f}) mm")
        else:
            x_mm, y_mm = args.x_mm, args.y_mm
        src = overlay_stamp(args.entrada, stamp_pdf, x_mm * PT, y_mm * PT)

    x0, y0 = x_mm * PT, y_mm * PT
    w = args.w_mm * PT
    box = (x0, y0, x0 + w, y0 + max(stamp_h_pt, 1))

    with (src if hasattr(src, "read") else open(src, "rb")) as fin, \
            open(args.salida, "wb") as fout:
        from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
        w_stream = IncrementalPdfFileWriter(fin)
        sig_meta = signers.PdfSignatureMetadata(
            field_name="FirmaElectronica",
            reason=args.motivo,
            location=args.ubicacion,
            name=nombre,
        )
        spec = fields.SigFieldSpec("FirmaElectronica", on_page=-1, box=box)
        pdf_signer = signers.PdfSigner(sig_meta, signer=signer,
                                       stamp_style=NoOpStampStyle(),
                                       new_field_spec=spec,
                                       timestamper=timestamper)
        pdf_signer.sign_pdf(w_stream, output=fout)
    print("OK", args.salida)


if __name__ == "__main__":
    main()
