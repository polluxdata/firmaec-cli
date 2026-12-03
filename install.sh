#!/usr/bin/env bash
# Instalador de firmaec-cli: CLI (pipx) + skill de Hermes.
# Uso:
#   bash <(curl -fsSL https://raw.githubusercontent.com/polluxdata/firmaec-cli/main/install.sh)
# Opciones:
#   --skill-only / --no-cli   no instalar el CLI, solo la skill
#   --no-skill                no instalar la skill, solo el CLI
# Variables:
#   HERMES_HOME   home de Hermes (default ~/.hermes)
#   FIRMAEC_SRC   repo ya clonado (default: clona a un tempdir)
set -euo pipefail

REPO_URL="https://github.com/polluxdata/firmaec-cli.git"
HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}"
INSTALL_CLI=1
INSTALL_SKILL=1
TMPDIR_CLONE="$(mktemp -d)"
CLONED=0

for arg in "$@"; do
  case "$arg" in
    --skill-only|--no-cli) INSTALL_CLI=0 ;;
    --no-skill) INSTALL_SKILL=0 ;;
    *) echo "opción desconocida: $arg"; exit 1 ;;
  esac
done

cleanup() { [ "$CLONED" = "1" ] && rm -rf "$TMPDIR_CLONE/firmaec-cli" || true; }
trap cleanup EXIT

if [ "$INSTALL_SKILL" = "1" ]; then
  if [ -d "${FIRMAEC_SRC:-}" ]; then
    SRC="$FIRMAEC_SRC"
  else
    echo "==> Clonando repo (solo para copiar la skill)..."
    git clone --depth 1 "$REPO_URL" "$TMPDIR_CLONE/firmaec-cli" 1>&2
    CLONED=1
    SRC="$TMPDIR_CLONE/firmaec-cli"
  fi
fi

if [ "$INSTALL_CLI" = "1" ]; then
  echo "==> Instalando CLI con pipx..."
  if ! command -v pipx >/dev/null 2>&1; then
    if command -v brew >/dev/null 2>&1; then
      echo "    pipx no está: instalando con brew..."
      brew install pipx 1>&2
    else
      echo "    pipx no está: fallback a 'pip install --user'..."
      pip install --user "git+$REPO_URL"
    fi
  fi
  if command -v pipx >/dev/null 2>&1; then
    pipx install "git+$REPO_URL" 1>&2 || pipx install --force "git+$REPO_URL" 1>&2
    pipx ensurepath >/dev/null 2>&1 || true
  fi
fi

if [ "$INSTALL_SKILL" = "1" ]; then
  echo "==> Instalando skill de Hermes en $HERMES_HOME/skills/firmaec ..."
  mkdir -p "$HERMES_HOME/skills"
  rm -rf "$HERMES_HOME/skills/firmaec"
  cp -r "$SRC/skills/firmaec" "$HERMES_HOME/skills/"
fi

echo "==> Verificando..."
FAIL=0
if [ "$INSTALL_CLI" = "1" ]; then
  if command -v firmaec >/dev/null 2>&1; then
    echo "    CLI: OK ($(command -v firmaec))"
  else
    echo "    CLI: NO encontrado en PATH (¿pipx ensurepath + reabrir shell?)"
    FAIL=1
  fi
fi
if [ "$INSTALL_SKILL" = "1" ]; then
  if [ -f "$HERMES_HOME/skills/firmaec/SKILL.md" ]; then
    echo "    Skill: OK ($HERMES_HOME/skills/firmaec/SKILL.md)"
  else
    echo "    Skill: NO instalada"
    FAIL=1
  fi
fi

if [ "$FAIL" = "1" ]; then
  echo "Instalación COMPLETA con advertencias."
  exit 1
fi
echo "Instalación OK. Prueba: firmaec --help"
