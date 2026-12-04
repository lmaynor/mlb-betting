#!/bin/bash
URL="https://downloads.neilball.org/NBA-2025-26-Available-Tracking.zip"
TOTAL=5170096251; N=16; CHUNK=$(( (TOTAL + N - 1) / N ))
UA="Beezy Research (beezy.fyi; research@beezy.fyi)"
for i in 05 09 11 14 15; do
  F=part_$i; DEC=$((10#$i))
  START=$((DEC*CHUNK)); END=$((START+CHUNK-1)); [ $END -ge $TOTAL ] && END=$((TOTAL-1))
  CUR=$(stat -c%s "$F")
  curl -sL --retry 5 --retry-all-errors -A "$UA" -r $((START+CUR))-${END} "$URL" >> "$F" &
done
wait
cat part_* > NBA-2025-26-Available-Tracking.zip
ls -la NBA-2025-26-Available-Tracking.zip
sha256sum NBA-2025-26-Available-Tracking.zip
