"""Inventaire local en lecture seule, sans interprétation des reçus."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys

if __name__ == "__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parent/"src"))
from zor_tee._local_storage import checked_path


def inspect(directory):
    if not os.fspath(directory).strip():
        raise ValueError("directory")
    folder=checked_path(directory)
    totals=dict(temporary=0,temporary_bytes=0,empty=0,receipts=0,nonregular=0)
    with os.scandir(folder) as entries:
        for item in entries:
            if item.name.startswith(".mizan-"):
                info=item.stat(follow_symlinks=False)
                if not stat.S_ISREG(info.st_mode):
                    totals["nonregular"]+=1
                    continue
                totals["temporary"]+=1
                totals["temporary_bytes"]+=info.st_size
                totals["empty"]+=int(not info.st_size)
            elif re.fullmatch("[a-f0-9]{64}[.]json",item.name) and item.is_file(follow_symlinks=False):
                totals["receipts"]+=1
    return totals


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory")
    args=parser.parse_args()
    try:
        totals=inspect(args.directory)
    except (OSError,ValueError):
        print("Inventaire indisponible.",file=sys.stderr)
        return 2
    print(json.dumps(totals))
    return int(bool(totals["temporary"] or totals["nonregular"]))


if __name__=="__main__":
    raise SystemExit(main())
