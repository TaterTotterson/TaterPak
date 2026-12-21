#!/bin/sh
# Run the native API, detector and CLI suites with real Windows executables.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
export TATERPAK_EXE="$(realpath "$1")"
export TATERPAK_TEST="$(realpath "$2")"
export WINE="${WINE:-wine64}"
export WINEDEBUG="${WINEDEBUG:--all}"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cat > "$tmp/taterpak" <<'WRAPPER'
#!/bin/sh
exec "$WINE" "$TATERPAK_EXE" "$@"
WRAPPER
cat > "$tmp/library" <<'WRAPPER'
#!/bin/sh
exec "$WINE" "$TATERPAK_TEST" "$@"
WRAPPER
chmod +x "$tmp/taterpak" "$tmp/library"
"$tmp/library"
python3 -B "$root/tests/native_profiles.py" "$tmp/library"
python3 -B "$root/tests/cli_test.py" "$tmp/taterpak" "$tmp/library"
