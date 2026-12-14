import sys


MINIMUM_PYTHON = (3, 9)


def check_python_version(version_info=None):
    if version_info is None:
        version_info = sys.version_info
    if version_info < MINIMUM_PYTHON:
        current = "{}.{}.{}".format(
            version_info[0], version_info[1], version_info[2]
        )
        sys.stderr.write(
            "Error: this tool requires Python 3.9 or newer; "
            "you are running Python {}. Please upgrade Python and try again.\n".format(
                current
            )
        )
        return False
    return True
