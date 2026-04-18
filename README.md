# seerr-freebsd-port

An unofficial FreeBSD port for [Seerr](https://docs.seerr.dev/) — the open-source media request and discovery manager for Jellyfin, Plex, and Emby (formerly Overseerr/Jellyseerr).

## Status

**Working but unofficial.** This port builds and runs correctly on FreeBSD 14.x amd64, but has known issues that prevent submission to the official FreeBSD ports tree at this time. See [Known Issues](#known-issues) below.

## What's Included

```
www/seerr/
├── Makefile
├── distinfo
├── pkg-descr
├── pkg-message
├── pkg-plist
└── files/
    ├── seerr.in              # RC script
    ├── fix-swc.sh            # Patches Next.js SWC for FreeBSD WASM fallback
    ├── fix-package-json.py   # Forces native addons as non-optional dependencies
    └── fix-migrations.py     # Fixes broken SQLite migrations on fresh install
```

## Requirements

- FreeBSD 14.x amd64
- `node22` package (`pkg install node22`)
- `python3` package (`pkg install python3`)
- `gmake` and `gcc` packages (`pkg install gmake gcc`)

> **Note:** Install `node22` via `pkg` before building from ports to avoid
> rebuilding it from source, which can fail if `c-ares` has known
> vulnerabilities in your quarterly ports tree.

## Installation

### From this port

```sh
# Clone this repo
git clone https://github.com/pattems/seerr-freebsd-port
cp -r seerr-freebsd-port/www/seerr /usr/ports/www/seerr

# Install node22 first if not already installed
pkg install node22 python3 gmake gcc

# Build and install
cd /usr/ports/www/seerr
make install DISABLE_VULNERABILITIES=yes
```

### Manual install (without ports)

See the [manual install procedure](MANUAL_INSTALL.md) for step-by-step instructions without the ports framework.

## Configuration

Enable and start the service:

```sh
sysrc seerr_enable="YES"
service seerr start
```

Seerr will be available at `http://localhost:5055`.

Configuration and database are stored in `/usr/local/share/seerr/config/`.

Available RC variables (set in `/etc/rc.conf`):

| Variable | Default | Description |
|----------|---------|-------------|
| `seerr_enable` | `NO` | Enable the service |
| `seerr_port` | `5055` | Port to listen on |
| `seerr_user` | `seerr` | User to run as |
| `seerr_dir` | `/usr/local/share/seerr` | Application directory |

## Known Issues

### 1. Next.js SWC binary not available for FreeBSD

Seerr 3.2.0 uses Next.js 14.2.35. Vercel stopped publishing FreeBSD SWC
binaries after Next.js 13.2.5. Next.js 14 is also end-of-life.

**Workaround:** `fix-swc.sh` patches the Next.js build internals to use the
WASM fallback instead. This works correctly but is fragile — it patches
compiled files in `node_modules/` which means it must be reapplied after any
Next.js version change.

**Upstream status:**
- [Next.js issue filed: `knownDefaultWasmFallbackTriples` / `useWasmBinary` logic bug](https://github.com/vercel/next.js/issues) — the fix is a one-line change from `&&` to `||` in the fallback condition
- Seerr will need to upgrade to Next.js 15+ for a permanent fix; Next.js 14 is EOL and unlikely to receive this patch

### 2. Large pkg-plist due to pnpm storage layout

Seerr uses pnpm, which stores packages in a content-addressed layout under
`node_modules/.pnpm/`. This produces ~77,000 files in the install tree, making
a proper `pkg-plist` impractical. The current plist uses `@preunexec` to
handle `node_modules/` cleanup on deinstall rather than tracking individual
files.

This is not accepted practice for the official FreeBSD ports tree.

**Upstream status:** Would require either seerr switching to npm/yarn, adding
a bundling step, or the port switching to a different install strategy.

### 3. SQLite migration bug on fresh install

Seerr's SQLite migrations have a bug where new columns are incorrectly
referenced during a fresh install — the migrations assume an existing database
from a prior Overseerr/Jellyseerr install. This only affects fresh installs;
upgrades from existing instances work correctly.

**Workaround:** `fix-migrations.py` patches the affected migration files
before the build.

**Upstream status:** Bug filed. This is fixable upstream and is not
architecture-specific.

## Distfiles

The port uses three distfiles:

| File | Source | Description |
|------|--------|-------------|
| `v3.2.0.tar.gz` | GitHub releases | Seerr source code |
| `seerr-3.2.0-node22-amd64-modules.tar.gz` | [pattems/seerr-freebsd-amd64](https://github.com/pattems/seerr-freebsd-amd64/releases) | Pre-built node_modules |
| `pnpm-10.24.0.tgz` | npm registry | pnpm package manager |

The `node_modules` prefetch tarball is hosted at
[pattems/seerr-freebsd-amd64](https://github.com/pattems/seerr-freebsd-amd64/releases).

```sh
cd /usr/ports/www/seerr
make prefetch
```

This requires network access and takes several minutes. The resulting tarball
must be uploaded to the distfiles hosting location and `distinfo` updated.

## License

The port framework files in this repository are MIT licensed. Seerr itself is
also MIT licensed. See [seerr's license](https://github.com/seerr-team/seerr/blob/main/LICENSE).