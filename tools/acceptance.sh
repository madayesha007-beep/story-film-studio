#!/bin/bash
# Acceptance runs for the v1.2 one-click pipeline. Output: /home/user/acceptance/*.log, verify JSON per project.
set -u
cd "$(dirname "$0")/.."
A=${ACCEPTANCE_DIR:-$PWD/acceptance}; mkdir -p $A
H=$A/history.jsonl
rm -rf $A/p3 $A/p7 $A/p11 $H
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a $A/acceptance.log; }
# memory sampler: total RSS of all engine processes (main + render workers + ffmpeg), peak per minute
( while true; do
    kb=$(ps -eo rss,args | grep -E "engine.auto|ffmpeg" | grep -v grep | awk '{s+=$1} END {print s+0}')
    echo "$(date +%s) $kb" >> $A/memory.log
    sleep 2
  done ) &
MEMPID=$!

# ---- A: 3 min, both formats, OFFLINE (network blackholed), killed mid-render then resumed
export NOPROXY_SAVE="${HTTPS_PROXY:-}"
offline_env="HTTPS_PROXY=http://127.0.0.1:9 HTTP_PROXY=http://127.0.0.1:9 https_proxy=http://127.0.0.1:9 http_proxy=http://127.0.0.1:9 NO_PROXY= no_proxy="
log "A: start 3-min both-formats run, offline"
( env $offline_env python3 -m engine.auto make --minutes 3 --format both --history $H --project $A/p3 > $A/p3_run1.log 2>&1 ) &
PID=$!
# wait until at least 6 video chunks are finished, then kill the whole run (simulated crash)
for i in $(seq 1 900); do
  n=$(ls $A/p3/5_video/16x9/chunks/*.mp4 2>/dev/null | grep -v part | wc -l)
  if [ "$n" -ge 6 ]; then break; fi
  sleep 2
done
log "A: killing the run with $n finished chunks"
pkill -9 -P $PID 2>/dev/null; kill -9 $PID 2>/dev/null; pkill -9 -f "engine.auto make --minutes 3" 2>/dev/null
sleep 3
ls $A/p3/*/done.json > $A/p3_done_before_resume.txt 2>&1
ls $A/p3/5_video/16x9/chunks/ > $A/p3_chunks_before_resume.txt 2>&1
log "A: resume"
START=$(date +%s)
env $offline_env python3 -m engine.auto make --minutes 3 --format both --history $H --project $A/p3 > $A/p3_run2.log 2>&1
log "A: resume exit $? in $(( $(date +%s) - START )) s"
python3 -m engine.auto verify $A/p3 > $A/p3_verify.json 2>&1
log "A: verified"

# ---- B: 7 min
log "B: 7-min run"
START=$(date +%s)
python3 -m engine.auto make --minutes 7 --history $H --project $A/p7 > $A/p7_run.log 2>&1
log "B: exit $? in $(( $(date +%s) - START )) s"
python3 -m engine.auto verify $A/p7 > $A/p7_verify.json 2>&1

# ---- C: 11 min
log "C: 11-min run"
START=$(date +%s)
python3 -m engine.auto make --minutes 11 --history $H --project $A/p11 > $A/p11_run.log 2>&1
log "C: exit $? in $(( $(date +%s) - START )) s"
python3 -m engine.auto verify $A/p11 > $A/p11_verify.json 2>&1
kill $MEMPID 2>/dev/null
log "ALL DONE"
