# firmaec-cli

Firma PDFs desde la terminal (o desde un agente de IA) con tu **certificado .p12 de firma electrónica de Ecuador**, emitido por cualquier entidad acreditada por ARCOTEL (Security Data, Banco Central, Dátil, Uanataca, FirmaSegura, ...).

Es una alternativa a la app oficial **FirmaEC** que replica su flujo criptográfico:

- **PAdES-BES** con PKCS#7/CMS (vía [pyHanko](https://github.com/MatthiasValvekens/pyHanko)).
- **Sello de tiempo RFC 3161** contra la TSA oficial de Uanataca (`tsa.uanatacaec.com`), autenticada con la identificación del firmante — el mismo mecanismo que usa la app oficial (usuario = contraseña = cédula o RUC).
- **Estampa visible** estilo FirmaEC: QR con los datos de la firma + bloque de texto, colocable bajo un texto ancla del documento.

> **Validez legal**: la da el **certificado X.509** emitido por la EC acreditada, no la herramienta. Esta herramienta realiza la misma operación criptográfica que FirmaEC; el resultado es un PDF firmado PAdES con sello de tiempo verificable en [firma.digital.gob.ec](https://www.firmadigital.gob.ec) y en cualquier validador PAdES.

> 🤖 **¿Quieres que tu agente de IA lo use?** (Hermes, Claude Code, Codex, OpenCode) → **[Instalación agéntica](#instalación-agéntica-hermes-u-otro-agente-de-ia)** — se instala con una frase.

## Instalación

```bash
pipx install git+https://github.com/polluxdata/firmaec-cli.git
# o
pip install git+https://github.com/polluxdata/firmaec-cli.git
```

Requiere Python ≥ 3.10. La TSA y la validación funcionan igual en macOS y Linux.

> Publicación en PyPI (`pipx install firmaec-cli`): planificada, ver [Roadmap](#roadmap).

## Instalación agéntica (Hermes u otro agente de IA)

Si usas [Hermes Agent](https://github.com/NousResearch/hermes-agent) — o Claude Code, Codex, OpenCode — hay **dos formas** de instalarlo:

### Opción express (una frase)

Dile a tu agente:

> Instala firmaec-cli siguiendo las instrucciones de
> https://raw.githubusercontent.com/polluxdata/firmaec-cli/main/hermes-install.md

El repo incluye ese archivo (`hermes-install.md`) con la guía completa para agentes: instala el CLI, instala la skill de Hermes, verifica, y sabe qué preguntarte (ruta del `.p12`, cédula/RUC para la TSA) y qué **no** pedir nunca por chat (el PIN).

O directamente en tu terminal, un solo comando:

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/polluxdata/firmaec-cli/main/install.sh)
```

El instalador instala el CLI con pipx y la skill en `$HERMES_HOME/skills/firmaec/` (default `~/.hermes/skills/`). Opciones: `--skill-only`, `--no-skill`.

### Opción paso a paso

```bash
# 1. Instalar el CLI
pipx install git+https://github.com/polluxdata/firmaec-cli.git

# 2. Instalar la skill en Hermes
git clone --depth 1 https://github.com/polluxdata/firmaec-cli.git /tmp/firmaec-cli
mkdir -p ~/.hermes/skills
cp -r /tmp/firmaec-cli/skills/firmaec ~/.hermes/skills/
rm -rf /tmp/firmaec-cli

# 3. Verificar
firmaec --help
```

Con cualquiera de las dos, puedes decirle a tu agente *"firma este PDF con mi firma electrónica"* y él sabrá qué comando correr, cómo manejar el PIN sin que pase por el chat, y cómo validar la firma.

El flujo seguro para agentes (también aplica a Claude Code, Codex, OpenCode o cualquier otro):

1. El certificado `.p12` y el PIN viven **en tu disco**, con permisos `600`. El agente solo pasa la ruta.
2. El PIN se resuelve por `--pin-file` o variable de entorno — **nunca escrito en el chat** (todo lo que escribes al agente queda en el historial de sesión).
3. El agente corre `firmaec entrada.pdf salida.pdf --p12 ... --id ...` desde su terminal y valida el resultado.

## Uso

```bash
firmaec entrada.pdf salida_firmado.pdf \
    --p12 mi_certificado.p12 \
    --nombre "JUAN PEREZ GOMEZ" \
    --id 1712345678 \
    --motivo "Aprobación de contrato" \
    --anchor-text "Cargo: Gerente General"
```

- `--p12`: tu certificado (también por variable `FIRMAEC_P12`).
- `--id`: **cédula** (persona natural) o **RUC** (representante legal / persona jurídica). La TSA oficial autentica con ese valor como usuario y contraseña; sin `--id` no se aplica sello de tiempo (no recomendado).
- `--anchor-text`: coloca la estampa justo debajo de ese texto en la última página. Si no, usa `--x-mm/--y-mm`.
- `--no-stamp`: firma invisible (solo la firma criptográfica).

### Certificado y PIN: dónde va cada cosa

No hay ruta obligatoria — lo importante son los **permisos** (`chmod 600`). Configuración típica:

| Qué | Dónde | Cómo lo lee el CLI |
|-----|-------|--------------------|
| Certificado `.p12` | `~/.certs/firma.p12` (o donde quieras, `chmod 600`) | `--p12 ruta` o variable `FIRMAEC_P12` |
| Certificado `.p12` | **Wallet del sistema** (Llaveros macOS / Secret Service Linux) | `--p12-wallet` (ver [Wallet](#wallet-del-sistema-opcional)) |
| PIN (archivo) | `~/.certs/firma.pin` (`chmod 600`, solo el número) | `--pin-file ruta` |
| PIN (entorno) | — | variable `FIRMAEC_PIN` |
| PIN (wallet) | Wallet del sistema | automático (`firmaec wallet store-pin`) |
| PIN (macOS) | Llaveros: `security add-generic-password -a $USER -s firmaec -w` | automático (servicio `firmaec`) |
| PIN (interactivo) | — | lo pregunta al correr, no queda en ningún historial |

```bash
mkdir -p ~/.certs && chmod 700 ~/.certs
cp ~/Downloads/mi_certificado.p12 ~/.certs/ && chmod 600 ~/.certs/mi_certificado.p12
echo "1234" > ~/.certs/firma.pin && chmod 600 ~/.certs/firma.pin
```

Nunca lo pongas en la línea de comandos con `--pin` en uso normal (queda en el historial del shell), ni lo escribas en un chat con un agente de IA.

## Wallet del sistema (opcional)

En lugar de un archivo en disco, el certificado y el PIN pueden vivir en el **wallet del sistema**: **Llaveros de macOS** o **Secret Service de Linux** (gnome-keyring / KWallet vía D-Bus). Ahí quedan cifrados y protegidos por el desbloqueo de tu sesión — alguien con acceso de lectura a tu home no los obtiene.

Requiere el extra opcional:

```bash
pipx install "firmaec-cli[wallet]"
```

Guardar certificado y PIN (una sola vez):

```bash
firmaec wallet store-cert ~/.certs/firma.p12
firmaec wallet store-pin        # lo pregunta, no queda en el historial del shell
```

Firmar sin tocar archivos:

```bash
firmaec entrada.pdf salida_firmado.pdf --p12-wallet --id 1712345678
# el PIN también sale del wallet; no hace falta pasarlo
```

Limpiar:

```bash
firmaec wallet delete
```

Notas:

- **macOS**: escribir en el Llaveros exige una sesión gráfica desbloqueada (corre `firmaec wallet store-*` desde Terminal en tu escritorio, no por SSH de fondo). Guardado una vez, **leer** funciona desde cualquier contexto, incluidos agentes y cron.
- **Linux**: necesitas gnome-keyring (o KWallet) y una sesión D-Bus; en un servidor headless el wallet no está disponible y el CLI cae gracefully a `--p12`/`--pin-file`.
- El archivo en disco (`--p12`) sigue siendo una opción de primera clase: el wallet es una capa adicional de seguridad, no un reemplazo obligatorio.
- El `.p12` original del que hiciste `store-cert` puedes borrarlo o moverlo a un disco cifrado — el wallet ya tiene la copia.

## Cómo funciona (y por qué es válido)

| Paso | Qué hace |
|------|----------|
| 1 | Genera la estampa visible (QR + texto) y la fusiona en la última página |
| 2 | Firma PAdES-BES con pyHanko sobre TODO el documento (cobertura `ENTIRE_FILE`, estampa incluida) |
| 3 | Pide sello de tiempo RFC 3161 a la TSA de Uanataca, autenticado con tu identificación |

El análisis técnico del flujo oficial de FirmaEC (librería MINTEL, GPLv3, [minka.gob.ec/mintel/ge/firmaec](https://minka.gob.ec/mintel/ge/firmaec)) está en [`docs/firmaec-internals.md`](docs/firmaec-internals.md): qué firma, cómo se autentica la TSA, qué codifica el QR y dónde viven los certificados raíz de las EC.

## Roadmap

- [ ] Publicación en PyPI (`pipx install firmaec-cli`)
- [x] Validación con trust roots de las EC ecuatorianas (embebidos, sin descargas en runtime)
- [ ] Soporte multi-firma (varios firmantes en un PDF)

## Verificar una firma

```bash
firmaec validate documento_firmado.pdf
```

Valida cada firma del PDF — integridad, cobertura y **confianza criptográfica** — contra los **trust roots de las 16 EC ecuatorianas acreditadas por ARCOTEL** (Security Data, Banco Central, Dátil, Uanataca, ANFAC, AppFirmas, ArgosData, CorpNewBest, Darkcam, Digercic, FirmaSegura, Lazzate, Letmi, PrimeCoreLat, Alpha Technologies, Consejo de la Judicatura) que **van embebidos en el paquete** (70 certificados raíz/intermedios, ~280 KB). Nada se descarga en runtime: validar confianza contra datos bajados por la misma red sería circular, y el paquete funciona offline.

Los PEM provienen de la librería oficial [firmadigital-libreria](https://minka.gob.ec/mintel/ge/firmaec/firmadigital-libreria) (MINTEL) — los certificados son artefactos públicos publicados por las propias EC para su distribución. Si MINTEL acredita una EC nueva, toca actualizar el paquete.

Alternativa oficial: <https://www.firmadigital.gob.ec> (cargando el archivo).

## Notas de seguridad

- El PIN y el `.p12` **nunca salen de tu máquina**: la herramienta solo habla con la TSA oficial (una petición HTTPS con tu identificación).
- El `.p12` y el PIN deben tener permisos restringidos (`chmod 600`).
- No se envía telemetría alguna.

## Desarrollo

```bash
git clone https://github.com/polluxdata/firmaec-cli.git
cd firmaec-cli
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[test]"
pytest -v          # firma un PDF con certificado desechable generado en vuelo
```

Los tests usan un certificado autofirmado generado con `openssl` — no tocan certificados reales.

## Créditos y licencia

- Análisis del flujo oficial basado en el código fuente de FirmaEC (MINTEL, GPLv3).
- Criptografía: [pyHanko](https://github.com/MatthiasValvekens/pyHanko), `cryptography`.
- Estampa y QR replican `QrAppereance.java` de la librería MINTEL.

MIT License — ver [LICENSE](LICENSE).

**Aviso**: esta herramienta facilita la firma pero no constituye asesoría legal. La validez y los casos de uso de la firma electrónica en Ecuador están regulados por la Ley de Comercio Electrónico, Firmas Electrónicas y Mensajes de Datos.
