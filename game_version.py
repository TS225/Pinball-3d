"""What this build is: the version the window and the release carry.

One place for the number, so the window title, the source folder and the release
document cannot disagree with each other.

`VERSION` is the release the distribution is named after.  `TITLE` is the name the
release gives the program.  `BANNER` is the line a log starts with, so a report says
which build produced it.

V 2.0 includes some feature and performance improvements.

The file is called `game_version.py`, not `version.py`: Drive ships these games
inside its own executable, and Drive's own `version.py` would shadow this one there.

Everything here is game code and carries the same licence as the rest of the game:
see `UNLICENSE.txt`.
"""

MAJOR = 2
MINOR = 0
PATCH = 0

VERSION = "%d.%d.%d" % (MAJOR, MINOR, PATCH)        # the release number
TITLE = "3D Pinball %d.%d" % (MAJOR, MINOR)              # the window's name
BANNER = "3D Pinball %s" % VERSION                       # the first line of the log


def title():
    """The window title, in the form Panda3D's `window-title` wants."""
    return TITLE


def banner():
    """`BANNER` with the machine it is running on, for a log file."""
    import platform
    return "%s on %s %s" % (BANNER, platform.system(), platform.machine())
