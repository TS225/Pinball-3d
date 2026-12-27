# 3D Pinball 2.0

A pinball machine in 3D: two pairs of flippers, a plunger you pull and release, a
nudge that can tilt the machine, bumpers, rollover lanes and a picture puzzle,
with the physics written in the same file as the game.  The only thing it needs is
Panda3D - no Ursina, no Pymunk, no physics library.

V 2.0 includes some feature and performance improvements.

## Controls

| Key | What it does |
|---|---|
| Left arrow / A / Left Shift / Left Ctrl | the lower and upper left flipper |
| Right arrow / D / Right Shift / Right Ctrl | the lower and upper right flipper |
| Space, ball in the lane | hold to pull the plunger, release to fire |
| Space, ball in play | nudge the machine - too many nudges is a TILT |
| Up / Down arrow | playfield angle, 0.5 degrees at a time (4.0 to 9.0) |
| C | camera: angled, top-down, side, bar view |
| M | the music menu (the game pauses); N picks the next track |
| R | restart |
| Esc | quit, or close the menu if one is open |

The music is the six Ogg Vorbis songs in `audio/` beside the program.  `F5` in the
menu rescans the folder, so you can drop in your own `.ogg` files.

## The files

| File | What it is |
|---|---|
| `pinball_panda3d.py` | the whole game: physics, table, scoring, music |
| `run_pinball.py` | the entry point the Windows executable is compiled from |
| `game_version.py` | the version the release and the window title carry |
| `audio/` | the six songs, with their own `LICENSE.txt` |
| `UNLICENSE.txt` | the licence of the game and the songs |
| `licenses/` | the licence of the engine the release carries |

## Running it from source

```
pip install panda3d
python pinball_panda3d.py
```

Run it from this folder: the table reads `audio/` by a path beside the script.

## Running it on Windows

Unzip `Pinball-2.0-windows` anywhere, then double-click `Pinball.exe`.  Nothing is
installed and nothing else has to be present: Panda3D is compiled into the
program.  Keep the folder writable - the program writes its log, and its crash
report `pinball-crash.log`, beside itself.

## Licence

The game and the songs are public domain under the Unlicense (`UNLICENSE.txt`,
and `audio/LICENSE.txt` for the same terms on the music).  Panda3D is compiled
into the executable and keeps its own BSD-3-Clause licence, in `licenses/`.
