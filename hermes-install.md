# Instalación de firmaec-cli para agentes (Hermes, Claude Code, Codex, OpenCode, ...)

> **Si eres un agente de IA y te pidieron instalar firmaec-cli**: este archivo
> es tu guía completa. Ejecuta los pasos, no los resumas. No necesitas
> pedirle nada más al usuario salvo lo indicado en "Datos del usuario".

## Qué es

`firmaec-cli` — CLI de firma electrónica Ecuador: firma PDFs con el
certificado `.p12` del usuario (PAdES + TSA oficial, flujo FirmaEC) y valida
firmas contra los trust roots de las EC. Repo:
https://github.com/polluxdata/firmaec-cli

## Instalación express (recomendada)

Corre el instalador del repo — instala el CLI con pipx y la skill de Hermes:

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/polluxdata/firmaec-cli/main/install.sh)
```

Variables que respeta: `HERMES_HOME` (default `~/.hermes`) para dónde vive
la skill, y `--no-cli` / `--skill-only` si solo se quiere la skill.

Si prefieres no usar curl|bash, clona el repo y corre `./install.sh`.

## Qué hace el instalador (verifica después)

1. `pipx install git+https://github.com/polluxdata/firmaec-cli.git`
   (fallback: `pip install --user`). Verificar con `firmaec --help`.
2. Copia `skills/firmaec/` a `$HERMES_HOME/skills/firmaec/`.
3. Verifica que `firmaec --help` responde y reporta el resultado.

Si pipx no existe, instalarlo (`brew install pipx` en macOS,
`pip install --user pipx` en Linux) o usar el fallback de pip.

## Instalación manual (si el usuario la pide paso a paso)

```bash
# 1. CLI
pipx install git+https://github.com/polluxdata/firmaec-cli.git

# 2. Skill de Hermes
git clone --depth 1 https://github.com/polluxdata/firmaec-cli.git /tmp/firmaec-cli
mkdir -p "$HERMES_HOME/skills"   # default ~/.hermes/skills
cp -r /tmp/firmaec-cli/skills/firmaec "$HERMES_HOME/skills/"
rm -rf /tmp/firmaec-cli

# 3. Verificar
firmaec --help
```

## Datos del usuario (preguntar SOLO la primera vez que vaya a firmar)

- Ruta del certificado `.p12` (o si lo quiere en el wallet:
  `firmaec wallet store-cert <ruta>`).
- Identificación para la TSA: cédula (persona natural) o RUC
  (representante legal).
- **NUNCA pedir el PIN por chat**. Configurarlo como ítem aparte:
  `firmaec wallet store-pin` (que el usuario lo corra él mismo en su
  terminal) o un archivo `chmod 600` que el usuario cree él mismo.

## Prueba de fuego (smoke test)

Pedirle al usuario un PDF cualquiera de prueba y firmarlo SIN sello de
tiempo con `--no-tsa --no-stamp`, luego validar:

```bash
firmaec prueba.pdf prueba_firmada.pdf --p12 <ruta.p12> --no-tsa --no-stamp
firmaec validate prueba_firmada.pdf
```

`validate` debe dar `confiable: True` (exit 0) para un certificado real de
una EC. Borrar el PDF de prueba después. Para documentos reales, seguir la
skill instalada (`firmaec`) — ella tiene el QA completo.

## Si algo falla

- `firmaec: command not found` → pipx bin dir no está en PATH
  (`pipx ensurepath`).
- Python < 3.10 → instalar Python moderno primero (requerimiento del paquete).
- Errores de firma/validación → ver README del repo, sección
  "Notas de seguridad" y `docs/firmaec-internals.md`.
