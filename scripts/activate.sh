# Source this file: source scripts/activate.sh
_EVODSH_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
if [ -d "$_EVODSH_ROOT/.venv/bin" ]; then export PATH="$_EVODSH_ROOT/.venv/bin:$PATH"; fi
if [ -d "$_EVODSH_ROOT/.tools/node-v24.22.3-linux-x64/bin" ]; then
    export PATH="$_EVODSH_ROOT/.tools/node-v24.22.3-linux-x64/bin:$PATH"
fi
if [ -d "$_EVODSH_ROOT/.tools/pnpm/node_modules/.bin" ]; then
    export PATH="$_EVODSH_ROOT/.tools/pnpm/node_modules/.bin:$PATH"
fi
unset _EVODSH_ROOT
