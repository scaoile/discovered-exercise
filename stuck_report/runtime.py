import sys


MINIMUM_PYTHON = (3, 9)


def check_python_version():
    if sys.version_info < MINIMUM_PYTHON:
        current = ".".join(str(part) for part in sys.version_info[:3])
        minimum = ".".join(str(part) for part in MINIMUM_PYTHON)
        sys.stderr.write(
            "Error: this tool requires Python {} or newer; "
            "you are running Python {}. Please upgrade Python and try again.\n".format(
                minimum, current
            )
        )
        return False
    return True
