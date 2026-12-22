"""Package an ARM64 Linux CLI using the shared Linux packager."""
from linux_bundle import main


if __name__ == '__main__':
    main(default_arch='arm64')
