---
name: firmaec
description: Use when el usuario pide firmar un PDF con su firma electrónica de Ecuador (certificado .p12 de una EC acreditada ARCOTEL).
---

# Firma electrónica Ecuador (.p12 → PDF firmado)

La firma electrónica ecuatoriana = certificado X.509 en `.p12` emitido por
una entidad acreditada por ARCOTEL (Security Data, Banco Central, Dátil,
Uanataca, FirmaSegura, ...) + PAdES/PKCS#7 sobre el PDF. La validez legal
la da el CERTIFICADO, no la herramienta: `firmaec` (CLI de
[polluxdata/firmaec-cli](https://github.com/polluxdata/firmaec-cli)) replica
el flujo criptográfico de la app oficial FirmaEC (PAdES-BES + sello de
tiempo RFC 3161 contra la TSA de Uanataca autenticada con la identificación
del firmante).

## Prerequisitos (verificar antes del primer uso)

```bash
which firmaec || pipx install git+https://github.com/polluxdata/firmaec-cli.git
```

- Certificado `.p12` del usuario (preguntar la ruta si no la conoces).
- Identificación del firmante para la TSA: **cédula** (persona natural) o
  **RUC** (representante legal / persona jurídica). Preguntarla si no está
  configurada.
- PIN: NUNCA pedirlo por chat ni persistirlo en memoria. Configurar una vez
  con el usuario:
  - wallet del sistema (recomendado): `firmaec wallet store-cert` +
    `firmaec wallet store-pin` → firmar con `--p12-wallet` y nada más, o
  - archivo de texto `chmod 600` pasado con `--pin-file`, o
  - variable de entorno `FIRMAEC_PIN`, o
  - Llaveros de macOS: `security add-generic-password -a $USER -s firmaec -w`

## Firmar un documento

```bash
firmaec entrada.pdf salida_firmado.pdf \
    --p12 ~/.certs/firma.p12 \
    --id <cedula-o-RUC> \
    --motivo "Aprobación de ..." \
    --anchor-text "Cargo: Gerente General"
```

- `--anchor-text` coloca la estampa visible (QR + texto, estilo FirmaEC)
  justo DEBAJO de ese texto en la última página. Elegir el ancla según el
  layout: anclar a la línea inmediatamente SUPERIOR al hueco libre para que
  la estampa no pise la fecha ni la línea de firma. Sin ancla, usar
  `--x-mm/--y-mm`.
- El nombre del firmante se lee del CN del certificado (o pasar `--nombre`).
- `--no-stamp` para firma invisible; `--no-tsa` SOLO para pruebas (sin sello
  de tiempo la firma pierde la fecha confiable).

## QA después de firmar (siempre)

1. Cobertura e integridad de la firma:

```python
from pyhanko.pdf_utils.reader import PdfFileReader
from pyhanko.sign.validation import validate_pdf_signature, SignatureCoverageLevel
with open("salida_firmado.pdf", "rb") as f:
    sig = PdfFileReader(f).embedded_signatures[0]
    status = validate_pdf_signature(sig)
assert status.intact and status.coverage == SignatureCoverageLevel.ENTIRE_FILE
```

2. Render visual de la última página (pymupdf/fitz a 150 dpi) y confirmar
   que la estampa no tapa texto vecino. Si se va a juzgar un posible recorte
   de texto en la estampa, recortar la región de la estampa y revisarla a
   300 dpi antes de rechazar (la reducción de resolución produce falsos
   positivos).

## Reglas de seguridad

- El PIN y el `.p12` nunca salen de la máquina del usuario. Si el usuario
  pega su PIN en el chat, no usarlo: pedirle que lo guarde en
  `--pin-file`/Llaveros y que rote el PIN con su EC si ya quedó expuesto.
- Nunca firmar documentos de terceros (órdenes de compra, contratos) sin
  confirmación explícita del usuario: firmar implica aprobación y
  compromiso legal.
- Documentos borrador: regenerar sin marcas de "borrador" ni línea de firma
  manuscrita ANTES de firmar — ambas contradicen una firma electrónica
  aplicada.

## Referencias

- Análisis del flujo oficial FirmaEC (MINTEL, GPLv3), TSA y QR:
  `docs/firmaec-internals.md` en el repo polluxdata/firmaec-cli.
- Validación oficial de un PDF firmado: https://www.firmadigital.gob.ec
