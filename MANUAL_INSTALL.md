# Manual Install: Seerr on FreeBSD

This guide covers installing Seerr 3.2.0 on FreeBSD 14.x amd64 without using
the ports framework. This procedure has been tested in an iocage jail but
should work on bare metal or other jail managers as well.

## Prerequisites

- FreeBSD 14.x amd64
- Network access during install
- ~2GB free disk space

## Step 1: Install System Dependencies

```sh
pkg update && pkg upgrade -y
pkg install -y node22 npm-node22 git python3 gmake gcc sqlite3
```

## Step 2: Install pnpm

Seerr uses pnpm as its package manager. Install it via corepack, which is
bundled with Node.js:

```sh
corepack enable
corepack prepare pnpm@latest --activate
```

## Step 3: Clone Seerr

```sh
mkdir -p /opt/seerr && cd /opt/seerr
git clone https://github.com/seerr-team/seerr.git .
git checkout v3.2.0
```

## Step 4: Patch package.json

Seerr has several native addon dependencies that pnpm treats as optional and
silently skips when they fail to build. This patch forces them to be installed
and built:

```sh
python3 - << 'EOF'
import json

with open('/opt/seerr/package.json', 'r') as f:
    pkg = json.load(f)

if 'pnpm' not in pkg:
    pkg['pnpm'] = {}

pkg['pnpm']['onlyBuiltDependencies'] = [
    'bcrypt',
    'better-sqlite3',
    'sharp',
    'sqlite3',
    'unrs-resolver',
]

with open('/opt/seerr/package.json', 'w') as f:
    json.dump(pkg, f, indent=2)

print("Done")
EOF
```

## Step 5: Install Native Dependencies

pnpm treats several native addons as optional and will silently skip them if
building fails. Force them as direct dependencies:

```sh
cd /opt/seerr
CYPRESS_INSTALL_BINARY=0 pnpm add bcrypt better-sqlite3 sharp sqlite3
CYPRESS_INSTALL_BINARY=0 pnpm install --frozen-lockfile
```

## Step 6: Patch Next.js SWC

Seerr uses Next.js 14, which requires a native SWC compiler binary. Vercel
stopped publishing FreeBSD binaries for this after Next.js 13.2.5. This patch
makes Next.js use its built-in WASM fallback instead.

Download `fix-swc.sh` from this repository and run it:

```sh
sh fix-swc.sh /opt/seerr
```

Or apply the patches manually:

```sh
BASE="/opt/seerr/node_modules/.pnpm"
NEXT=$(find "$BASE" -maxdepth 1 -type d -name "next@14*" | head -1)
DIST="$NEXT/node_modules/next/dist"

# Stub out native binary download
python3 - << 'PYEOF'
import re, glob

for path in glob.glob("/opt/seerr/node_modules/.pnpm/next@14*/node_modules/next/dist/*/lib/download-swc.js"):
    with open(path) as f:
        content = f.read()
    pattern = r'async function downloadNativeNextSwc\(version, bindingsDirectory, triplesABI\) \{.*?\n\}'
    replacement = '''async function downloadNativeNextSwc(version, bindingsDirectory, triplesABI) {
    // Patched: no FreeBSD native binary available, skip to WASM fallback
    return;
}'''
    content, n = re.subn(pattern, replacement, content, flags=re.DOTALL)
    if n:
        with open(path, 'w') as f:
            f.write(content)
        print(f"Patched: {path}")
PYEOF

# Enable WASM fallback by default
for f in \
    "$DIST/build/swc/index.js" \
    "$DIST/esm/build/swc/index.js"; do
    sed -i '' \
        's/async function loadBindings(useWasmBinary = false)/async function loadBindings(useWasmBinary = true)/' \
        "$f" && echo "Patched: $f"
done
```

## Step 7: Build

```sh
cd /opt/seerr
pnpm build
```

This will take several minutes. You should see `Downloading WASM swc package`
during the Next.js build step — this confirms the WASM fallback is working.

