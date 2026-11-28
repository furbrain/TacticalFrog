#!/usr/bin/env bash
# Capture a matched set of stills for comparing cameras (see README.md).
# Runs on the frog and on the CM5IO; needs only rpicam-still.
# Each shot saves a processed PNG plus a raw DNG (-r) taken straight from the
# sensor: linear, before gamma, denoise or any tuning file. Use the DNGs for
# low-light comparisons.
#
#   capture.sh LABEL [options] [-- extra rpicam-still args]
#
# Options:
#   --camera N        camera index (default 0)
#   --roi x,y,w,h     normalised sensor crop (default 0,0,1,1).
#                     Frog IMX462 as deployed: 0.125,0,0.75,1  (= ScalerCrop 240,0,1440,1080)
#   --tuning FILE     libcamera tuning file (frog: imx462_beta.json)
#   --shutters "..."  exposure times in us   (default "10000 20000 40000")
#   --gains "..."     analogue gains         (default "1 2 4 8 16")
#   --denoise MODE    rpicam denoise mode    (default cdn_off)
#   --cal SECS        instead of the sweep, take a calibration image every 2 s for SECS
#   --out DIR         output root            (default ./captures)
set -euo pipefail

[[ $# -ge 1 ]] || { sed -n 2,20p "$0"; exit 1; }
LABEL=$1; shift
CAMERA=0; ROI=0,0,1,1; TUNING=""; SHUTTERS="10000 20000 40000"; GAINS="1 2 4 8 16"
DENOISE=cdn_off; CAL=0; OUT=./captures; EXTRA=()
while [[ $# -gt 0 ]]; do
    case $1 in
        --camera) CAMERA=$2; shift 2;;
        --roi) ROI=$2; shift 2;;
        --tuning) TUNING=$2; shift 2;;
        --shutters) SHUTTERS=$2; shift 2;;
        --gains) GAINS=$2; shift 2;;
        --denoise) DENOISE=$2; shift 2;;
        --cal) CAL=$2; shift 2;;
        --out) OUT=$2; shift 2;;
        --) shift; EXTRA=("$@"); break;;
        *) echo "unknown option $1"; exit 1;;
    esac
done

DIR="$OUT/$LABEL"; mkdir -p "$DIR"
COMMON=(--camera "$CAMERA" --roi "$ROI" --width 640 --height 480 --rotation 180
        -n -e png --denoise "$DENOISE")
[[ -n $TUNING ]] && COMMON+=(--tuning-file "$TUNING")
COMMON+=("${EXTRA[@]}")

echo "label=$LABEL camera=$CAMERA roi=$ROI tuning=${TUNING:-default} denoise=$DENOISE extra=${EXTRA[*]:-}" > "$DIR/settings.txt"
date >> "$DIR/settings.txt"

if [[ $CAL -gt 0 ]]; then
    mkdir -p "$DIR/cal"
    echo "Calibration: move the circle grid around the whole frame (corners too), ${CAL}s..."
    rpicam-still "${COMMON[@]}" -t $((CAL*1000)) --timelapse 2000 -o "$DIR/cal/cal_%04d.png"
    exit 0
fi

shot() {  # name, extra args...
    local name=$1; shift
    rpicam-still "${COMMON[@]}" -t 1500 -r "$@" -o "$DIR/$name.png" --metadata "$DIR/$name.json" \
        --metadata-format json 2>/dev/null
    echo "  $name"
}

echo "Auto exposure reference"
shot auto_a
shot auto_b
for s in $SHUTTERS; do
    for g in $GAINS; do
        echo "shutter=${s}us gain=$g"
        shot "s${s}_g${g}_a" --shutter "$s" --gain "$g"
        shot "s${s}_g${g}_b" --shutter "$s" --gain "$g"
    done
done
echo "Done -> $DIR"
