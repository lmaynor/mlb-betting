#!/bin/sh
# Independent plain-git spot check (no python). Read-only.
# usage: spotcheck.sh <branches.txt> ; run inside any clone of the repo after git fetch
M=origin/main
D=origin/beezy-ops/reference-docs-2026-12-27
anc=0; tree=0; fail=0
while read b; do
  [ -z "$b" ] && continue
  if git merge-base --is-ancestor "origin/$b" "$M"; then anc=$((anc+1)); echo "ANCESTOR-OF-MAIN $b"
  else
    t=$(git rev-parse "origin/$b^{tree}")
    c=$(git log --format='%T %H' "$M" | awk -v t="$t" '$1==t{print $2; exit}')
    if [ -n "$c" ]; then tree=$((tree+1)); echo "TREE-IDENTICAL-TO-MAIN-COMMIT $b $c"
    else fail=$((fail+1)); echo "NOT-PROVEN $b"; fi
  fi
done < "$1"
echo "ancestor=$anc tree_identical=$tree not_proven=$fail"
