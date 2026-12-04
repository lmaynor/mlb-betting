#!/bin/bash
URL="https://downloads.neilball.org/NBA-2025-26-Available-Tracking.zip"
TOTAL=5170096251
N=16
CHUNK=$(( (TOTAL + N - 1) / N ))
UA="Beezy Research (beezy.fyi; research@beezy.fyi)"
for i in $(seq 0 $((N-1))); do
  START=$((i*CHUNK)); END=$((START+CHUNK-1)); [ $END -ge $TOTAL ] && END=$((TOTAL-1))
  curl -sL -A "$UA" -r ${START}-${END} -o part_$(printf %02d $i) "$URL" &
done
wait
cat part_* > NBA-2025-26-Available-Tracking.zip
ls -la NBA-2025-26-Available-Tracking.zip
sha256sum NBA-2025-26-Available-Tracking.zip
