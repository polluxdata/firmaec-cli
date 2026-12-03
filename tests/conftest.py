"""Fixtures compartidos: certificado .p12 desechable y PDF de muestra."""
import subprocess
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
