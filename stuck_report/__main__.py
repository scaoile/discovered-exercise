import sys

from .runtime import check_python_version

if not check_python_version():
    sys.exit(1)

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
