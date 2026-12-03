"""Validación de PDFs firmados con los trust roots de las EC ecuatorianas.

Los PEM de las 16 entidades certificadoras acreditadas por ARCOTEL
(Security Data, Banco Central, Dátil, Uanataca, ANFAC, ...) van EMBEBIDOS
en el paquete (`firmaec/trust_roots/`), extraídos de la librería oficial
firmadigital-libreria (MINTEL). Nada se descarga en runtime: validar
confianza contra datos bajados por la misma red sería circular.

Uso: firmaec validate documento.pdf
"""
import base64
import sys
from pathlib import Path

TRUST_ROOTS_DIR = Path(__file__).parent / "trust_roots"


def load_trust_roots():
    """Carga todos los PEM de las EC como certificados asn1crypto."""
    from asn1crypto import x509
    certs = []
    for pem in sorted(TRUST_ROOTS_DIR.rglob("*.pem")):
        b64 = "".join(ln for ln in pem.read_text().splitlines()
                      if "CERTIFICATE" not in ln)
        certs.append(x509.Certificate.load(base64.b64decode(b64)))
    return certs


def validate_main(argv):
    import argparse
    ap = argparse.ArgumentParser(
        prog="firmaec validate",
        description="Valida las firmas de un PDF contra los trust roots de "
                    "las EC ecuatorianas (embebidos en el paquete).")
    ap.add_argument("pdf", help="PDF firmado a validar")
    args = ap.parse_args(argv)

    from pyhanko.pdf_utils.reader import PdfFileReader
    from pyhanko.sign.validation import validate_pdf_signature
    from pyhanko_certvalidator import ValidationContext

    trust_roots = load_trust_roots()
    print(f"Trust roots: {len(trust_roots)} certificados de EC ecuatorianas "
          f"(embebidos)")

    vc = ValidationContext(trust_roots=trust_roots)
    with open(args.pdf, "rb") as f:
        reader = PdfFileReader(f)
        sigs = reader.embedded_signatures
        if not sigs:
            sys.exit("El PDF NO tiene firmas.")
        exit_code = 0
        for i, sig in enumerate(sigs, 1):
            status = validate_pdf_signature(
                sig, signer_validation_context=vc, ts_validation_context=vc)
            try:
                subj = sig.signer_cert.subject.native.get("common_name",
                                                          "desconocido")
            except Exception:
                subj = "desconocido"
            trusted = bool(status.valid and status.trusted)
            print(f"\nFirma {i}: {subj}")
            print(f"  íntegra:      {status.intact}")
            print(f"  cobertura:    {status.coverage}")
            print(f"  confiable:    {trusted}")
            if not trusted:
                summary = status.pretty_print_details() if hasattr(
                    status, "pretty_print_details") else ""
                for ln in str(summary).splitlines():
                    ln = ln.strip()
                    if ln:
                        print(f"    {ln}")
            if not (status.intact and trusted):
                exit_code = 1
        sys.exit(exit_code)
