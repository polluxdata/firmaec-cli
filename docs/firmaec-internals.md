# Internals de FirmaEC (código fuente MINTEL)

Fuente: grupo GitLab `minka.gob.ec/mintel/ge/firmaec/firmadigital-libreria`
(repositorio oficial, AGPLv3 — la ruta antigua `minkel/ge/firmaec` por
fuera ya no sirve; el zip público está bajo el subgrupo `firmaec`).
Repos del grupo: `firmadigital-libreria` (core), `firmadigital-servicio`,
`firmadigital-api`, `firmadigital-tester`, `firmadigital_drupal`, `firmaec-6`
(app de escritorio — exige login). Descarga zip público:
`https://minka.gob.ec/mintel/ge/firmaec/firmadigital-libreria/-/archive/master/firmadigital-libreria-master.zip`
(si devuelve HTML, es privado).

Los trust roots de este paquete (`src/firmaec/trust_roots/`) se extrajeron
de los archivos `certificate/ec/<ec>/cert/*.java` de esa librería: son los
certificados públicos (raíz/intermedios) que las propias EC publican para
distribución; el código AGPLv3 NO se copió, solo los datos de certificado.

## Cómo firma FirmaEC

- Stack: iText + BouncyCastle (`pom.xml` de firmadigital-libreria). Firma:
  `sign/pdf/PadesEnhancedSigner.java` — **PAdES-BES** (`PdfPKCS7` con
  `CryptoStandard.CMS`, política = null → no EPES).
- **Sello de tiempo SIEMPRE**: `TSAClientBouncyCastle(tsa_url,
  identificacion, identificacion)` — usuario y contraseña de la TSA son la
  identificación del firmante (cédula, o RUC si es sello de representante
  legal). URL en `src/main/resources/config.rubrica.properties`:
  `tsa_url=https://tsa.uanatacaec.com/tsa/timestamp`. Si falla (401/409),
  FirmaEC aborta la firma — no firma sin sello.
- Hash: SHA-256. Existe firma básica sin TSA (`PadesBasicSigner`) y LTV
  (`PadesLtvSigner`), pero el flujo real del servicio usa Enhanced (con TSA).

## Estampa visible (QrAppereance.java)

- `typeSig=QR`: QR cuadrado a la IZQUIERDA (lado = alto de la caja) + texto
  courier a la derecha: "Validar únicamente en FirmaEC." (3.25pt) +
  "Firmado electrónicamente por:" + NOMBRE en bold 6.25pt, truncado a 57
  caracteres.
- Contenido del QR (servicio `Propiedades.java`): `FIRMADO POR: <nombre>\n
  RAZON: <motivo>\nLOCALIZACION: <lugar>\nFECHA: <fecha>\n` + infoQR, donde
  infoQR = `VALIDAR CON: www.firmadigital.gob.ec\nFirmado digitalmente con
  FirmaEC <variante> <versión> <SO>`.
- Otros estilos: `information1` / `information2` (sin QR).
- El QR NO apunta a un endpoint: codifica el bloque de texto completo; la
  validación legal es criptográfica (cadena + CRL/OCSP online), no por QR.

## Entidades certificadoras soportadas

El repo incrusta los certificados CA de TODAS las EC acreditadas en
`certificate/ec/<ec>/cert/*.java` como constantes base64 (securitydata,
datil, uanataca, bce, firmasegura, lazzate, argosdata, alphatechnologies,
anfac, cj, corpnewbest, darkcam, digercic, eclipsoft, letmi, primecorelat,
appfirmas). Ahí se sacan los PEM de raíces/intermedias SIN depender de la
web de cada EC — extraer el bloque base64 y decodificar a `.pem` — para
usarlos como trust roots en validación programática.
