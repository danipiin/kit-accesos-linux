#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.local/bin:$HOME/.opencode/bin:$PATH"
echo 'Esto instala los motores, no inicia una sesión ni descarga modelos automáticamente.'
read -r -p 'Escribe MOTORES para instalar lo que falte: ' x
[[ $x == MOTORES ]] || exit 1
t=$(mktemp -d)
trap 'rm -rf -- "$t"' EXIT
if ! command -v opencode >/dev/null; then
 curl --proto '=https' -fsSL https://opencode.ai/v2/install -o "$t/opencode.sh"
 bash -n "$t/opencode.sh"
 bash "$t/opencode.sh"
fi
if ! command -v ollama >/dev/null; then
 curl --proto '=https' -fsSL https://ollama.com/install.sh -o "$t/ollama.sh"
 sh -n "$t/ollama.sh"
 sh "$t/ollama.sh"
fi
command -v opencode; command -v ollama
