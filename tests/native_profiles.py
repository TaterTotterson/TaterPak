"""Check native routing against the benchmark's synthetic game layouts."""
from pathlib import Path
import subprocess
import sys
import tempfile

import disc_test
import group_test
import profiles
import retro_test
import xbox_test


def main(exe):
    checked = set()

    def check(path, expected):
        result = subprocess.check_output([exe, path], text=True).strip()
        assert result == expected, (path.name, expected, result)
        checked.add(result)

    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        group_test.system_tests(root, None, check)
        retro_test.main(None, check)
        check(disc_test.ps1(root)[0], 'ps1')
        for prefix in ('80371240', '37804012', '40123780'):
            cart = root / 'n64'
            cart.write_bytes(bytes.fromhex(prefix) + bytes(4092))
            check(cart, 'n64')
        nes = root / 'game.nes'
        nes.write_bytes(b'NES\x1a\1' + bytes(11 + 16384))
        check(nes, 'nes')
        iso = root / 'xbox.iso'
        iso.write_bytes(xbox_test.image())
        check(iso, 'xbox')
        assert checked == set(profiles.PROFILES) - {'auto'}, checked
    print(len(checked), 'native routes including generic passed')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
