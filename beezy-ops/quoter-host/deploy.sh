#!/bin/bash
# deploy.sh — install a specified git SHA of the mlb-betting repo onto
# kalshi-quoter-1. Run from the dev VM. Installs ONLY: it never starts the
# quoter and never touches the GCS ENABLE/STOP flags. Starting the quoter
# on the VM is the separate swap procedure in README.md.
#
# Usage: deploy.sh <git-sha> [worktree]
#   <git-sha>   any ref resolvable in the worktree (e.g. 3547ae1)
#   [worktree]  default ~/workspace/mlb-betting-gatefix (the MAK-02 branch
#               worktree; the fill-test release commits are local-only, so
#               the archive is built from the local tree, not GitHub)
set -euo pipefail

SHA_IN="${1:?usage: deploy.sh <git-sha> [worktree]}"
WT="${2:-$HOME/workspace/mlb-betting-gatefix}"
HERE="$(cd "$(dirname "$0")" && pwd)"
VM=kalshi-quoter-1
ZONE=us-central1-a
PROJECT=concrete-crow-445205-m4
export PATH="$HOME/google-cloud-sdk/bin:$PATH"

FULL_SHA="$(git -C "$WT" rev-parse "$SHA_IN")"
echo "deploying $FULL_SHA from $WT"

TARBALL="/tmp/kalshi-quoter-$FULL_SHA.tar.gz"
git -C "$WT" archive --format=tar.gz -o "$TARBALL" "$FULL_SHA"
ls -la "$TARBALL"

gcloud compute scp --tunnel-through-iap --zone="$ZONE" --project="$PROJECT" \
  "$TARBALL" "$HERE/remote-install.sh" "$VM:/tmp/"

gcloud compute ssh --tunnel-through-iap --zone="$ZONE" --project="$PROJECT" "$VM" \
  --command="chmod +x /tmp/remote-install.sh && sudo /tmp/remote-install.sh $FULL_SHA /tmp/kalshi-quoter-$FULL_SHA.tar.gz"

echo "deploy complete: $FULL_SHA is the current release on $VM (service left stopped/disabled)"
