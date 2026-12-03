"""Tests de validación con trust roots embebidos (EC ecuatorianas)."""
import subprocess
import sys

from firmaec.validate import load_trust_roots


def test_trust_roots_embebidos():
    """El paquete debe traer los PEMs de las EC (70 certificados, 16 ECs)."""
    certs = load_trust_roots()
    assert len(certs) == 70, f"esperaba 70 trust roots, hay {len(certs)}"
    # muestra: Security Data y BCE presentes
    subjects = " ".join(
        c.subject.human_friendly.lower() for c in certs)
    assert "security data" in subjects
    assert "banco central" in subjects
    assert "uanataca" in subjects


def test_validate_rechaza_cert_no_ec(test_p12, sample_pdf, tmp_path):
    """Un cert autofirmado debe validar integridad pero fallar confianza
    (exit 1). La validación del camino CONFIABLE (cert real de una EC) se
    verificó manualmente con un certificado Security Data real."""
    out = tmp_path / "firmado.pdf"
    subprocess.run(
        [sys.executable, "-m", "firmaec", str(sample_pdf), str(out),
         "--p12", str(test_p12), "--pin", "test1234", "--no-tsa",
         "--no-stamp"],
        check=True, capture_output=True)
    r = subprocess.run(
        [sys.executable, "-m", "firmaec", "validate", str(out)],
        capture_output=True, text=True)
    assert r.returncode == 1, "un cert no-EC no debe ser confiable"
    assert "confiable" in r.stdout
    assert "False" in r.stdout


def test_validate_pdf_sin_firmas(sample_pdf):
    r = subprocess.run(
        [sys.executable, "-m", "firmaec", "validate", str(sample_pdf)],
        capture_output=True, text=True)
    assert r.returncode != 0
    assert "NO tiene firmas" in r.stdout + r.stderr
