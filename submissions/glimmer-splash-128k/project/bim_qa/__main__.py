"""Allow ``python -m bim_qa`` invocation."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
