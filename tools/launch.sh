#!/bin/sh
# Source-tree convenience launcher. Installed and packaged programs are native.
set -eu
root=$(CDPATH='' cd "$(dirname "$0")" && pwd)
case "${1-}" in
    pack|unpack|verify|list|info|--help|-h|--version|'')
        if [ ! -x "$root/build/native/taterpak" ]; then
            cmake -S "$root" -B "$root/build/native" -DCMAKE_BUILD_TYPE=Release >&2
            cmake --build "$root/build/native" --target taterpak --parallel 4 >&2
        fi
        exec "$root/build/native/taterpak" "$@"
        ;;
    benchmark) shift ;;
esac
exec python3.14 "$root/benchmarks/benchmark.py" "$@"
