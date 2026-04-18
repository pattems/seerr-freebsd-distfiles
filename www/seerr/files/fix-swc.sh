#!/bin/sh
# Patches Next.js 14.2.x to skip native SWC binary fetching on FreeBSD
# and use the WASM fallback instead.
#
# Called from the port's pre-build target.
# Usage: patch-swc.sh /path/to/seerr

set -e

WRKSRC="${1:?Usage: patch-swc.sh /path/to/seerr}"

# Find the next package path - the long pnpm content-addressed path
NEXT_BASE=$(find "${WRKSRC}/node_modules/.pnpm" \
    -maxdepth 1 -type d -name "next@14*" | head -1)

if [ -z "${NEXT_BASE}" ]; then
    echo "ERROR: Could not find next package in node_modules" >&2
    exit 1
fi

NEXT_DIST="${NEXT_BASE}/node_modules/next/dist"

patch_download_swc() {
    FILE="$1"
    if [ ! -f "${FILE}" ]; then
        echo "WARNING: ${FILE} not found, skipping" >&2
        return
    fi
    if grep -q "Patched: no FreeBSD native binary" "${FILE}"; then
        echo "Already patched: ${FILE}"
        return
    fi
    python3 - "${FILE}" << 'PYEOF'
import sys, re

infile = sys.argv[1]

with open(infile, 'r') as f:
    content = f.read()

pattern = r'async function downloadNativeNextSwc\(version, bindingsDirectory, triplesABI\) \{.*?\n\}'
replacement = '''async function downloadNativeNextSwc(version, bindingsDirectory, triplesABI) {
    // Patched: no FreeBSD native binary available, skip to WASM fallback
    return;
}'''

new_content, count = re.subn(pattern, replacement, content, flags=re.DOTALL)

if count == 0:
    print(f"FAILED (pattern not found): {infile}", file=sys.stderr)
    sys.exit(1)

with open(infile, 'w') as f:
    f.write(new_content)

print(f"PATCHED: {infile}")
PYEOF
}

patch_load_bindings() {
    FILE="$1"
    if [ ! -f "${FILE}" ]; then
        echo "WARNING: ${FILE} not found, skipping" >&2
        return
    fi
    if grep -q "Patched: FreeBSD WASM fallback" "${FILE}"; then
        echo "Already patched: ${FILE}"
        return
    fi
    sed -i '' \
        's/async function loadBindings(useWasmBinary = false)/async function loadBindings(useWasmBinary = true) \/* Patched: FreeBSD WASM fallback *\//' \
        "${FILE}"
    echo "PATCHED: ${FILE}"
}

echo "==> Patching download-swc.js (stub out native binary download)..."
patch_download_swc "${NEXT_DIST}/lib/download-swc.js"
patch_download_swc "${NEXT_DIST}/esm/lib/download-swc.js"

echo ""
echo "==> Patching build/swc/index.js (enable WASM fallback by default)..."
patch_load_bindings "${NEXT_DIST}/build/swc/index.js"
patch_load_bindings "${NEXT_DIST}/esm/build/swc/index.js"

echo ""
echo "Done."
