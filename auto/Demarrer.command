#!/bin/sh
cd "$(dirname "$0")" || exit 1
python3 -I -B -S mizan_auto.py guide
