"""Allow running the CLI via ``python -m bim_qc``."""

import sys

from bim_qc.cli import main

if __name__ == "__main__":
    sys.exit(main())
