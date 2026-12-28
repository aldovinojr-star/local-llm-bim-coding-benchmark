"""Allow ``python -m bim_qa`` as a CLI entry point."""

import sys

from bim_qa.cli import main

if __name__ == "__main__":
    sys.exit(main())
