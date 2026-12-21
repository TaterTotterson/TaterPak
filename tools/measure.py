"""Run a local performance trial without touching the input files (macOS/Linux)."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time


def sample(exe, args, tmp):
    # Measure workspace in TMPDIR separately from the staged destination.
    peak = 0
    stop = threading.Event()

    def monitor():
        nonlocal peak
        while not stop.is_set():
            size = 0
            for folder, _, files in os.walk(tmp):
                for file in files:
                    try:
                        size += os.stat(os.path.join(folder, file)).st_size
                    except FileNotFoundError:
                        pass
            peak = max(peak, size)
            stop.wait(0.005)

    thread = threading.Thread(target=monitor)
    thread.start()
    try:
        start = time.perf_counter()
        with subprocess.Popen([exe, *args], stdout=subprocess.DEVNULL,
                              env=dict(os.environ, TMPDIR=str(tmp))) as proc:
            _, status, usage = os.wait4(proc.pid, 0)
            proc.returncode = os.waitstatus_to_exitcode(status)
            seconds = time.perf_counter() - start
            if proc.returncode:
                raise subprocess.CalledProcessError(proc.returncode, proc.args)
    finally:
        stop.set()
        thread.join()
    return round(seconds, 5), usage.ru_maxrss * (1 if sys.platform == 'darwin' else 1024), peak


def manifest(folder):
    result = {}
    for p in sorted(folder.iterdir()):
        if (p.is_file() and not p.is_symlink() and not p.name.startswith('.')
                and p.suffix.lower() != '.tpak'):
            with p.open('rb') as f:
                result[p.name] = hashlib.file_digest(f, 'sha256').hexdigest()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('exe', type=Path)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--trials', type=int, default=3)
    parser.add_argument('--quick', action='store_true')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--64', action='store_true', dest='wide')
    mode.add_argument('--fast-load', action='store_true')
    parser.add_argument('--threads', type=int, choices=range(1, 33))
    args = parser.parse_args()
    if args.trials < 1:
        parser.error('Specify at least one trial')
    exe = args.exe.resolve()
    opts = (['--quick'] if args.quick else []) + (['--64'] if args.wide else [])
    if args.fast_load:
        opts.append('--fast-load')
    common = ['--threads', str(args.threads)] if args.threads else []
    original = manifest(args.folder)
    version = subprocess.check_output([exe, '--version'], text=True).split()[1]
    writer = csv.writer(sys.stdout)
    writer.writerow(('version', 'workload', 'trial', 'operation', 'seconds', 'peak_rss_bytes',
                     'sampled_scratch_bytes', 'archive_bytes', 'quick', 'width', 'threads', 'fast_load'))
    for trial in range(1, args.trials+1):
        with tempfile.TemporaryDirectory() as root:
            work = Path(root)
            packs, restored, tmp = work/'packs', work/'restored', work/'tmp'
            tmp.mkdir()
            for operation, arguments in [('pack', [args.folder, '-o', packs, *opts]),
                                         ('verify', [packs]), ('unpack', [packs, '-o', restored])]:
                stats = sample(exe, [operation, *arguments, *common], tmp)
                size = sum(f.stat().st_size for f in packs.glob('*.tpak'))
                writer.writerow((version, args.folder.name, trial, operation, *stats, size,
                                 args.quick, 64 if args.wide else 32, args.threads or 'auto', args.fast_load))
                sys.stdout.flush()
            if original != manifest(restored) or original != manifest(args.folder):
                raise ValueError('Round-trip mismatch. Use an input set with unchanged filenames and formats.')


if __name__ == '__main__':
    main()
