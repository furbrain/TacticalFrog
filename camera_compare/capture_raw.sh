#!/usr/bin/env bash
# Capture N successive raw DNGs of a static scene with fixed exposure.
#   capture_raw.sh NAME [SHUTTER_US] [GAIN] [N] [-- extra rpicam-still args]
# e.g. capture_raw.sh loc1 20000 8 10 -- --mode 1920:1080
# Writes NAME_01.dng ... (plus small JPEGs, useful as a visual check).
set -euo pipefail
NAME=$1; S=${2:-20000}; G=${3:-8}; N=${4:-10}
shift $(( $# < 4 ? $# : 4 )); [[ ${1:-} == -- ]] && shift
for i in $(seq -w 1 "$N"); do
    rpicam-still -n -t 500 --shutter "$S" --gain "$G" --awbgains 1,1 \
        -r --width 640 --height 480 -o "${NAME}_$i.jpg" "$@"
done
