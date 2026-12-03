"""Tests end-to-end: firman un PDF real con un certificado desechable
autofirmado (generado con openssl en vuelo) y validan la firma con pyHanko.

Un certificado autofirmado NO pasa la validación de confianza (esperado):
lo que se verifica es la integridad criptográfica y la cobertura
ENTIRE_FILE de la firma."""
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def test_p12(tmp_path_factory):
    d = tmp_path_factory.mktemp("cert")
    key, crt, p12 = d / "key.pem", d / "cert.pem", d / "test.p12"
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048",
         "-keyout", str(key), "-out", str(crt), "-days", "1", "-nodes",
         "-subj", "/CN=FIRMAEC TEST SIGNER/O=firmaec-cli"],
        check=True, capture_output=True)
    subprocess.run(
        ["openssl", "pkcs12", "-export", "-in", str(crt), "-inkey", str(key),
         "-out", str(p12), "-passout", "pass:test1234"],
        check=True, capture_output=True)
    return p12


@pytest.fixture(scope="session")
def sample_pdf(tmp_path_factory):
    from reportlab.pdfgen import canvas as rl_canvas
    d = tmp_path_factory.mktemp("pdf")
    p = d / "sample.pdf"
    c = rl_canvas.Canvas(str(p), pagesize=(595, 842))
    c.setFont("Helvetica", 12)
    c.drawString(72, 770, "Documento de prueba firmaec-cli")
    c.drawString(72, 700, "Cargo: Gerente General")
    c.drawString(72, 686, "Fecha: 2026-12-03")
    c.showPage()
    c.save()
    return p


def _run_cli(*argv):
    return subprocess.run(
        [sys.executable, "-m", "firmaec", *argv],
        check=True, capture_output=True, text=True)


def _validate(out_pdf):
    from pyhanko.pdf_utils.reader import PdfFileReader
    from pyhanko.sign.validation import (SignatureCoverageLevel,
                                         validate_pdf_signature)
    with open(out_pdf, "rb") as f:
        reader = PdfFileReader(f)
        assert len(reader.embedded_signatures) == 1
        sig = reader.embedded_signatures[0]
        status = validate_pdf_signature(sig)
    assert status.intact, "la firma NO está íntegra"
    assert status.coverage == SignatureCoverageLevel.ENTIRE_FILE, \
        f"cobertura inesperada: {status.coverage}"
    return status


def test_firma_invisible(tmp_path, test_p12, sample_pdf):
    out = tmp_path / "firmado_invisible.pdf"
    _run_cli(str(sample_pdf), str(out), "--p12", str(test_p12),
             "--pin", "test1234", "--no-tsa", "--no-stamp")
    assert out.exists()
    _validate(out)


def test_firma_con_estampa_y_ancla(tmp_path, test_p12, sample_pdf):
    out = tmp_path / "firmado_estampa.pdf"
    r = _run_cli(str(sample_pdf), str(out), "--p12", str(test_p12),
                 "--pin", "test1234", "--no-tsa",
                 "--anchor-text", "Cargo: Gerente General")
    assert out.exists()
    assert "ancla 'Cargo: Gerente General'" in r.stdout
    _validate(out)