## Step 8: Fix SQLite Migrations

Seerr has a bug in its SQLite migrations that causes fresh installs to fail.
This only affects new installations — upgrades from existing Overseerr or
Jellyseerr instances are not affected.

Download `fix-migrations.py` from this repository and run it:

```sh
python3 fix-migrations.py /opt/seerr/dist/migration/sqlite/
```

## Step 9: Create a Dedicated User

```sh
pw useradd -n seerr -d /opt/seerr -s /usr/sbin/nologin -c "Seerr daemon"
chown -R seerr:seerr /opt/seerr
```

## Step 10: RC Init Script

```sh
cat > /etc/rc.d/seerr << 'EOF'
#!/bin/sh
# PROVIDE: seerr
# REQUIRE: NETWORKING DAEMON
# KEYWORD: shutdown

. /etc/rc.subr

name="seerr"
rcvar="seerr_enable"

load_rc_config $name

: ${seerr_enable:=NO}
: ${seerr_user:=seerr}
: ${seerr_group:=seerr}
: ${seerr_port:=5055}
: ${seerr_dir:=/opt/seerr}
: ${seerr_log:=/var/log/seerr.log}

pidfile="/var/run/${name}.pid"

start_precmd="${name}_prestart"
start_cmd="${name}_start"
stop_cmd="${name}_stop"
status_cmd="${name}_status"

seerr_prestart()
{
    if [ ! -d "${seerr_dir}/config" ]; then
        mkdir -p "${seerr_dir}/config"
        chown ${seerr_user}:${seerr_group} "${seerr_dir}/config"
    fi
}

seerr_start()
{
    echo "Starting ${name}."
    /usr/sbin/daemon -u ${seerr_user} -p ${pidfile} -f \
        /usr/bin/env NODE_ENV=production PORT=${seerr_port} \
        CONFIG_DIRECTORY=${seerr_dir}/config \
        /usr/local/bin/node ${seerr_dir}/dist/index.js
}

seerr_stop()
{
    if [ -f "${pidfile}" ]; then
        echo "Stopping ${name}."
        kill $(cat ${pidfile}) 2>/dev/null
        rm -f ${pidfile}
    else
        echo "${name} is not running."
    fi
}

seerr_status()
{
    if [ -f "${pidfile}" ] && kill -0 $(cat ${pidfile}) 2>/dev/null; then
        echo "${name} is running as pid $(cat ${pidfile})."
    else
        echo "${name} is not running."
    fi
}

run_rc_command "$1"
EOF

chmod +x /etc/rc.d/seerr
```

## Step 11: Enable and Start

```sh
sysrc seerr_enable="YES"
service seerr start
```

Seerr will be available at `http://localhost:5055`.

## Verify

```sh
service seerr status
tail -f /var/log/seerr.log
```

You should see `Starting Seerr version 3.2.0` and eventually
`Server ready on port 5055`.

## Upgrading

When a new version of Seerr is released:

1. Stop the service: `service seerr stop`
2. Back up your config: `cp -r /opt/seerr/config /tmp/seerr-config-backup`
3. Pull the new version: `cd /opt/seerr && git fetch && git checkout vX.Y.Z`
4. Repeat steps 5–8 above
5. Restore ownership: `chown -R seerr:seerr /opt/seerr`
6. Start the service: `service seerr start`

Note that the SWC patch (step 6) must be reapplied after every update since
it modifies compiled files in `node_modules/`.

## Troubleshooting

**Service won't start / exits immediately**
Check the log: `tail -50 /var/log/seerr.log`

**Migration failed on first start**
Make sure you ran `fix-migrations.py` after the build (step 8).

**`better-sqlite3` or other native module errors**
The native addons may need to be rebuilt:
```sh
cd /opt/seerr
pnpm rebuild bcrypt better-sqlite3 sharp sqlite3
```

**Port 5055 already in use**
Set a different port in `/etc/rc.conf`:
```sh
sysrc seerr_port="5056"
```
