#!/bin/bash
# remote-install.sh — runs ON kalshi-quoter-1 (invoked by deploy.sh via ssh).
# Installs one release tarball into /opt/kalshi-quoter/releases/<sha> and
# atomically flips the `current` symlink. NEVER starts the quoter; it stops
# the unit first (recorder race lesson: never replace files under a running
# unit) and leaves it stopped and disabled. The swap procedure starts it.
# Args: <full-git-sha> <tarball-path>
set -euo pipefail

SHA="$1"
TARBALL="$2"
BASE=/opt/kalshi-quoter
REL="$BASE/releases/$SHA"

# 1. Stop anything that could execute the files being replaced.
systemctl stop kalshi-quoter.service 2>/dev/null || true

# 2. Unpack into a temp dir, then rename into place atomically.
TMP="$BASE/releases/.tmp-$SHA-$$"
rm -rf "$TMP"
mkdir -p "$TMP"
tar -xzf "$TARBALL" -C "$TMP"
if [ -e "$REL" ]; then
  rm -rf "$REL.old-$$"
  mv "$REL" "$REL.old-$$"
fi
mv "$TMP" "$REL"
rm -rf "$REL.old-$$" 2>/dev/null || true

# 3. Build the release venv from the repo's pinned requirements.
cd "$REL"
python3 -m venv .venv
.venv/bin/pip install --quiet --upgrade pip
.venv/bin/pip install --quiet -r requirements.txt

# 4. Smoke check only: argparse help must load the module graph.
#    This never starts quoting (no env contract, no `live` invocation).
.venv/bin/python scripts/kalshi_rfq_fill_test.py --help > /dev/null
echo "release $SHA installed and smoke-checked"

# 5. Flip `current` atomically (symlink write-then-rename).
ln -s "releases/$SHA" "$BASE/current.new"
mv -Tf "$BASE/current.new" "$BASE/current"
readlink "$BASE/current"

# 6. Leave the service stopped and disabled; the swap starts it.
systemctl stop kalshi-quoter.service 2>/dev/null || true
systemctl disable kalshi-quoter.service 2>/dev/null || true
echo "quoter service state: $(systemctl is-active kalshi-quoter.service || true) / $(systemctl is-enabled kalshi-quoter.service || true)"
