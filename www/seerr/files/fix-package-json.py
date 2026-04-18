#!/usr/bin/env python3
"""
Patches seerr's package.json to:
1. Force native addons as direct (non-optional) dependencies so pnpm
   actually builds them instead of silently skipping them.
2. Allow build scripts for native packages via onlyBuiltDependencies.

Called from the port's post-patch target.
Usage: patch-package-json.py /path/to/package.json
"""

import json
import sys

if len(sys.argv) != 2:
    print(f"Usage: {sys.argv[0]} /path/to/package.json", file=sys.stderr)
    sys.exit(1)

path = sys.argv[1]

with open(path, 'r') as f:
    pkg = json.load(f)

# Force native addons as direct dependencies
native_deps = {
    'bcrypt': '6.0.0',
    'better-sqlite3': '^12.9.0',
    'sharp': '^0.33.4',
    'sqlite3': '5.1.7',
}

if 'dependencies' not in pkg:
    pkg['dependencies'] = {}

for dep, ver in native_deps.items():
    pkg['dependencies'][dep] = ver

# Allow build scripts for native packages and unrs-resolver
if 'pnpm' not in pkg:
    pkg['pnpm'] = {}

pkg['pnpm']['onlyBuiltDependencies'] = [
    'bcrypt',
    'better-sqlite3',
    'sharp',
    'sqlite3',
    'unrs-resolver',
]

with open(path, 'w') as f:
    json.dump(pkg, f, indent=2)

print(f"Patched {path}")
