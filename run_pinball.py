"""The entry point of the built program (this is the file Nuitka compiles).

`python pinball_panda3d.py` is how the table is run from source.  A compiled
program needs two things beside it:

* the window named after the release, so a player can see which build he has;
* an unhandled exception written somewhere he can hand over, because a release
  build has no console (`--windows-console-mode=disable`) and a crash would
  otherwise leave nothing behind.

Everything here is game code and carries the same licence as the rest of the
game: see `UNLICENSE.txt`.
"""

import os
import sys
import traceback

from panda3d.core import WindowProperties, loadPrcFileData

import game_version as version

CRASH_LOG = "pinball-crash.log"


def _crash_report(kind, exc, tb):
    """Write an unhandled exception to a file beside the program."""
    text = "".join(traceback.format_exception(kind, exc, tb))
    try:
        sys.stderr.write(text)
        sys.stderr.flush()
    except Exception:                   # noqa: BLE001 - no console to write to
        pass
    try:
        with open(CRASH_LOG, "a", encoding="utf-8") as fh:
            fh.write(text)
    except OSError:                     # noqa: BLE001 - a read-only folder
        pass


sys.excepthook = _crash_report


def set_title(game):
    """Name the window after the release, whatever the game's own title was."""
    try:
        props = WindowProperties()
        props.setTitle(version.TITLE)
        game.win.setTitle(props)
    except Exception:                   # noqa: BLE001 - a title is not a reason to stop
        pass


def offscreen_requested():
    """`--offscreen`, or `GAME_OFFSCREEN=1` - how the game is run where there is
    no window to open, which is how a build of it is checked.  A program started
    by double-clicking never asks for it.

    A Windows build under wine also needs Panda's own software display module:
    wine's OpenGL reports no usable pixel format, so `window-type offscreen`
    alone ends with "Could not open window." while the software module draws it.
    """
    if "--offscreen" in sys.argv or os.environ.get("GAME_OFFSCREEN") == "1":
        loadPrcFileData("", "window-type offscreen\naudio-library-name null\n")
        if sys.platform == "win32":
            loadPrcFileData("", "load-display p3tinydisplay\n")
        return True
    return False

def log_line(text):
    """A line for `GAME_LOG`, the file a release check reads back.  Nothing is
    written when no file was named, so a normal run writes nothing."""
    path = os.environ.get("GAME_LOG")
    if not path:
        return
    try:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(text + "\n")
    except OSError:                     # noqa: BLE001 - a read-only folder
        pass


def arm_self_quit(game):
    """`GAME_QUIT_AFTER=<seconds>` stops the program on its own and says into
    `GAME_LOG` how many frames it drew.  A release check runs the built program
    headless and nobody is there to press Esc, so the environment says when to
    leave; a program started by double-clicking has neither variable set."""
    secs = os.environ.get("GAME_QUIT_AFTER")
    if not secs:
        return
    import time
    start = time.time()
    limit = float(secs)
    frames = [0]

    def _check(task):
        frames[0] += 1
        if time.time() - start >= limit:
            log_line("%s: %d frames in %.1f s, %d tasks"
                     % (version.banner(), frames[0], time.time() - start,
                        len(game.taskMgr.getAllTasks())))
            game.taskMgr.stop()
            return task.done
        return task.cont

    game.taskMgr.add(_check, "release-check")


def run():
    offscreen_requested()
    import pinball_panda3d as table     # the module builds `base` while it loads
    set_title(table.base)
    arm_self_quit(table.base)
    table.base.run()


if __name__ == "__main__":
    run()
