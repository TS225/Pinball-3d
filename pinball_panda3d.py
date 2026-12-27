"""
===============================================================================
 3D PINBALL  -  pure Panda3D edition  (the ONLY dependency is panda3d)
===============================================================================
Port of the Ursina + Pymunk version.  Ursina is replaced by plain Panda3D
(ShowBase, scene graph, OnscreenText, CardMaker, audio) and Pymunk by a small
purpose-built 2D physics engine written in this file (class World).

CONTENTS
    1.  Install, run, controls
    2.  Architecture
    3.  Coordinates, units, scene graph
    4.  The physics engine (World)
    5.  Physics model of the machine (real-world numbers)
    6.  Game rules, scoring, state machine
    7.  Frame pipeline
    8.  Music, picture puzzle, bar scenery
    9.  Function / class index
    10. Known limitations, tuning


-------------------------------------------------------------------------------
1. INSTALL, RUN, CONTROLS
-------------------------------------------------------------------------------
    pip install panda3d
    python pinball_panda3d.py

    Left arrow / A / Left Shift / Left Ctrl      left flippers  (lower + upper stage)
    Right arrow / D / Right Shift / Right Ctrl   right flippers (lower + upper stage)
    SPACE, ball waiting in the lane : hold to pull the plunger, release to fire
    SPACE, ball in play             : NUDGE the machine (too many -> TILT)
    UP / DOWN arrow                 : playfield angle +/- 0.5 deg (4.0 .. 9.0)
    C   camera (angled, top-down, side, bar view)
    M   music menu (game pauses)    N   next track
    R   restart                     ESC quit (closes the menu if open)
    Music menu: UP/DOWN, ENTER, 1-9, LEFT/RIGHT volume, S stop, F5 rescan, M/ESC.

    Music: the folder `audio` next to this script holds the playlist, and the
    build ships it with six Ogg Vorbis songs released into the public domain
    (`audio/LICENSE.txt`, the Unlicense).  OGG and WAV are decoded by Panda3D
    itself; MP3 needs the FFmpeg audio plug-in that ships with the standard
    panda3d wheels, so a file that cannot be decoded is reported in the menu
    rather than left silent.  Drop in your own .ogg files and F5 rescans.


-------------------------------------------------------------------------------
2. ARCHITECTURE
-------------------------------------------------------------------------------
    * Physics  : class World (2D): one dynamic circle (the ball), static
                 capsules/circles (walls, posts, bumpers ...), four kinematic
                 flippers.  Impulse-based contact resolution with restitution,
                 Coulomb friction and ball spin.  Time step: 12-32 sub-steps/frame.
    * Game     : plain functions + the `st` state object (scoring, tilt, puzzle).
    * Graphics : Panda3D scene graph.  Models are two procedurally generated
                 meshes (a unit cube and a unit sphere) copied and tinted with
                 setColor(); lighting is off, so colours are flat ("neon" look).
                 Static decoration is merged into a few big meshes with
                 flattenStrong() for speed; animated parts stay separate.
    * Loop     : one task (game_task) calls update(dt) every frame.
    * Input    : base.accept() events fill a set of held keys (HELD) and call
                 on_key() once per press.  Modifier prefixes ("shift-a") are
                 disabled so Shift/Ctrl can be held while pressing Space.


-------------------------------------------------------------------------------
3. COORDINATES, UNITS, SCENE GRAPH
-------------------------------------------------------------------------------
PHYSICS ("playfield") units: x to the player's right, y up the slope (away from
the player).  1 unit = 1.35 mm; the ball radius is 10 units (13.5 mm).
The main field is centred on x = CX = -17; the plunger lane is x 146..180.

PANDA3D WORLD: right-handed, x right, y away from the player, z up.  A
playfield point (px, py) at height h above the board is the table-local point
(px*S, py*S, h) with S = 0.1.  1 world unit = 13.5 mm.

To keep the construction code compact the helper ent() takes positions and
scales in the order (x, UP, FORWARD) and swaps them into Panda's (x, y, z);
a cube's length axis follows the physics angle through setH(angle).

    render
      |-- static_scene   floor planks, bar (flattened, never moves)
      |-- (animated bar parts: neon sign, lamps ...)
      `-- machine        translated when the player nudges
            |-- static_machine   legs, back box panel (flattened)
            `-- table            raised to TABLE_Y, pitched by +tilt degrees
                  |-- static_table   board, walls, rails ... (flattened)
                  `-- animated parts: LEDs, bumper caps, ball, flippers ...

The table is pitched about its X axis by +tilt (positive pitch raises +y, the
far end) exactly like a real machine; gravity in the physics is the matching
component along the slope.


-------------------------------------------------------------------------------
4. THE PHYSICS ENGINE (class World)
-------------------------------------------------------------------------------
Ball: circle, radius 10, unit mass, moment of inertia I = 2/5 m r^2 (solid
sphere), state (x, y, vx, vy, w) where w is spin about the vertical axis.

Each sub-step (World.step):
    1. v += g*dt  (g = effective gravity down the slope), x += v*dt  (semi-
       implicit Euler), spin decays by exp-like factor SPIN_DECAY.
    2. Up to 3 contact passes.  A pass tests the ball against
         * the static shapes found in the spatial hash grid around the ball
           (segments with rounded ends = capsules, and circles),
         * the four flippers (capsules whose angle changes every sub-step).
       For each overlapping shape:
         a. normal n = (ball - closest point) / distance;
         b. positional correction: move the ball out by the penetration depth;
         c. relative velocity of the ball's contact point w.r.t. the surface
            (a flipper's surface moves with omega x (point - pivot));
         d. if approaching (vn < 0): normal impulse
                jn = -(1 + e) * vn          (unit mass; e = 0 below a small
                                             speed so resting contacts do not jitter)
            and friction impulse along the tangent t = perp(n):
                jt = -vt / (1 + R^2/I), clamped to +/- mu * jn   (Coulomb)
            applied to the velocity and, through the lever arm R, to the spin;
       e and mu are the products ball x material (see MAT), exactly how Pymunk
       combined them.
Because the ball's speed is limited to 6 m/s = 4444 units/s and a sub-step is
about 1 ms, the ball moves at most 4.6 units per sub-step, less than the
smallest contact radius, so it cannot tunnel through walls.


-------------------------------------------------------------------------------
5. PHYSICS MODEL OF THE MACHINE
-------------------------------------------------------------------------------
Gravity: a rolling solid sphere accelerates down an incline at
(5/7) g sin(theta) = 0.793 m/s^2 at 6.5 deg (= 587.4 units/s^2).  Materials
(restitution, friction): steel (0.75, 0.50), wood (0.70, 0.50), rubber
(0.60, 1.60), flipper rubber (0.55, 1.40), bumper ring (0.80, 0.20); ball
(0.85, 0.50).  Rolling resistance 0.0015*g*cos(theta).  Flippers: 60 deg swing,
32 rad/s up (2.68 m/s tip speed on the lower stage), 14 rad/s down.  Spring
plunger: v_ball = 2M/(M+m) * d*sqrt(k/M), k = 250 N/m, M = 0.12 kg,
m = 0.0805 kg, d <= 70 mm (3.82 m/s at full pull; about 28 % pull just reaches
the arch).  Pop bumpers kick at 1.8 m/s, slingshots at 1.5 m/s.  Nudge: the
cabinet is a damped spring (5.5 Hz, zeta 0.22) given 0.35 m/s by a shove; the
ball feels the inertial force -a_cabinet*0.7 plus a 0.245 m/s lag kick.  The
tilt meter gains 1 per shove, decays 0.6/s; DANGER at 2.0, TILT at 3.0.


-------------------------------------------------------------------------------
6. GAME RULES, SCORING, STATE MACHINE
-------------------------------------------------------------------------------
3 balls.  Pop bumper +100 (bonus +100); sling +25 (+25); top lane +500 (all
three: bonus multiplier +1, max x5); ring entry +150; hole first visit +1000
(+500 bonus), all three holes: EXTRA BALL +5000; lit hole +250.  End-of-ball
bonus = bonus x multiplier (nothing after a TILT).  Bonus-type points also
open the puzzle tiles.
Phases (st.phase): 'plunger' (ball in lane), 'play', 'over'.  st.tilted:
flippers, kickers, scoring and nudging are off, pixel letters TILT and all
lights flash, until the next ball is launched.  A one-way gate closes the lane
exit once the ball has entered the field.


-------------------------------------------------------------------------------
7. FRAME PIPELINE  (update(dt))
-------------------------------------------------------------------------------
    1. clamp dt to 1/30; music watchdog; if the music menu is open: redraw it, stop.
    2. flipper keys -> flipper.active (not when tilted)
    3. plunger charge / release
    4. SUB sub-steps: move flippers, cabinet spring, pre_step (forces), World.step,
       post_step (game logic)
    5. tilt meter decay, cabinet displacement on the scene graph
    6. read the ball; stuck-ball rescue
    7. visuals: ball, shadow, trail, flippers, plunger, all lights, sparks
    8. HUD texts, nudge bar, TILT flashing


-------------------------------------------------------------------------------
8. MUSIC, PUZZLE, BAR
-------------------------------------------------------------------------------
Music: MusicPlayer scans ./audio, streams a track with loader.loadMusic()
(falls back to loadSfx), loops it (setLoop + a watchdog that restarts it), and
offers the menu described in section 1.
Puzzle: three 112x36 pixel pictures generated by code (no image files) are
rendered into Panda3D textures and shown on the back box under 24 cover tiles.
Every PUZ_TILE_COST (300) bonus points flip one tile; a finished picture gives
+10000 and the next picture appears after 6 s.
Bar: build_bar() creates a pub (brick wall, shelves with bottles, counter,
stools, neon BAR sign, dart board, jukebox, tables, pool table ...).  Set
BAR_SCENERY = False to skip it on slow computers.


-------------------------------------------------------------------------------
9. FUNCTION / CLASS INDEX
-------------------------------------------------------------------------------
Physics ........ Ball, Shape, Flipper, World (add_segment, add_circle,
                 add_flipper, step, _contact)
Units .......... ms_to_units, units_to_ms, accel_units
Colours ........ hsv
Geometry ....... _build_cube, _build_sphere, ent, mk, wk, soft, seg_visual
Table building . add_led, add_wall, add_post, add_arrow, make_flipper
Plunger ........ plunger_ball_speed
Effects ........ spawn_sparks
Puzzle ......... _mix, pic_sunset, pic_beer, pic_planet, make_picture_texture,
                 puzzle_set_picture, puzzle_reset, add_puzzle, puzzle_update
Bar ............ build_bar
Music .......... find_audio_dir, MusicPlayer, music_autostart, show_menu,
                 draw_menu, menu_key
UI ............. txt, ui_bar, show_msg
Game flow ...... set_gate, respawn_ball, reset_game, drain, set_camera,
                 apply_tilt, on_key
Nudge / tilt ... C, trigger_tilt, clear_tilt, machine_step, nudge
Loop ........... drive_flipper, pre_step, post_step, roll_ball, update, game_task


-------------------------------------------------------------------------------
10. KNOWN LIMITATIONS, TUNING
-------------------------------------------------------------------------------
 * The ball is a 2D disc; spin is about the vertical axis only and decays.
 * Rolling is emulated by the 5/7 gravity factor (no playfield friction model).
 * Lane tests use hard-coded numbers (x > 148, y < -150).
 * Tuning: st.tilt, FLIP_UP_SPEED/FLIP_DOWN_SPEED, BUMPER_KICK, SLING_KICK,
   PLUNGER_K/PLUNGER_M, MAT, NUDGE_*, METER_*, PUZ_TILE_COST, BAR_SCENERY.
"""
import math
import os
import random
import colorsys

from panda3d.core import loadPrcFileData

# ---- window / renderer configuration (must run before ShowBase is created) ----
loadPrcFileData('', 'window-title 3D Pinball - Panda3D')
loadPrcFileData('', 'win-size 1280 720')
loadPrcFileData('', 'sync-video 1')
loadPrcFileData('', 'framebuffer-multisample 1')
loadPrcFileData('', 'multisamples 4')
loadPrcFileData('', 'depth-bits 24')
# Test hook: PINBALL_OFFSCREEN=1 renders into an off-screen buffer with the
# software renderer and silent audio (used to test and take screenshots
# without a display).  Normal play does not set it.  PINBALL_SILENT=0 keeps the
# real audio device while still rendering off screen, which is how the music test
# can hear the playlist without a monitor.
OFFSCREEN = bool(os.environ.get('PINBALL_OFFSCREEN'))
if OFFSCREEN:
    loadPrcFileData('', 'window-type offscreen')
    loadPrcFileData('', 'load-display p3tinydisplay')
    loadPrcFileData('', 'win-size 1280 720')
    if os.environ.get('PINBALL_SILENT', '1') != '0':
        loadPrcFileData('', 'audio-library-name null')

from panda3d.core import (NodePath, GeomNode, Geom, GeomVertexFormat, GeomVertexData,
                          GeomVertexWriter, GeomTriangles, CardMaker, TextNode,
                          TransparencyAttrib, AntialiasAttrib, PNMImage, Texture,
                          SamplerState, Filename, AudioSound, ModifierButtons, Vec4,
                          ClockObject)
from direct.showbase.ShowBase import ShowBase
from direct.gui.OnscreenText import OnscreenText
from direct.gui.DirectGui import DirectButton
from direct.gui import DirectGuiGlobals as DGG

base = ShowBase()
base.disableMouse()
base.setBackgroundColor(0.02, 0.01, 0.06, 1)
base.render.setAntialias(AntialiasAttrib.MAuto)
base.camLens.setFov(72)
base.camLens.setNearFar(1.0, 700.0)
if base.buttonThrowers:
    # Do not prefix events with "shift-" / "control-": Shift and Ctrl are
    # flipper keys and are often held while Space (nudge) is pressed.
    base.buttonThrowers[0].node().setModifierButtons(ModifierButtons())

S = 0.1            # 1 physics unit = 0.1 world units
TABLE_Y = 14       # height of the table centre above the floor

# --------------------------------------------------------------------------
# Real-world constants and unit conversions
# --------------------------------------------------------------------------
G_EARTH = 9.80665                 # m/s^2
BALL_R = 10                       # physics units (ball radius)
BALL_DIAMETER_MM = 27.0           # 1-1/16 inch
BALL_MASS_KG = 0.0805
UNIT_MM = BALL_DIAMETER_MM / (2 * BALL_R)      # 1.35 mm per unit
ROLL_FACTOR = 1.0 / (1.0 + 0.4)   # solid sphere rolling: 1/(1 + I/(m r^2)) = 5/7
C_ROLL = 0.0015                   # rolling resistance coefficient


def ms_to_units(v):
    """Convert m/s (or m/s^2) to physics units/s (or units/s^2): v*1000/UNIT_MM."""
    return v * 1000.0 / UNIT_MM


def units_to_ms(u):
    """Convert physics units/s to m/s."""
    return u * UNIT_MM / 1000.0


def accel_units(tilt_deg):
    """Effective acceleration of a ROLLING ball down the playfield, units/s^2.

    (5/7) * g * sin(theta), converted to physics units (587.4 at 6.5 degrees).
    """
    return ms_to_units(G_EARTH * math.sin(math.radians(tilt_deg)) * ROLL_FACTOR)


# Material table (restitution, friction).  The ball's own values are
# multiplied in when a shape is created (Pymunk did the same product).
BALL_E = 0.85
BALL_MU = 0.50
MAT = {
    'steel':   (0.75, 0.50),    # guide rails           -> e = 0.64, mu = 0.25
    'wood':    (0.70, 0.50),    # arch / side walls     -> e = 0.60
    'rubber':  (0.60, 1.60),    # posts, slingshots     -> e = 0.51, mu = 0.80
    'flipper': (0.55, 1.40),    # flipper rubber        -> e = 0.47, mu = 0.70
    'bumper':  (0.80, 0.20),    # pop bumper ring
}

# --------------------------------------------------------------------------
# PHYSICS ENGINE
# --------------------------------------------------------------------------
BALL_INERTIA = 0.4 * BALL_R * BALL_R      # unit mass solid sphere: I = 2/5 m r^2
SPIN_DECAY = 1.5                          # 1/s, friction with the playfield
REST_THRESHOLD = 25.0                     # units/s: below this closing speed e = 0
CELL = 64.0                               # spatial hash cell size (units)
GRID_MARGIN = 16.0                        # extra reach of each shape's grid box


class Ball:
    """State of the single ball: position (x, y), velocity (vx, vy), spin w.

    All in physics units / seconds; unit mass.  `w` is the angular velocity
    about the vertical axis (friction at walls changes it).
    """
    __slots__ = ('x', 'y', 'vx', 'vy', 'w')

    def __init__(self):
        self.x = self.y = self.vx = self.vy = self.w = 0.0


class Shape:
    """A static collider: a capsule (segment a-b with radius r) or a circle.

    Attributes: ax, ay, bx, by (end points; for a circle ax, ay is the centre),
    r (radius, including the rounded ends), e / mu (restitution and friction
    already multiplied with the ball's), active (False = ignored, used for the
    gate), circle (True for a circle).
    """
    __slots__ = ('ax', 'ay', 'bx', 'by', 'r', 'e', 'mu', 'active', 'circle')

    def __init__(self, ax, ay, bx, by, r, e, mu, circle):
        self.ax, self.ay, self.bx, self.by = ax, ay, bx, by
        self.r, self.e, self.mu = r, e, mu
        self.active = True
        self.circle = circle


class Flipper:
    """A kinematic flipper: a capsule that rotates about a pivot.

    px, py   : pivot position.            length, radius : blade geometry.
    dirx     : +1 blade points along +x at angle 0 (left flipper), -1 (right).
    rest, up : idle / raised angle in radians.   angle : current angle.
    w        : current angular velocity (rad/s), used as surface velocity.
    active   : True while the player holds the key.   e, mu : contact values.
    side     : 'L' or 'R'.   pivot : the Panda3D node that shows it.
    """

    def __init__(self, px, py, length, radius, side, rest_deg, up_deg):
        self.px, self.py = px, py
        self.length, self.radius = length, radius
        self.side = side
        self.dirx = 1 if side == 'L' else -1
        self.rest = math.radians(rest_deg)
        self.up = math.radians(up_deg)
        self.angle = self.rest
        self.w = 0.0
        self.active = False
        e, mu = MAT['flipper']
        self.e, self.mu = e * BALL_E, mu * BALL_MU
        self.pivot = None

    def tip(self):
        """Tip position (end of the blade centre line) at the current angle."""
        return (self.px + self.dirx * self.length * math.cos(self.angle),
                self.py + self.dirx * self.length * math.sin(self.angle))


class World:
    """The 2D physics world: one ball, static shapes and flippers.

    gravity : acceleration down the slope in units/s^2 (positive number).
    Static shapes are kept in a spatial hash grid (CELL x CELL) so a sub-step
    only tests the few shapes near the ball.
    """

    def __init__(self):
        self.ball = Ball()
        self.gravity = 0.0
        self.shapes = []
        self.grid = {}
        self.flippers = []

    def _register(self, s):
        """Insert a shape into every grid cell its (expanded) bounding box touches."""
        reach = s.r + BALL_R + GRID_MARGIN
        x0, x1 = min(s.ax, s.bx) - reach, max(s.ax, s.bx) + reach
        y0, y1 = min(s.ay, s.by) - reach, max(s.ay, s.by) + reach
        for cx in range(int(x0 // CELL), int(x1 // CELL) + 1):
            for cy in range(int(y0 // CELL), int(y1 // CELL) + 1):
                self.grid.setdefault((cx, cy), []).append(s)
        self.shapes.append(s)

    def add_segment(self, a, b, r, mat):
        """Add a static capsule from a to b (radius r) of material `mat`; returns the Shape."""
        e, mu = MAT[mat]
        s = Shape(a[0], a[1], b[0], b[1], r, e * BALL_E, mu * BALL_MU, False)
        self._register(s)
        return s

    def add_circle(self, c, r, mat):
        """Add a static circle (centre c, radius r) of material `mat`; returns the Shape."""
        e, mu = MAT[mat]
        s = Shape(c[0], c[1], c[0], c[1], r, e * BALL_E, mu * BALL_MU, True)
        self._register(s)
        return s

    def add_flipper(self, f):
        """Register a Flipper (tested every sub-step)."""
        self.flippers.append(f)

    def _contact(self, cx, cy, rr, e, mu, pvx=0.0, pvy=0.0, sw=0.0):
        """Resolve the ball against one contact candidate; returns True on overlap.

        (cx, cy) is the closest point of the other body's core (segment/centre),
        rr its radius, e / mu the combined restitution / friction.  For a moving
        surface, (pvx, pvy) is the rotation pivot and sw its angular velocity.
        See module docstring section 4 for the maths.
        """
        b = self.ball
        dx = b.x - cx
        dy = b.y - cy
        lim = BALL_R + rr
        d2 = dx * dx + dy * dy
        if d2 >= lim * lim:
            return False
        d = math.sqrt(d2)
        if d < 1e-9:
            nx, ny = 0.0, 1.0
        else:
            nx, ny = dx / d, dy / d
        pen = lim - d
        b.x += nx * pen                                   # positional correction
        b.y += ny * pen
        if sw != 0.0:                                     # surface velocity of a rotating flipper
            qx = b.x - nx * BALL_R - pvx
            qy = b.y - ny * BALL_R - pvy
            svx, svy = -sw * qy, sw * qx
        else:
            svx = svy = 0.0
        rx, ry = -nx * BALL_R, -ny * BALL_R               # centre -> contact point
        cvx = b.vx - b.w * ry - svx                       # contact point velocity (relative)
        cvy = b.vy + b.w * rx - svy
        vn = cvx * nx + cvy * ny
        if vn >= 0.0:
            return True
        if -vn < REST_THRESHOLD:
            e = 0.0
        jn = -(1.0 + e) * vn
        tx, ty = -ny, nx
        vt = cvx * tx + cvy * ty
        jt = -vt / (1.0 + BALL_R * BALL_R / BALL_INERTIA)
        lim_t = mu * jn
        if jt > lim_t:
            jt = lim_t
        elif jt < -lim_t:
            jt = -lim_t
        b.vx += jn * nx + jt * tx
        b.vy += jn * ny + jt * ty
        b.w += (rx * (jt * ty) - ry * (jt * tx)) / BALL_INERTIA
        return True

    def step(self, sd):
        """Advance the ball by one sub-step of sd seconds and resolve contacts."""
        b = self.ball
        b.vy -= self.gravity * sd
        b.x += b.vx * sd
        b.y += b.vy * sd
        b.w *= max(0.0, 1.0 - SPIN_DECAY * sd)
        for _ in range(3):
            hit = False
            for s in self.grid.get((int(b.x // CELL), int(b.y // CELL)), ()):
                if not s.active:
                    continue
                if s.circle:
                    cx, cy = s.ax, s.ay
                else:
                    abx, aby = s.bx - s.ax, s.by - s.ay
                    l2 = abx * abx + aby * aby
                    t = ((b.x - s.ax) * abx + (b.y - s.ay) * aby) / l2 if l2 > 0 else 0.0
                    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
                    cx, cy = s.ax + abx * t, s.ay + aby * t
                if self._contact(cx, cy, s.r, s.e, s.mu):
                    hit = True
            for f in self.flippers:
                reach = f.length + f.radius + BALL_R + 8
                if (b.x - f.px) ** 2 + (b.y - f.py) ** 2 > reach * reach:
                    continue
                tx_, ty_ = f.tip()
                abx, aby = tx_ - f.px, ty_ - f.py
                l2 = abx * abx + aby * aby
                t = ((b.x - f.px) * abx + (b.y - f.py) * aby) / l2 if l2 > 0 else 0.0
                t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
                if self._contact(f.px + abx * t, f.py + aby * t, f.radius, f.e, f.mu, f.px, f.py, f.w):
                    hit = True
            if not hit:
                break


world = World()
ball = world.ball


# --------------------------------------------------------------------------
# Colours and procedural models
# --------------------------------------------------------------------------
def hsv(h, s, v, a=1.0):
    """Colour from hue (degrees), saturation, value (0..1) and alpha -> Vec4 RGBA."""
    r, g, b = colorsys.hsv_to_rgb((h % 360.0) / 360.0, max(0.0, min(1.0, s)), max(0.0, min(1.0, v)))
    return Vec4(r, g, b, a)


WHITE = Vec4(1, 1, 1, 1)
BLACK = Vec4(0, 0, 0, 1)
RED = Vec4(1, 0.1, 0.1, 1)
YELLOW = Vec4(1, 0.95, 0.2, 1)
LIME = Vec4(0.3, 1, 0.3, 1)
CYAN = Vec4(0.2, 0.9, 1, 1)
ORANGE = Vec4(1, 0.6, 0.1, 1)
MAGENTA = Vec4(1, 0.2, 0.9, 1)
LIGHT_GRAY = Vec4(0.75, 0.75, 0.75, 1)


def _build_cube():
    """Create the unit cube model (edge 1, centred at the origin) as a NodePath.

    8 shared corner vertices, 12 triangles.  Face winding is not important: the
    whole scene is rendered two-sided.
    """
    vdata = GeomVertexData('cube', GeomVertexFormat.getV3(), Geom.UHStatic)
    vdata.setNumRows(8)
    vw = GeomVertexWriter(vdata, 'vertex')
    for ix in (-0.5, 0.5):
        for iy in (-0.5, 0.5):
            for iz in (-0.5, 0.5):
                vw.addData3(ix, iy, iz)
    prim = GeomTriangles(Geom.UHStatic)
    for a, b, c, d in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        prim.addVertices(a, b, c)
        prim.addVertices(a, c, d)
    geom = Geom(vdata)
    geom.addPrimitive(prim)
    node = GeomNode('cube')
    node.addGeom(geom)
    return NodePath(node)


def _build_sphere(rings=8, segs=14):
    """Create the unit-diameter UV sphere model (radius 0.5) as a NodePath.

    rings x segs quads split into triangles; low-poly on purpose (hundreds are drawn).
    """
    vdata = GeomVertexData('sphere', GeomVertexFormat.getV3(), Geom.UHStatic)
    vdata.setNumRows((rings + 1) * (segs + 1))
    vw = GeomVertexWriter(vdata, 'vertex')
    for i in range(rings + 1):
        phi = math.pi * i / rings
        for j in range(segs + 1):
            th = 2 * math.pi * j / segs
            vw.addData3(0.5 * math.sin(phi) * math.cos(th), 0.5 * math.sin(phi) * math.sin(th), 0.5 * math.cos(phi))
    prim = GeomTriangles(Geom.UHStatic)
    for i in range(rings):
        for j in range(segs):
            a = i * (segs + 1) + j
            b = a + 1
            c = a + segs + 1
            d = c + 1
            prim.addVertices(a, c, b)
            prim.addVertices(b, c, d)
    geom = Geom(vdata)
    geom.addPrimitive(prim)
    node = GeomNode('sphere')
    node.addGeom(geom)
    return NodePath(node)


_cm = CardMaker('unitcard')
_cm.setFrame(-0.5, 0.5, -0.5, 0.5)
_MODELS = {'cube': _build_cube(), 'sphere': _build_sphere(), 'card': NodePath(_cm.generate())}

# --------------------------------------------------------------------------
# Scene graph roots
# --------------------------------------------------------------------------
render = base.render
static_scene = render.attachNewNode('static_scene')        # floor, bar: never moves
machine = render.attachNewNode('machine')                  # moves when nudged
static_machine = machine.attachNewNode('static_machine')   # legs, back box panel
table = machine.attachNewNode('table')                     # the tilted playfield frame
table.setPos(0, 0, TABLE_Y)
static_table = table.attachNewNode('static_table')         # board, walls, rails


def soft(np):
    """Enable alpha blending on a node (and stop it writing depth).  Returns the node."""
    np.setTransparency(TransparencyAttrib.M_alpha)
    np.setDepthWrite(False)
    return np


def ent(model, parent, pos=(0, 0, 0), scale=(1, 1, 1), color=WHITE, ang=0.0, alpha=False):
    """Create a model instance.  THE basic scene-building helper.

    Parameters:
        model  : 'cube', 'sphere' or 'card' (unit quad facing the camera).
        parent : NodePath to attach to.
        pos    : (x, UP, FORWARD) position; swapped into Panda's (x, y, z).
        scale  : (x, UP, FORWARD) size, likewise swapped.  A number = uniform.
        color  : Vec4 (flat colour; lighting is off).
        ang    : heading in degrees about the vertical axis, counter-clockwise
                 seen from above = the physics angle convention.
        alpha  : True for translucent colours (see soft()).
    Returns the NodePath.
    """
    np = _MODELS[model].copyTo(parent)
    np.setPos(pos[0], pos[2], pos[1])
    if isinstance(scale, (int, float)):
        scale = (scale, scale, scale)
    np.setScale(scale[0], scale[2], scale[1])
    if ang:
        np.setH(ang)
    np.setColor(color)
    if alpha:
        soft(np)
    return np


def mk(model, static=False, parent=None, **kw):
    """Playfield entity: child of `table` (or of the flattened `static_table` if static)."""
    return ent(model, parent if parent is not None else (static_table if static else table), **kw)


def wk(model, static=False, parent=None, **kw):
    """Cabinet-side entity: child of `machine` (or `static_machine` if static)."""
    return ent(model, parent if parent is not None else (static_machine if static else machine), **kw)


def seg_visual(a, b, thickness, height, col, y0=0.0, extra=0.0, static=False):
    """Draw a box lying along the playfield segment a -> b.  Returns the node.

    thickness in physics units, height / y0 in world units, `extra` lengthens the
    box (physics units) so neighbouring pieces overlap.  Centre = midpoint;
    heading = atan2(dy, dx) in degrees.
    """
    ax, ay = a
    bx, by = b
    length = math.hypot(bx - ax, by - ay) + extra
    ang = math.degrees(math.atan2(by - ay, bx - ax))
    return mk('cube', static=static, pos=((ax + bx) / 2 * S, y0 + height / 2, (ay + by) / 2 * S),
              scale=(length * S, height, thickness * S), color=col, ang=ang)


def dist_pt_seg(p, a, b):
    """Shortest distance from point p to the line SEGMENT a-b (physics units)."""
    px, py = p
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


# --------------------------------------------------------------------------
# State
# --------------------------------------------------------------------------
class State:
    """Plain attribute container for all mutable game state (one instance, `st`)."""
    pass


st = State()
st.tilt = 6.5              # playfield angle in degrees
st.t = 0.0                 # game clock (s)
st.score = 0
st.balls = 3
st.phase = 'plunger'       # 'plunger' | 'play' | 'over'
st.charge = 0.0            # plunger pull fraction
st.space_prev = False
st.gate_on = False
st.hole_filled = [False, False, False]
st.lane_lit = [False, False, False]
st.mult = 1
st.bonus = 0
st.captured = None         # hole index holding the ball
st.capture_timer = 0.0
st.hole_cool = 0.0
st.ring_inside = False
st.ring_flash = 0.0
st.stuck_t = 0.0
st.msg_t = 0.0
st.cam_mode = 0
st.hist = []
st.speed_ms = 0.0
st.hud_t = 0.0
st.m_s = 0.0               # cabinet displacement (m)
st.m_v = 0.0               # cabinet velocity (m/s)
st.m_acc = 0.0             # cabinet acceleration (m/s^2)
st.m_dir = (0.0, 1.0)      # shove direction (playfield coordinates)
st.meter = 0.0             # tilt meter
st.tilted = False
st.menu_open = False
st.puz_idx = 0
st.puz_pts = 0
st.puz_open = 0
st.puz_order = []
st.puz_done_t = 0.0
st.puz_flash = 0.0


def apply_tilt():
    """Apply st.tilt to the 3D table (positive pitch raises the far end) and to gravity."""
    table.setP(st.tilt)
    world.gravity = accel_units(st.tilt)


apply_tilt()

# --------------------------------------------------------------------------
# Palette and registries of animated lights
# --------------------------------------------------------------------------
WALL_BODY = hsv(238, 0.75, 0.40)
WOOD = hsv(18, 0.62, 0.40)
WOOD_TOP = hsv(32, 0.50, 0.78)
CHROME = hsv(210, 0.12, 0.85)
CX = -17           # centre line of the main field

leds = []          # (node, kind, phase)  kind 'cycle' | 'chase'
neon = []          # (node, phase) rail caps, signs, strips
inserts = []
stars = []
arrows = []
warm = []          # candles / lamp bulbs


def add_led(x, y, h=0.45, size=0.5, kind='cycle', phase=0.0):
    """Create a glowing bulb (small sphere) at playfield (x, y), height h; register it."""
    e = mk('sphere', pos=(x * S, h, y * S), scale=size)
    leds.append((e, kind, phase))
    return e


def add_wall(a, b, r=4, mat='steel', height=2.2, led_step=70):
    """Static wall: physics capsule + dark body + animated neon cap + LED bulbs.

    LED bulbs sit on top every `led_step` units (0 = none) with random phases.
    Returns the physics Shape.
    """
    seg = world.add_segment(a, b, r, mat)
    seg_visual(a, b, r * 2, height, WALL_BODY, extra=r, static=True)
    cap = seg_visual(a, b, r * 2 + 1.5, 0.4, WHITE, y0=height, extra=r + 1)
    neon.append((cap, (a[0] + a[1]) * 0.35))
    if led_step:
        length = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(length // led_step))
        for k in range(n):
            t = (k + 0.5) / n
            add_led(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t,
                    h=height + 0.65, size=0.4, phase=random.uniform(0, 360))
    return seg


def add_post(x, y, r=5, hue=215):
    """Rubber post: static circle collider + two-sphere visual."""
    world.add_circle((x, y), r, 'rubber')
    mk('sphere', static=True, color=hsv(hue, 0.8, 0.45), scale=(r * 2.4 * S, 1.6, r * 2.4 * S), pos=(x * S, 0.5, y * S))
    mk('sphere', static=True, color=hsv(hue, 0.4, 1), scale=(r * 1.3 * S, 0.4, r * 1.3 * S), pos=(x * S, 1.3, y * S))


# --------------------------------------------------------------------------
# Floor, cabinet
# --------------------------------------------------------------------------
# Wooden pub floor: dark slab + 49 planks (private Random(7): same every run).
ent('cube', static_scene, pos=(0, -0.5, 0), scale=(400, 1, 400), color=hsv(20, 0.6, 0.07))
_rng = random.Random(7)
for _i in range(-24, 25):
    ent('cube', static_scene, pos=(_i * 4, 0.03, 0), scale=(3.9, 0.06, 400),
        color=hsv(18 + _rng.uniform(-4, 6), 0.65, 0.17 + _rng.uniform(0, 0.07)))
wk('cube', static=True, color=hsv(255, 0.8, 0.02), scale=(44, 0.04, 78), pos=(0, 0.06, 1))   # soft shadow

for _lx in (-18.6, 18.6):                                      # chrome legs with feet
    wk('cube', static=True, color=CHROME, scale=(1.5, 8.8, 1.5), pos=(_lx, 4.4, -33.5))
    wk('cube', static=True, color=CHROME, scale=(1.5, 17.0, 1.5), pos=(_lx, 8.5, 35.5))
    wk('cube', static=True, color=hsv(20, 0.8, 0.9), scale=(2.2, 0.5, 2.2), pos=(_lx, 0.25, -33.5))
    wk('cube', static=True, color=hsv(20, 0.8, 0.9), scale=(2.2, 0.5, 2.2), pos=(_lx, 0.25, 35.5))

# Cabinet body and front apron (children of the tilted table).
mk('cube', static=True, color=WOOD, scale=(39.6, 4, 73), pos=(0, -3, 1))
mk('cube', static=True, color=hsv(18, 0.6, 0.30), scale=(39.6, 0.3, 73), pos=(0, -5.2, 1))
mk('cube', static=True, color=WOOD, scale=(40.6, 5.5, 1.6), pos=(0, 0.6, -37.2))
mk('cube', static=True, color=WOOD_TOP, scale=(40.6, 0.3, 1.6), pos=(0, 3.5, -37.2))
mk('cube', static=True, color=hsv(250, 0.7, 0.12), scale=(14, 3.4, 0.3), pos=(0, 0.4, -38.1))   # coin door
for _sx in (-4, 4):
    neon.append((mk('cube', color=WHITE, scale=(1.4, 0.4, 0.2), pos=(_sx, 1.2, -38.3)), _sx * 40))
mk('cube', static=True, color=CHROME, scale=(7, 0.8, 0.8), pos=(0, 3.1, -38.0))                  # lock-down bar
for _sx in (-1, 1):                                                                                # underglow
    neon.append((mk('cube', color=WHITE, scale=(0.35, 0.35, 72), pos=(_sx * 20.1, -5.0, 1)), _sx * 90))
neon.append((mk('cube', color=WHITE, scale=(40, 0.35, 0.35), pos=(0, -5.0, -37.5)), 45))
btn_l = mk('sphere', color=RED, scale=(1.5, 1.0, 1.5), pos=(-20.5, 1.6, -28))                      # cabinet buttons
btn_r = mk('sphere', color=RED, scale=(1.5, 1.0, 1.5), pos=(20.5, 1.6, -28))

# Board + side rails
mk('cube', static=True, color=hsv(258, 0.6, 0.20), scale=(36.8, 1, 70), pos=(0, -0.5, 1))
mk('cube', static=True, color=hsv(262, 0.55, 0.27), scale=(35.6, 0.2, 68), pos=(0, 0.0, 1))
for _xx in (-19.4, 19.4):
    mk('cube', static=True, color=WOOD, scale=(1.8, 3.4, 70), pos=(_xx, 1.2, 1))
    mk('cube', static=True, color=WOOD_TOP, scale=(1.2, 0.3, 70), pos=(_xx, 3.0, 1))
mk('cube', static=True, color=WOOD, scale=(40.6, 3.4, 1.8), pos=(0, 1.2, 36.6))

# ---- playfield artwork: starburst, discs, flowing inserts, stars ----
for _i in range(12):
    _a = _i * 30
    _L = 150
    mk('cube', static=True, color=hsv(_i * 30, 0.7, 0.30), scale=(_L * S, 0.03, 5 * S),
       pos=((CX + _L / 2 * math.cos(math.radians(_a))) * S, 0.025, (-40 + _L / 2 * math.sin(math.radians(_a))) * S), ang=_a)
for _sc, _hue, _val, _yy in [(30, 285, 0.30, 0.03), (22, 215, 0.34, 0.04), (14, 330, 0.40, 0.05), (6, 50, 0.55, 0.06)]:
    mk('sphere', static=True, color=hsv(_hue, 0.75, _val), scale=(_sc, 0.03, _sc), pos=(CX * S, _yy, -4))
for _i in range(14):
    _a = math.radians(_i * 360 / 14)
    inserts.append((mk('sphere', scale=(1.3, 0.05, 1.3), pos=((CX + 70 * math.cos(_a)) * S, 0.09, (-40 + 62 * math.sin(_a)) * S)), _i / 14.0))
for (_sx, _sy) in [(-120, 0), (86, 0), (-17, 20), (-120, 110), (86, 110)]:
    stars.append(([mk('cube', scale=(3.2, 0.05, 0.5), pos=(_sx * S, 0.1, _sy * S), ang=_k * 45) for _k in range(4)], _sx))

# --------------------------------------------------------------------------
# Back box: panel, neon frame, equalizer strip
# --------------------------------------------------------------------------
wk('cube', static=True, color=hsv(250, 0.7, 0.09), scale=(40, 15, 1.2), pos=(0, 25.0, 39.6))
for (_sx, _sy, _sz, _px, _py) in [(40, 0.4, 0.4, 0, 32.4), (40, 0.4, 0.4, 0, 17.6),
                                  (0.4, 15, 0.4, -20, 25.0), (0.4, 15, 0.4, 20, 25.0)]:
    neon.append((wk('cube', color=WHITE, scale=(_sx, _sy, _sz), pos=(_px, _py, 38.9)), _px * 3 + _py * 9))
eq_bars = [(wk('cube', color=WHITE, scale=(1.5, 1, 0.3), pos=((_i - 8) * 2.2, 18.6, 38.9)), _i) for _i in range(17)]

# --------------------------------------------------------------------------
# Picture puzzle
# --------------------------------------------------------------------------
PUZ_COLS, PUZ_ROWS = 8, 3
PUZ_W, PUZ_H = 32.0, 10.2
PUZ_CX, PUZ_CY = 0.0, 25.7
PUZ_TILE_COST = 300
PUZ_PIC_W, PUZ_PIC_H = 112, 36
TILE_W = PUZ_W / PUZ_COLS
TILE_H = PUZ_H / PUZ_ROWS

puz_frame = [wk('cube', color=WHITE, scale=(sx, sy, 0.4), pos=(px, py, 38.7)) for (sx, sy, px, py) in
             [(PUZ_W + 0.9, 0.35, 0.0, PUZ_CY + PUZ_H / 2 + 0.3), (PUZ_W + 0.9, 0.35, 0.0, PUZ_CY - PUZ_H / 2 - 0.3),
              (0.35, PUZ_H + 0.9, -PUZ_W / 2 - 0.3, PUZ_CY), (0.35, PUZ_H + 0.9, PUZ_W / 2 + 0.3, PUZ_CY)]]


def _mix(a, b, t):
    """Linear blend of two RGB tuples (0..1); t clamped to 0..1."""
    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


_SKYLINE = [(2, 6, 9), (9, 5, 13), (15, 7, 7), (23, 6, 11), (30, 5, 6),
            (78, 6, 8), (85, 7, 12), (93, 5, 7), (99, 7, 14), (107, 5, 9)]


def pic_sunset(x, y):
    """Picture 1 "NEON SUNSET": RGB (0..1) of pixel (x, y), y = 0 on top.

    Purple-to-pink sky with stars, a striped sun (radius 15 at (56, 18)), a
    skyline with lit windows, and below the horizon (row 22) a violet floor with
    pink horizontal and cyan radial grid lines.
    """
    hy = 22
    if y < hy:
        c = _mix((0.04, 0.0, 0.22), (1.0, 0.30, 0.55), (y / hy) ** 1.4)
        if y < 13 and (x * 7 + y * 13) % 37 == 0:
            c = (1.0, 1.0, 1.0)
        dx, dy = x - 56, y - 18
        if dx * dx + dy * dy < 225 and not (y > 14 and y % 3 == 0):
            c = _mix((1.0, 0.95, 0.25), (1.0, 0.15, 0.55), (y - 3) / 18.0)
        for (bx0, bw, bh) in _SKYLINE:
            if bx0 <= x < bx0 + bw and y >= hy - bh:
                lit = (x - bx0) % 2 == 1 and (y + x) % 3 == 0
                c = (1.0, 0.8, 0.3) if lit else (0.03, 0.0, 0.12)
        return c
    c = _mix((0.30, 0.0, 0.45), (0.06, 0.0, 0.15), (y - hy) / (PUZ_PIC_H - hy))
    if (y - hy) in (1, 3, 6, 10, 13):
        c = (1.0, 0.2, 0.8)
    u = (x - 56) / (y - hy + 1.0)
    if abs(u - round(u / 2.5) * 2.5) < 0.22:
        c = (0.2, 0.9, 1.0)
    return c


def pic_beer(x, y):
    """Picture 2 "A COLD ONE": RGB of pixel (x, y).

    Brick wall with two lamp glows, a wooden bar top from row 32, and a pint
    glass at x = 56 (trapezoid, amber beer with bubbles, scalloped foam, pale
    glass edges, handle on the right).
    """
    row = y // 3
    off = 4 if row % 2 else 0
    if y % 3 == 0 or (x + off) % 8 == 0:
        c = (0.15, 0.06, 0.05)
    else:
        c = (0.36 + 0.04 * ((x // 8 + row) % 3), 0.12, 0.08)
    for lx in (14, 98):
        d2 = (x - lx) ** 2 + (y - 6) ** 2
        if d2 < 90:
            c = _mix(c, (1.0, 0.8, 0.4), 1.0 - d2 / 90.0)
    if y >= 32:
        c = (0.30 + 0.05 * (y % 2), 0.16, 0.07)
        if y == 32:
            c = (0.75, 0.48, 0.2)
        return c
    if 5 <= y <= 31:
        hw = 12.0 - 4.0 * (y - 5) / 26.0
        dx = x - 56
        if abs(dx) <= hw:
            if y <= 10:
                top = 5 + (1 if x % 4 < 2 else 0)
                if y >= top:
                    c = (0.98, 0.96, 0.88)
            else:
                c = _mix((1.0, 0.78, 0.15), (0.75, 0.40, 0.04), (y - 10) / 21.0)
                if (x * 5 + y * 11) % 19 == 0:
                    c = (1.0, 0.95, 0.6)
            if abs(dx) >= hw - 1.0:
                c = _mix(c, (0.8, 0.95, 1.0), 0.6)
        d = ((x - 70) / 5.0) ** 2 + ((y - 18) / 7.0) ** 2
        if 0.5 < d < 1.0 and x > 56 + hw:
            c = (0.8, 0.95, 1.0)
    return c


def pic_planet(x, y):
    """Picture 3 "CHROME PLANET": RGB of pixel (x, y).

    Space gradient with stars, a ringed banded planet at (80, 18), a chrome ball
    at (26, 20) with highlight and reflection, and a dotted trajectory.
    """
    c = _mix((0.0, 0.0, 0.08), (0.12, 0.03, 0.25), y / PUZ_PIC_H)
    if (x * 11 + y * 17) % 43 == 0:
        c = (1.0, 1.0, 1.0)
    elif (x * 5 + y * 3) % 61 == 0:
        c = (0.6, 0.6, 0.9)
    dx, dy = x - 80, y - 18
    d = math.hypot(dx, dy)
    ring = 0.62 < (dx / 27.0) ** 2 + (dy / 7.0) ** 2 < 1.0
    if ring and dy < 0:
        c = (0.85, 0.7, 0.5)
    if d < 13:
        band = int((y + x * 0.15) / 3) % 3
        base_c = ((1.0, 0.55, 0.15), (0.85, 0.3, 0.1), (1.0, 0.75, 0.4))[band]
        shade = max(0.35, min(1.0, 0.75 - (dx + dy) / 26.0))
        c = (base_c[0] * shade, base_c[1] * shade, base_c[2] * shade)
    if ring and dy >= 0:
        c = (0.95, 0.8, 0.55)
    bx, by = x - 26, y - 20
    bd = math.hypot(bx, by)
    if bd < 10:
        c = _mix((0.2, 0.25, 0.4), (0.9, 0.95, 1.0), 1.0 - bd / 10.0)
        if math.hypot(bx + 3, by + 4) < 2.5:
            c = (1.0, 1.0, 1.0)
        if 1 < by < 2:
            c = (0.55, 0.7, 0.95)
    for k in range(10):
        if (x, y) == (40 + k * 3, 12 + int((k - 5) ** 2 * 0.4)):
            c = (0.7, 0.9, 1.0)
    return c


PUZ_PICTURES = [('NEON SUNSET', pic_sunset), ('A COLD ONE', pic_beer), ('CHROME PLANET', pic_planet)]


def make_picture_texture(fn):
    """Render a picture function into a Panda3D Texture (or None on failure).

    fn(x, y) -> (r, g, b) is evaluated for 112 x 36 pixels into a PNMImage
    (row 0 = top, which Panda maps upright); magnification is nearest-neighbour
    so the pixels stay crisp.
    """
    try:
        img = PNMImage(PUZ_PIC_W, PUZ_PIC_H)
        for yy in range(PUZ_PIC_H):
            for xx in range(PUZ_PIC_W):
                r, g, b = fn(xx, yy)
                img.setXel(xx, yy, r, g, b)
        tex = Texture()
        tex.load(img)
        tex.setMagfilter(SamplerState.FT_nearest)
        tex.setMinfilter(SamplerState.FT_linear)
        return tex
    except Exception:
        return None


puz_picture = wk('card', color=WHITE, scale=(PUZ_W, PUZ_H, 1), pos=(PUZ_CX, PUZ_CY, 38.9))
puz_textures = [make_picture_texture(fn) for (_t, fn) in PUZ_PICTURES]
puz_tiles = []
for _r in range(PUZ_ROWS):
    for _c in range(PUZ_COLS):
        _x0 = PUZ_CX - PUZ_W / 2 + TILE_W * (_c + 0.5)
        _y0 = PUZ_CY + PUZ_H / 2 - TILE_H * (_r + 0.5)
        _cover = wk('card', color=hsv(252, 0.55, 0.20), scale=(TILE_W * 0.96, TILE_H * 0.94, 1), pos=(_x0, _y0, 38.8))
        ent('card', _cover, pos=(0, 0, -0.01), scale=(0.84, 0.8, 1), color=hsv(258, 0.5, 0.32))
        ent('sphere', _cover, pos=(0, 0, -0.03), scale=(0.22, 0.28, 0.02), color=hsv(48, 0.8, 0.9))
        puz_tiles.append(dict(cover=_cover, state=0, t=0.0, col=_c, row=_r))


def puzzle_set_picture():
    """Show picture st.puz_idx: apply its texture, or a solid colour if it is missing."""
    tex = puz_textures[st.puz_idx]
    if tex is not None:
        puz_picture.setTexture(tex, 1)
        puz_picture.setColor(WHITE)
    else:
        puz_picture.setTextureOff(1)
        puz_picture.setColor(hsv((st.puz_idx * 110 + 20) % 360, 0.6, 0.7))


def puzzle_reset(idx=0):
    """Cover the puzzle again with picture `idx` (mod 3): counters, shuffled order, covers back."""
    st.puz_idx = idx % len(PUZ_PICTURES)
    st.puz_pts = 0
    st.puz_open = 0
    st.puz_done_t = 0.0
    st.puz_flash = 0.0
    order = list(range(len(puz_tiles)))
    random.shuffle(order)
    st.puz_order = order
    for tl in puz_tiles:
        tl['state'] = 0
        tl['t'] = 0.0
        tl['cover'].show()
        tl['cover'].setSx(TILE_W * 0.96)
        tl['cover'].setColor(hsv(252, 0.55, 0.20))
    puzzle_set_picture()


def add_puzzle(n):
    """Collect n bonus points; every PUZ_TILE_COST opens the next tile.

    When the last tile opens: +10000 score, 6 s display, frame flash, message.
    """
    st.puz_pts += n
    while (st.puz_pts >= PUZ_TILE_COST and st.puz_open < len(puz_tiles) and st.puz_done_t <= 0):
        st.puz_pts -= PUZ_TILE_COST
        tl = puz_tiles[st.puz_order[st.puz_open]]
        tl['state'] = 1
        tl['t'] = 0.0
        st.puz_open += 1
        if st.puz_open >= len(puz_tiles):
            st.score += 10000
            st.puz_done_t = 6.0
            st.puz_flash = 6.0
            show_msg(f'PICTURE COMPLETE: {PUZ_PICTURES[st.puz_idx][0]}  +10000', 3.0, hsv(55, 0.9, 1))


def puzzle_update(dt):
    """Per-frame puzzle animation: flip-open tiles (0.45 s), timers, next picture."""
    for tl in puz_tiles:
        if tl['state'] == 1:
            tl['t'] += dt
            p = min(1.0, tl['t'] / 0.45)
            cv = tl['cover']
            cv.setSx(TILE_W * 0.96 * max(0.001, 1.0 - p))
            cv.setColor(hsv(50, 0.15, 1.0) if p < 0.5 else hsv(48, 0.8, 1.0 - p))
            if p >= 1.0:
                cv.hide()
                tl['state'] = 2
    if st.puz_flash > 0:
        st.puz_flash -= dt
    if st.puz_done_t > 0:
        st.puz_done_t -= dt
        if st.puz_done_t <= 0:
            puzzle_reset(st.puz_idx + 1)


# --------------------------------------------------------------------------
# Bar scenery
# --------------------------------------------------------------------------
BAR_SCENERY = True       # False = skip the pub on slow computers


def build_bar():
    """Build the pub around and behind the machine.

    Static pieces go to `static_scene` (flattened); neon pieces join `neon`, candles
    and lamp bulbs `warm`.  Local helpers box()/orb() take (x, y0 or y, z) in
    (x, UP, DEPTH) order.  The back wall is at depth 86.  Contents: brick walls,
    wainscot, mirror, 3 shelves with 12 bottles each, bar counter with taps,
    pints and cash register, 5 stools, neon BAR sign, dart board, posters, clock,
    3 pendant lamps, jukebox, 2 rugs, 4 round tables with stools, pool table.
    """
    rng = random.Random(11)
    WZ = 86.0
    brick = hsv(8, 0.55, 0.26)
    mortar = hsv(8, 0.45, 0.14)
    darkwood = hsv(18, 0.6, 0.20)
    wood = hsv(24, 0.55, 0.38)

    def box(x, y0, z, sx, sy, sz, col, dyn=False):
        return ent('cube', render if dyn else static_scene, pos=(x, y0 + sy / 2, z), scale=(sx, sy, sz), color=col)

    def orb(x, y, z, sx, sy, sz, col, dyn=False):
        return ent('sphere', render if dyn else static_scene, pos=(x, y, z), scale=(sx, sy, sz), color=col)

    # walls
    box(0, 0, WZ, 320, 46, 1.5, brick)
    box(-110, 0, 30, 1.5, 46, 120, brick)
    box(110, 0, 30, 1.5, 46, 120, brick)
    for k in range(17):
        box(0, 1.2 + k * 2.4, WZ - 0.8, 320, 0.12, 0.08, mortar)
    box(0, 0, WZ - 0.9, 320, 6.5, 0.4, darkwood)
    box(0, 6.5, WZ - 0.95, 320, 0.4, 0.6, wood)
    # mirror + shelves + bottles
    box(0, 8.5, WZ - 0.85, 58, 14, 0.15, hsv(200, 0.25, 0.40))
    hues = (0, 25, 50, 120, 150, 200, 280, 330)
    for row in range(3):
        y = 8.9 + row * 4.5
        box(0, y - 0.5, WZ - 2.2, 58, 0.5, 2.4, wood)
        neon.append((box(0, y - 0.65, WZ - 1.1, 58, 0.15, 0.2, WHITE, True), row * 70))
        for k in range(12):
            h = rng.choice(hues)
            x = -26.4 + k * 4.8
            box(x, y, WZ - 2.2, 1.3, 2.6, 1.3, hsv(h, 0.75, 0.6))
            box(x, y + 2.6, WZ - 2.2, 0.5, 1.5, 0.5, hsv(h, 0.6, 0.72))
    # counter
    box(0, 0, 76, 66, 8, 5.5, hsv(18, 0.6, 0.22))
    for k in range(-30, 31, 6):
        box(k, 0.8, 73.1, 5.4, 6.4, 0.2, hsv(18, 0.6, 0.28))
    box(0, 8, 76, 68, 0.8, 7, hsv(28, 0.5, 0.45))
    box(0, 1.4, 72.6, 64, 0.35, 0.35, CHROME)
    neon.append((box(0, 0.3, 73.0, 64, 0.2, 0.15, WHITE, True), 200))
    for k, x in enumerate((-9, -3, 3, 9)):
        box(x, 8.8, 77.2, 0.5, 2.2, 0.5, CHROME)
        orb(x, 11.4, 77.2, 0.7, 1.1, 0.7, hsv((k * 90 + 20) % 360, 0.7, 0.8))
        box(x, 9.6, 76.6, 0.3, 0.3, 1.0, CHROME)
    for (x, z) in ((-20, 75.5), (15, 76.5), (24, 75.0), (-28, 76.2)):
        box(x, 8.8, z, 1.3, 2.0, 1.3, hsv(38, 0.9, 0.75))
        box(x, 10.8, z, 1.4, 0.5, 1.4, hsv(48, 0.1, 0.97))
    box(30, 8.8, 77, 3.2, 2.0, 2.4, hsv(220, 0.15, 0.3))
    neon.append((box(30, 10.2, 75.8, 2.0, 0.9, 0.1, WHITE, True), 120))
    # stools
    for x in (-24, -12, 0, 12, 24):
        orb(x, 0.15, 69, 2.6, 0.15, 2.6, CHROME)
        box(x, 0.2, 69, 0.5, 5.0, 0.5, CHROME)
        orb(x, 2.4, 69, 2.0, 0.12, 2.0, CHROME)
        orb(x, 5.9, 69, 2.8, 1.0, 2.8, hsv(355, 0.8, 0.55))
    # neon BAR sign
    font = {'B': ['110', '101', '110', '101', '110'], 'A': ['010', '101', '111', '101', '101'],
            'R': ['110', '101', '110', '101', '101']}
    box(-60, 9.4, WZ - 0.9, 27, 13, 0.3, hsv(250, 0.6, 0.08))
    for li, ch in enumerate('BAR'):
        for r, bits in enumerate(font[ch]):
            for c, bit in enumerate(bits):
                if bit == '1':
                    neon.append((box(-71 + (li * 4 + c) * 2.2, 10 + (4 - r) * 2.2, WZ - 1.1, 2.0, 2.0, 0.4, WHITE, True), li * 90 + r * 20))
    # dart board, posters, clock
    box(58, 8.5, WZ - 0.9, 13, 11, 0.3, hsv(30, 0.4, 0.22))
    for i, (d, col) in enumerate([(10.6, hsv(0, 0, 0.05)), (9.2, hsv(0, 0.8, 0.6)), (7.8, hsv(45, 0.3, 0.9)),
                                  (6.4, hsv(130, 0.7, 0.45)), (5.0, hsv(45, 0.3, 0.9)), (2.2, hsv(0, 0.8, 0.6)),
                                  (1.0, hsv(130, 0.7, 0.45))]):
        orb(58, 14, WZ - 1.0 - 0.1 * i, d, d, 0.12, col)
    for (x, hue) in ((40, 200), (76, 30)):
        box(x, 9, WZ - 0.9, 8, 10, 0.3, hsv(30, 0.5, 0.2))
        box(x, 9.6, WZ - 1.0, 6.6, 8.8, 0.1, hsv(hue, 0.6, 0.5))
        orb(x, 13.5, WZ - 1.1, 2.6, 2.6, 0.1, hsv(hue + 40, 0.8, 1))
        box(x, 10.5, WZ - 1.1, 6.6, 1.0, 0.1, hsv(hue + 80, 0.7, 0.8))
    orb(58, 22.5, WZ - 0.9, 5.0, 5.0, 0.2, hsv(30, 0.5, 0.25))
    orb(58, 22.5, WZ - 1.0, 4.2, 4.2, 0.2, hsv(48, 0.1, 0.95))
    box(58, 22.5, WZ - 1.2, 0.2, 1.7, 0.05, BLACK)
    box(58, 22.4, WZ - 1.2, 1.2, 0.2, 0.05, BLACK)
    # pendant lamps
    for x in (-20, 0, 20):
        box(x, 19.5, 78, 0.1, 8, 0.1, hsv(0, 0, 0.1))
        orb(x, 19.3, 78, 4.2, 1.8, 4.2, hsv(150, 0.6, 0.30))
        warm.append((orb(x, 18.2, 78, 1.3, 1.3, 1.3, WHITE, True), x))
    # jukebox
    box(-42, 0, 82, 8, 13, 4.4, hsv(12, 0.8, 0.45))
    orb(-42, 13, 82, 8, 5, 4.4, hsv(12, 0.8, 0.45))
    neon.append((box(-42, 3.5, 79.7, 5.6, 7.5, 0.2, WHITE, True), 300))
    box(-42, 9.0, 79.6, 4, 2.5, 0.2, hsv(0, 0, 0.1))
    box(-42, 1, 79.6, 7, 0.4, 0.2, CHROME)
    for sx in (-45.6, -38.4):
        neon.append((box(sx, 1, 79.7, 0.3, 11, 0.2, WHITE, True), 330 + sx))
    # rugs + tables
    box(-50, 0.03, 24, 22, 0.04, 40, hsv(355, 0.7, 0.22))
    box(52, 0.03, 24, 22, 0.04, 40, hsv(220, 0.6, 0.22))

    def round_table(x, z):
        orb(x, 7.6, z, 7.5, 0.5, 7.5, wood)
        box(x, 0.3, z, 0.7, 7.2, 0.7, hsv(220, 0.2, 0.25))
        orb(x, 0.25, z, 3.6, 0.25, 3.6, hsv(220, 0.2, 0.2))
        warm.append((orb(x, 8.2, z, 0.5, 0.7, 0.5, WHITE, True), x))
        for sx in (-5.5, 5.5):
            box(x + sx, 0.2, z, 0.5, 4.6, 0.5, CHROME)
            orb(x + sx, 5.0, z, 2.6, 0.9, 2.6, hsv(355, 0.7, 0.45))

    for (x, z) in ((-44, 10), (-56, 38), (46, 12), (58, 36)):
        round_table(x, z)
    # pool table
    px, pz = 70.0, 60.0
    box(px, 5.2, pz, 20, 2.0, 36, darkwood)
    box(px, 7.2, pz, 17, 0.3, 33, hsv(140, 0.7, 0.35))
    for (cx_, cz_, sx, sz) in ((0, 17.4, 20, 1.4), (0, -17.4, 20, 1.4), (9.4, 0, 1.4, 36), (-9.4, 0, 1.4, 36)):
        box(px + cx_, 7.2, pz + cz_, sx, 0.7, sz, wood)
    for (ox, oz) in ((-8, -16), (8, -16), (-8.4, 0), (8.4, 0), (-8, 16), (8, 16)):
        orb(px + ox, 7.55, pz + oz, 2.0, 0.1, 2.0, BLACK)
    n = 0
    for rr in range(4):
        for k in range(rr + 1):
            orb(px + (k - rr / 2.0) * 1.0, 8.0, pz + 8 + rr * 0.9, 0.9, 0.9, 0.9, hsv((n * 47) % 360, 0.8, 0.9))
            n += 1
    orb(px, 8.0, pz - 8, 0.9, 0.9, 0.9, hsv(0, 0, 0.97))
    for (lx_, lz_) in ((-8, -15), (8, -15), (-8, 15), (8, 15)):
        box(px + lx_, 0, pz + lz_, 1.4, 5.2, 1.4, wood)
    box(px, 21, pz, 14, 0.6, 3, hsv(150, 0.6, 0.30))
    warm.append((box(px, 20.5, pz, 13, 0.15, 2.5, WHITE, True), 77))
    for sx in (-5, 5):
        box(px + sx, 21.6, pz, 0.1, 6, 0.1, hsv(0, 0, 0.1))


if BAR_SCENERY:
    build_bar()


# --------------------------------------------------------------------------
# Extra playfield details: rivets, chevron arrows, glass reflections
# --------------------------------------------------------------------------
for _xx in (-19.4, 19.4):
    for _zz in range(-33, 35, 6):
        mk('sphere', static=True, color=CHROME, scale=0.38, pos=(_xx, 3.2, _zz))


def add_arrow(x, y, ang_deg, phase, size=3.0):
    """Chevron light: two flat bars at +/-38 degrees behind the tip (x, y), pointing at ang_deg."""
    parts = []
    for side in (-1, 1):
        a_deg = ang_deg + 180 + side * 38
        a = math.radians(a_deg)
        parts.append(mk('cube', scale=(size, 0.05, 0.55),
                        pos=((x * S) + math.cos(a) * size / 2, 0.1, (y * S) + math.sin(a) * size / 2), ang=a_deg))
    arrows.append((parts, phase))


for _k, _xx in enumerate((CX - 45, CX, CX + 45)):
    add_arrow(_xx, 262, 90, _k * 0.12)
for _k, _t in enumerate((0.28, 0.5, 0.72)):
    _gx = -180 + 76 * _t
    _gy = -174 - 40 * _t + 24
    add_arrow(_gx, _gy, -28, _k * 0.12)
    add_arrow(-34 - _gx, _gy, 208, _k * 0.12)

mk('cube', color=hsv(200, 0.1, 1, 0.045), scale=(7, 0.01, 70), pos=(-6, 3.6, 1), ang=25, alpha=True)
mk('cube', color=hsv(200, 0.1, 1, 0.03), scale=(3, 0.01, 70), pos=(8, 3.65, 1), ang=25, alpha=True)

# --------------------------------------------------------------------------
# Walls (physics + visuals)
# --------------------------------------------------------------------------
add_wall((-180, -174), (-180, 170), mat='wood')       # left wall
add_wall((180, -300), (180, 170), mat='wood')         # plunger-lane outer wall
add_wall((146, -300), (146, 150), mat='wood')         # lane inner wall: stops at y=150 -> wide exit
add_wall((146, -300), (180, -300), mat='wood', led_step=0)   # lane floor

ARCH_N = 32                                           # top arch r=180 centred (0, 170)
arch = [(180 * math.cos(math.radians(180 * i / ARCH_N)),
         170 + 180 * math.sin(math.radians(180 * i / ARCH_N))) for i in range(ARCH_N + 1)]
for _i in range(ARCH_N):
    add_wall(arch[_i], arch[_i + 1], mat='wood', led_step=90)

add_wall((-180, -174), (-104, -214))                  # lower guides (atan(40/76) = 27.8 deg)
add_wall((146, -174), (70, -214))
add_wall((-180, 78), (-138, 38), led_step=30)         # upper-stage ledges
add_wall((146, 78), (104, 38), led_step=30)

# One-way gate (inactive until the ball is in the field)
gate = world.add_segment((146, 150), (146, 280), 3, 'wood')
gate.active = False
gate_vis = seg_visual((146, 150), (146, 280), 6, 2.2, hsv(355, 0.9, 0.95))
gate_vis.hide()

for _i, _y in enumerate(range(-250, 140, 45)):        # plunger-lane chase lights
    add_led(163, _y, h=0.3, size=0.6, kind='chase', phase=_i / 9.0)
for _i, _x in enumerate(range(-150, 145, 26)):        # drain row
    add_led(_x, -300, h=0.3, size=0.5, kind='cycle', phase=_i * 25)
for (_px, _py, _hue) in [(-150, -30, 215), (116, -30, 215), (-165, 118, 330), (131, 118, 190)]:
    add_post(_px, _py, 5, _hue)

# Top rollover lanes
LANES = [(CX - 45, 300), (CX, 300), (CX + 45, 300)]
for _dx in (-67.5, -22.5, 22.5, 67.5):
    add_wall((CX + _dx, 283), (CX + _dx, 313), r=3, mat='steel', height=1.8, led_step=0)
    add_led(CX + _dx, 313, h=2.4, size=0.5, kind='cycle', phase=_dx * 3)
lane_vis = [mk('sphere', scale=(2.6, 0.08, 2.6), pos=(_lx * S, 0.08, _ly * S)) for (_lx, _ly) in LANES]

# --------------------------------------------------------------------------
# Ball visuals
# --------------------------------------------------------------------------
visual_ball = mk('sphere', color=hsv(212, 0.10, 0.92), scale=BALL_R * 2 * S)
roll_vecs = []
roll_dots = []
_n3 = math.sqrt(3)
for _sx in (-1, 1):
    for _sy in (-1, 1):
        for _sz in (-1, 1):
            roll_vecs.append([_sx / _n3, _sy / _n3, _sz / _n3])        # (x, UP, FORWARD) order
for _i, _v in enumerate(roll_vecs):
    roll_dots.append(ent('sphere', visual_ball, scale=0.17, color=hsv(215 if _i % 2 else 350, 0.7, 0.45),
                         pos=(_v[0] * 0.5, _v[1] * 0.5, _v[2] * 0.5)))
ent('sphere', visual_ball, color=WHITE, scale=0.22, pos=(-0.18, 0.40, -0.18))     # specular highlight
ball_shadow = mk('sphere', color=hsv(260, 0.8, 0.05, 0.42), scale=(2.2, 0.02, 2.2), pos=(0, 0.12, 0), alpha=True)
ball_shadow2 = mk('sphere', color=hsv(260, 0.8, 0.05, 0.16), scale=(3.0, 0.02, 3.0), pos=(0, 0.11, 0), alpha=True)
TRAIL_N = 12
trail = [mk('sphere', color=hsv(210, 0.35, 0.9, 0.1), scale=(0.5, 0.03, 0.5), alpha=True) for _ in range(TRAIL_N)]

plunger_cap = mk('cube', color=CHROME, scale=(2.4, 0.9, 0.7), pos=(163 * S, 0.5, -29.9))
plunger_rod = mk('cube', color=hsv(0, 0, 0.5), scale=(0.9, 0.7, 5), pos=(163 * S, 0.5, -32.5))
plunger_knob = mk('sphere', color=hsv(0, 0.85, 0.85), scale=(1.8, 1.8, 1.8), pos=(163 * S, 0.6, -35.5))

PLUNGER_K = 250.0           # N/m
PLUNGER_M = 0.120           # kg
PULL_MAX_M = 0.070          # m


def plunger_ball_speed(frac):
    """Ball launch speed (m/s) for a plunger pulled back by `frac` (0..1).

    d = frac*70 mm; v_p = d*sqrt(k/M) (spring energy 1/2 k d^2); elastic hit on a
    ball at rest: v = 2M/(M+m) * v_p.  Full pull 3.82 m/s; 0.28 gives 1.07 m/s
    (just reaches the arch).
    """
    d = frac * PULL_MAX_M
    vp = d * math.sqrt(PLUNGER_K / PLUNGER_M)
    return 2 * PLUNGER_M / (PLUNGER_M + BALL_MASS_KG) * vp


# Sparks (particle pool of 48 hidden spheres)
sparks = []
for _ in range(48):
    _e = mk('sphere', scale=0.3, color=WHITE)
    _e.hide()
    sparks.append(dict(e=_e, vx=0.0, vf=0.0, vu=0.0, life=0.0, mx=0.5))


def spawn_sparks(x, y, hue, n=9):
    """Emit up to n free sparks at playfield (x, y): random 0.35-0.75 s life, velocities
    +/-10 sideways and 4-11 up (world units/s), hue +/-35 degrees."""
    k = 0
    for s in sparks:
        if s['life'] <= 0:
            s['life'] = s['mx'] = random.uniform(0.35, 0.75)
            s['vx'], s['vf'], s['vu'] = random.uniform(-10, 10), random.uniform(-10, 10), random.uniform(4, 11)
            s['e'].setPos(x * S, y * S, 1.3)
            s['e'].setColor(hsv(hue + random.uniform(-35, 35), 0.8, 1))
            s['e'].show()
            k += 1
            if k >= n:
                break


# --------------------------------------------------------------------------
# Pop bumpers & slingshots
# --------------------------------------------------------------------------
BUMPER_KICK = ms_to_units(1.8)
SLING_KICK = ms_to_units(1.5)
bumpers = []
for (_bx, _by, _hue) in [(-77, 140, 330), (43, 140, 190), (-17, 200, 50), (-17, 85, 120)]:
    world.add_circle((_bx, _by), 20, 'bumper')
    mk('sphere', static=True, color=hsv(_hue, 0.7, 0.18), scale=(5.8, 0.2, 5.8), pos=(_bx * S, 0.12, _by * S))
    _skirt = mk('sphere', color=hsv(_hue, 0.8, 0.55), scale=(4.9, 1.0, 4.9), pos=(_bx * S, 0.4, _by * S))
    _cap = mk('sphere', color=hsv(_hue, 0.9, 0.95), scale=(3.8, 2.4, 3.8), pos=(_bx * S, 1.0, _by * S))
    mk('sphere', static=True, color=WHITE, scale=(0.9, 0.5, 0.9), pos=((_bx - 6) * S, 2.0, (_by - 6) * S))
    _leds = [mk('sphere', scale=0.42, pos=((_bx + 26 * math.cos(math.radians(k * 30))) * S, 0.5,
                                           (_by + 26 * math.sin(math.radians(k * 30))) * S)) for k in range(12)]
    bumpers.append(dict(x=_bx, y=_by, r=20, hue=_hue, cap=_cap, skirt=_skirt, leds=_leds, flash=0.0, cool=0.0))

slings = []
for (_a, _b, _front) in [((-140, -105), (-118, -160), (0.93, 0.37)), ((106, -105), (84, -160), (-0.93, 0.37))]:
    world.add_segment(_a, _b, 5, 'rubber')
    seg_visual(_a, _b, 10, 1.8, hsv(18, 0.9, 0.55), extra=5, static=True)
    _cap_v = seg_visual(_a, _b, 7, 0.4, hsv(40, 0.9, 1), y0=1.8, extra=5)
    slings.append(dict(a=_a, b=_b, front=_front, vis=_cap_v, flash=0.0, cool=0.0))

# --------------------------------------------------------------------------
# Flippers
# --------------------------------------------------------------------------
FLIP_UP_SPEED = 32.0        # rad/s (solenoid)
FLIP_DOWN_SPEED = 14.0      # rad/s (return spring)
flippers = world.flippers


def make_flipper(px, py, length, radius, side, rest_deg, up_deg, hue):
    """Create a flipper: physics object (registered in the world) + 3D model.

    The model is a pivot node at (px, py) with children: body box, lit top strip,
    round tip, tip highlight and pivot bolt; update() sets pivot heading =
    degrees(angle).  Left flippers (side 'L') extend to +x at angle 0, right
    flippers to -x.  Lower stage: hue 10; upper stage: hue 195.
    """
    f = Flipper(px, py, length, radius, side, rest_deg, up_deg)
    world.add_flipper(f)
    pivot = table.attachNewNode('flipper')
    pivot.setPos(px * S, py * S, 1.0)
    f.pivot = pivot
    dirx = f.dirx
    mid = dirx * length / 2 * S
    ent('cube', pivot, color=hsv(hue, 0.85, 0.65), scale=(length * S, 1.3, radius * 2 * S), pos=(mid, 0, 0))
    ent('cube', pivot, color=hsv(hue, 0.5, 1), scale=(length * S, 0.2, radius * 1.0 * S), pos=(mid, 0.7, 0))
    ent('sphere', pivot, color=hsv(hue, 0.85, 0.65), scale=(radius * 2 * S, 1.3, radius * 2 * S), pos=(dirx * length * S, 0, 0))
    ent('sphere', pivot, color=hsv(hue, 0.5, 1), scale=(radius * 1.0 * S, 0.3, radius * 1.0 * S), pos=(dirx * length * S, 0.7, 0))
    ent('sphere', pivot, color=hsv(0, 0, 0.95), scale=(radius * 1.3 * S, 0.5, radius * 1.3 * S), pos=(0, 0.75, 0))
    pivot.setH(math.degrees(f.angle))
    return f


make_flipper(CX - 78, -225, 62, 9, 'L', -28, 32, 10)    # lower stage
make_flipper(CX + 78, -225, 62, 9, 'R', 28, -32, 10)
make_flipper(CX - 113, 30, 50, 7, 'L', -28, 32, 195)    # upper stage
make_flipper(CX + 113, 30, 50, 7, 'R', 28, -32, 195)

# --------------------------------------------------------------------------
# Orbit ring + bonus holes (upper-left corner)
# --------------------------------------------------------------------------
RING_C = (-112, 226)
RING_R = 46
GAP_CENTER = -25
GAP_HALF = 70
RING_N = 32
ring_vis = []
for _i in range(RING_N):
    _a0 = _i * 360 / RING_N
    _a1 = (_i + 1) * 360 / RING_N
    _mid = (_a0 + _a1) / 2
    if abs(((_mid - GAP_CENTER + 180) % 360) - 180) <= GAP_HALF:
        continue
    _p0 = (RING_C[0] + RING_R * math.cos(math.radians(_a0)), RING_C[1] + RING_R * math.sin(math.radians(_a0)))
    _p1 = (RING_C[0] + RING_R * math.cos(math.radians(_a1)), RING_C[1] + RING_R * math.sin(math.radians(_a1)))
    world.add_segment(_p0, _p1, 2.5, 'steel')
    seg_visual(_p0, _p1, 5, 1.4, hsv(270, 0.8, 0.35), extra=2, static=True)
    ring_vis.append(seg_visual(_p0, _p1, 6, 0.4, WHITE, y0=1.4, extra=2))
for _ang in (GAP_CENTER - GAP_HALF, GAP_CENTER + GAP_HALF):
    _px = RING_C[0] + RING_R * math.cos(math.radians(_ang))
    _py = RING_C[1] + RING_R * math.sin(math.radians(_ang))
    world.add_circle((_px, _py), 4, 'rubber')
    mk('sphere', static=True, color=hsv(50, 0.9, 1), scale=1.1, pos=(_px * S, 1.0, _py * S))
mk('sphere', static=True, color=hsv(270, 0.75, 0.30), scale=(RING_R * 2 * S, 0.03, RING_R * 2 * S), pos=(RING_C[0] * S, 0.05, RING_C[1] * S))
mk('sphere', static=True, color=hsv(300, 0.8, 0.40), scale=(RING_R * 1.3 * S, 0.03, RING_R * 1.3 * S), pos=(RING_C[0] * S, 0.06, RING_C[1] * S))

holes = []
for _ang in (135, 15, 250):
    _hx = RING_C[0] + 24 * math.cos(math.radians(_ang))
    _hy = RING_C[1] + 24 * math.sin(math.radians(_ang))
    _glow = mk('sphere', color=hsv(300, 0.9, 0.5), scale=(4.2, 0.05, 4.2), pos=(_hx * S, 0.08, _hy * S))
    _rim = mk('sphere', color=hsv(300, 0.9, 0.9), scale=(3.0, 0.08, 3.0), pos=(_hx * S, 0.1, _hy * S))
    mk('sphere', static=True, color=BLACK, scale=(2.1, 0.1, 2.1), pos=(_hx * S, 0.14, _hy * S))
    holes.append(dict(x=_hx, y=_hy, rim=_rim, glow=_glow))

# TILT lettering (pixel font) on the board, hidden until a tilt
TILT_FONT = {'T': ['111', '010', '010', '010', '010'], 'I': ['111', '010', '010', '010', '111'],
             'L': ['100', '100', '100', '100', '111']}
tilt_px = []
PIX = 9
_word = 'TILT'
_x0 = CX - (len(_word) * 4 - 1) * PIX / 2 + PIX / 2
for _li, _ch in enumerate(_word):
    for _r, _row in enumerate(TILT_FONT[_ch]):
        for _c, _bit in enumerate(_row):
            if _bit == '1':
                _e = mk('cube', color=WHITE, scale=(PIX * S * 0.9, 0.15, PIX * S * 0.9),
                        pos=((_x0 + (_li * 4 + _c) * PIX) * S, 0.16, (10 + (2 - _r) * PIX) * S))
                _e.hide()
                tilt_px.append((_e, _li * 40 + _r * 25 + _c * 15))

# Merge all static geometry into a few big meshes (big speed-up).
for _n in (static_table, static_machine, static_scene):
    _n.flattenStrong()
render.setTwoSided(True)
render.setLightOff()

# --------------------------------------------------------------------------
# UI
# --------------------------------------------------------------------------
def txt(text, parent, pos, scale, fg=WHITE, align=TextNode.ALeft):
    """Create an OnscreenText with a black shadow that can be changed later."""
    return OnscreenText(text=text, parent=parent, pos=pos, scale=scale, fg=fg, align=align,
                        shadow=(0, 0, 0, 1), mayChange=True)


def ui_bar(anchor, x, y, w=0.05, h=0.5):
    """Vertical bar made of two cards (dark background, coloured fill); returns the fill node.

    The fill is scaled in z (its origin is the bottom) with setSz(fraction).
    """
    cm = CardMaker('bar')
    cm.setFrame(0, w, 0, h)
    bg = anchor.attachNewNode(cm.generate())
    bg.setPos(x, 0, y)
    bg.setColor(0.2, 0.2, 0.2, 1)
    cm2 = CardMaker('fill')
    cm2.setFrame(0.005, w - 0.005, 0.005, h - 0.005)
    fill = anchor.attachNewNode(cm2.generate())
    fill.setPos(x, 0, y)
    fill.setSz(0.001)
    return fill


txt('P I N B A L L', base.a2dTopCenter, (0, -0.11), 0.09, hsv(300, 0.8, 1), TextNode.ACenter)
score_text = txt('', base.a2dTopLeft, (0.05, -0.1), 0.08)
phys_text = txt('', base.a2dTopLeft, (0.05, -0.17), 0.04, CYAN)
info_text = txt('', base.a2dTopRight, (-0.05, -0.1), 0.055, YELLOW, TextNode.ARight)
msg_text = txt('', base.aspect2d, (0, 0.5), 0.11, ORANGE, TextNode.ACenter)
txt('Arrows/A/D/Shift/Ctrl flippers  SPACE plunger / NUDGE  UP/DOWN table angle  C camera  M music  R restart',
    base.a2dBottomLeft, (0.05, 0.05), 0.04, LIGHT_GRAY)
music_text = txt('', base.a2dBottomRight, (-0.05, 0.1), 0.042, hsv(180, 0.5, 1), TextNode.ARight)
bar_fill = ui_bar(base.a2dRightCenter, -0.14, -0.45)
meter_fill = ui_bar(base.a2dLeftCenter, 0.09, -0.45)


def leave():
    """Go back to Drive's pub menu with the score kept.

    Drive runs the game in its own process and puts `drive_exit` on `base`; run
    straight from this file there is no hook, so the window just shuts.
    """
    hook = getattr(base, "drive_exit", None)
    if callable(hook):
        hook()
    else:
        base.userExit()


# The way back to Drive. DirectGui compares the pointer with render2d, where the
# pointer only spans -1..1, so this sits inside that reach rather than out past the
# edge of the window: a plate the player can see but never click is not an exit.
exit_control = DirectButton(parent=base.a2dTopRight, text='Exit to Drive',
                            text_scale=0.045, pos=(-0.45, 0, -0.24),
                            frameSize=(-0.28, 0.28, -0.035, 0.07),
                            frameColor=(0.35, 0.1, 0.1, 1),
                            text_fg=(1, 1, 1, 1), command=leave, relief=DGG.FLAT)
txt('NUDGE', base.a2dLeftCenter, (0.115, -0.5), 0.035, LIGHT_GRAY, TextNode.ACenter)
_last = {'score': None, 'info': None, 'phys': None, 'music': None}


def show_msg(text, dur=2.0, col=ORANGE):
    """Show a big centred message for `dur` seconds (999 = until replaced)."""
    msg_text.setText(text)
    msg_text.setFg(col)
    st.msg_t = dur


# --------------------------------------------------------------------------
# Music
# --------------------------------------------------------------------------
def find_audio_dir():
    """Locate the audio folder: <script folder>/audio, else <cwd>/audio, else the first path (created later)."""
    here = os.environ.get("DRIVE_GAME_DIR") or os.path.dirname(os.path.abspath(__file__))
    for base_dir in (here, os.getcwd()):
        p = os.path.join(base_dir, 'audio')
        if os.path.isdir(p):
            return p
    return os.path.join(here, 'audio')


class MusicPlayer:
    """Looping music player for the audio folder (Panda3D audio only).

    tracks : [(display name, path)] sorted; index : loaded track (-1 none);
    cursor : menu highlight; volume 0..1 (0.6); sound : Panda AudioSound;
    playing : should be playing (looping); error : last failure text.
    """
    EXTS = ('.mp3', '.ogg', '.wav')

    def __init__(self, folder):
        self.folder = folder
        self.tracks = []
        self.index = -1
        self.cursor = 0
        self.volume = 0.6
        self.sound = None
        self.playing = False
        self.error = ''
        self._acc = 0.0
        self.scan()

    def scan(self):
        """(Re)read the folder (created if missing); keep following the playing track; clamp the cursor."""
        current = self.tracks[self.index][1] if 0 <= self.index < len(self.tracks) else None
        try:
            os.makedirs(self.folder, exist_ok=True)
            names = sorted((f for f in os.listdir(self.folder) if f.lower().endswith(self.EXTS)), key=str.lower)
        except OSError as exc:
            names = []
            self.error = f'audio folder unavailable: {exc}'
        self.tracks = [(os.path.splitext(f)[0], os.path.join(self.folder, f)) for f in names]
        paths = [p for _n, p in self.tracks]
        if current in paths:
            self.index = paths.index(current)
        else:
            if self.playing:
                self.stop()
            self.index = -1
        self.cursor = max(0, min(self.cursor, len(self.tracks) - 1))

    def play(self, i):
        """Load track i and loop it.  Streams with loadMusic; if that gives a
        zero-length sound, retries with loadSfx.  Returns True on success;
        otherwise sets `error` (e.g. missing MP3 codec)."""
        if not 0 <= i < len(self.tracks):
            return False
        self.stop()
        name, path = self.tracks[i]
        self.index = i
        self.cursor = i
        self.error = ''
        errors = []
        fn = Filename.fromOsSpecific(path)
        for loader_fn in (base.loader.loadMusic, base.loader.loadSfx):
            try:
                snd = loader_fn(fn)
                if snd is not None and snd.length() > 0.5:
                    snd.setLoop(True)
                    snd.setVolume(self.volume)
                    snd.play()
                    self.sound = snd
                    self.playing = True
                    return True
                errors.append('could not decode it')
            except Exception as exc:
                errors.append(str(exc))
        self.error = f'Cannot play {name[:30]} ({errors[0][:60]}). MP3 needs the FFmpeg plug-in; try .ogg or .wav'
        return False

    def stop(self):
        """Stop playback (index is kept so the menu still shows the last track)."""
        if self.sound is not None:
            try:
                self.sound.stop()
            except Exception:
                pass
        self.sound = None
        self.playing = False

    def set_volume(self, v):
        """Set the volume (clamped to 0..1, 2 decimals)."""
        self.volume = round(max(0.0, min(1.0, v)), 2)
        if self.sound is not None:
            try:
                self.sound.setVolume(self.volume)
            except Exception:
                pass

    def next(self):
        """Play the next track (wraps; track 0 if none was loaded)."""
        if not self.tracks:
            return False
        return self.play((self.index + 1) % len(self.tracks))

    def tick(self, dt):
        """Looping watchdog: every 0.5 s restart a track that should play but stopped."""
        self._acc += dt
        if self._acc < 0.5:
            return
        self._acc = 0.0
        if self.playing and self.sound is not None:
            try:
                if self.sound.status() != AudioSound.PLAYING:
                    self.sound.play()
            except Exception:
                pass

    def hud_text(self):
        """One-line description for the bottom-right HUD."""
        if self.playing and 0 <= self.index < len(self.tracks):
            return f'MUSIC: {self.tracks[self.index][0][:40]}   (M menu, N next)'
        if not self.tracks:
            return 'MUSIC: put .ogg files in the audio folder   (M menu)'
        return 'MUSIC: stopped   (M menu)'


music = MusicPlayer(find_audio_dir())

# Music menu overlay: panel + texts, drawn in the 'gui-popup' bin (on top of everything).
MENU_LINES = 10
menu_root = base.aspect2d.attachNewNode('menu')
menu_root.setBin('gui-popup', 0)
_cmm = CardMaker('menu_panel')
_cmm.setFrame(-1.15, 1.15, -0.8, 0.8)
menu_panel = menu_root.attachNewNode(_cmm.generate())
menu_panel.setColor(0.02, 0.0, 0.08, 0.94)
menu_panel.setTransparency(TransparencyAttrib.M_alpha)
menu_title = txt('MUSIC MENU', menu_root, (0, 0.66), 0.1, hsv(300, 0.8, 1), TextNode.ACenter)
menu_lines = [txt('', menu_root, (-1.0, 0.5 - i * 0.09), 0.058) for i in range(MENU_LINES)]
menu_status = txt('', menu_root, (0, -0.58), 0.045, YELLOW, TextNode.ACenter)
menu_help = txt('UP/DOWN select  ENTER play  1-9 quick play  LEFT/RIGHT volume  S stop  F5 rescan  M/ESC close',
                menu_root, (0, -0.7), 0.04, LIGHT_GRAY, TextNode.ACenter)
menu_root.hide()
_menu_cache = {}


def music_autostart():
    """Start the first track of the audio folder (if any)."""
    if music.tracks:
        music.play(0)


def show_menu(on):
    """Open / close the music menu (opening rescans the folder and selects the playing track)."""
    st.menu_open = on
    if on:
        music.scan()
        if music.index >= 0:
            music.cursor = music.index
        _menu_cache.clear()
        menu_root.show()
        draw_menu()
    else:
        menu_root.hide()


def draw_menu():
    """Refresh the menu texts (only those that changed): '>' cursor, [PLAYING], volume, errors."""
    n = len(music.tracks)
    top = 0 if n <= MENU_LINES else max(0, min(music.cursor - MENU_LINES // 2, n - MENU_LINES))
    texts, cols = [], []
    for k in range(MENU_LINES):
        i = top + k
        if i < n:
            playing = (i == music.index and music.playing)
            texts.append(f"{'>' if i == music.cursor else ' '} {i + 1:2d}. {music.tracks[i][0][:44]}{'  [PLAYING]' if playing else ''}")
            cols.append(YELLOW if i == music.cursor else (LIME if playing else LIGHT_GRAY))
        else:
            texts.append('')
            cols.append(LIGHT_GRAY)
    if n == 0:
        texts[0] = 'No tracks found. Put .ogg files in the folder:'
        texts[1] = music.folder[-60:]
        cols[0] = cols[1] = ORANGE
    status = f'Volume {int(music.volume * 100)}%   Tracks {n}   {music.error}'[:110]
    for k, line in enumerate(menu_lines):
        key = (texts[k], tuple(cols[k]))
        if _menu_cache.get(k) != key:
            line.setText(texts[k])
            line.setFg(cols[k])
            _menu_cache[k] = key
    if _menu_cache.get('status') != status:
        menu_status.setText(status)
        _menu_cache['status'] = status


def menu_key(key):
    """Handle a key while the menu is open: m/escape close, arrows move/volume,
    enter plays, 1-9 quick play, s stop, f5 rescan."""
    n = len(music.tracks)
    if key in ('m', 'escape'):
        show_menu(False)
        return
    if key == 'arrow_up' and n:
        music.cursor = (music.cursor - 1) % n
    elif key == 'arrow_down' and n:
        music.cursor = (music.cursor + 1) % n
    elif key == 'enter' and n:
        music.play(music.cursor)
    elif key == 'arrow_left':
        music.set_volume(music.volume - 0.1)
    elif key == 'arrow_right':
        music.set_volume(music.volume + 0.1)
    elif key == 's':
        music.stop()
    elif key == 'f5':
        music.scan()
    elif len(key) == 1 and key in '123456789':
        idx = int(key) - 1
        if idx < n:
            music.cursor = idx
            music.play(idx)
    _menu_cache.clear()
    draw_menu()


# --------------------------------------------------------------------------
# Game flow
# --------------------------------------------------------------------------
def set_gate(on):
    """Activate / deactivate the lane-exit gate (physics shape + red bar)."""
    if on and not st.gate_on:
        gate.active = True
        st.gate_on = True
        gate_vis.show()
    elif not on and st.gate_on:
        gate.active = False
        st.gate_on = False
        gate_vis.hide()


def respawn_ball():
    """New ball in the plunger lane at (163, -284): gate open, state cleared, tilt meter 0.

    The tilted flag is NOT cleared here: it ends at the next launch.
    """
    set_gate(False)
    ball.x, ball.y, ball.vx, ball.vy, ball.w = 163.0, -284.0, 0.0, 0.0, 0.0
    st.phase = 'plunger'
    st.charge = 0.0
    st.captured = None
    st.ring_inside = False
    st.stuck_t = 0.0
    st.hist = []
    st.meter = 0.0
    visual_ball.show()


def reset_game():
    """New game: 3 balls, score 0, lights/multiplier/bonus cleared, tilt cleared, puzzle
    covered (picture 1), new ball.  The music keeps playing."""
    st.score = 0
    st.balls = 3
    st.hole_filled = [False, False, False]
    st.lane_lit = [False, False, False]
    st.mult = 1
    st.bonus = 0
    st.hole_cool = 0.0
    clear_tilt()
    puzzle_reset(0)
    respawn_ball()
    show_msg('HOLD SPACE, RELEASE TO LAUNCH', 2.5, CYAN)


def drain():
    """Ball lost (y < -312): award bonus*multiplier (0 if tilted; the multiplier part feeds
    the puzzle), reset bonus/multiplier/lanes, lose a ball; respawn or GAME OVER."""
    award = 0 if st.tilted else st.bonus * st.mult
    st.score += award
    if award > st.bonus:
        add_puzzle(award - st.bonus)
    txt_ = f'BONUS {st.bonus} x{st.mult} = {award}' if award else 'BALL LOST'
    st.bonus = 0
    st.mult = 1
    st.lane_lit = [False, False, False]
    st.balls -= 1
    if st.balls > 0:
        if not st.tilted:
            show_msg(txt_, 2.0, RED)
        respawn_ball()
    else:
        st.phase = 'over'
        visual_ball.hide()
        show_msg('GAME OVER - press R', 999, RED)


# --------------------------------------------------------------------------
# Nudge / tilt
# --------------------------------------------------------------------------
NUDGE_V0 = 0.35            # m/s given to the cabinet by a shove
CAB_FREQ = 5.5             # Hz
CAB_ZETA = 0.22
OMEGA = 2 * math.pi * CAB_FREQ
NUDGE_COUPLING = 0.7
VISUAL_GAIN = 3.0          # exaggerated cabinet motion on screen
METER_DECAY = 0.6
METER_DANGER = 2.0
METER_TILT = 3.0
WORLD_PER_M = 1.0 / 0.0135


def C(h, s, v, ph=0.0):
    """Colour of an animated light: normal rainbow, or a violent strobe while tilted
    (hue = t*520 + 3*ph, brightness alternating 1.0 / 0.35 at 4.5 Hz)."""
    if st.tilted:
        flash = int(st.t * 9) % 2 == 0
        return hsv(st.t * 520 + ph * 3, 1, 1.0 if flash else 0.35)
    return hsv(h, s, v)


def trigger_tilt():
    """Enter TILT: flippers dead, pixel letters shown."""
    st.tilted = True
    for f in flippers:
        f.active = False
    for e, ph in tilt_px:
        e.show()
    st.msg_t = 0


def clear_tilt():
    """Leave TILT: flag and meter cleared, letters and message hidden."""
    st.tilted = False
    st.meter = 0.0
    for e, ph in tilt_px:
        e.hide()
    msg_text.setText('')
    st.msg_t = 0


def machine_step(sd):
    """Cabinet spring-damper s'' = -w^2 s - 2 zeta w s' (semi-implicit Euler, one sub-step)."""
    a = -OMEGA * OMEGA * st.m_s - 2 * CAB_ZETA * OMEGA * st.m_v
    st.m_v += a * sd
    st.m_s += st.m_v * sd
    st.m_acc = a


def nudge():
    """SPACE with the ball in play: shove the machine.

    Ignored unless phase 'play', not tilted and ball not in the lane.  Picks a
    direction (+/-0.15 rad), gives the cabinet v0 = 0.35 m/s +/-10 %, gives the
    ball a lag kick -0.7*v0 opposite to the shove, tilt meter += 1 (DANGER at 2,
    TILT at 3).
    """
    if st.phase != 'play' or st.tilted or (ball.x > 148 and ball.y < -150):
        return
    phi = random.uniform(-0.15, 0.15)
    st.m_dir = (math.sin(phi), math.cos(phi))
    v0 = NUDGE_V0 * random.uniform(0.9, 1.1)
    st.m_v += v0
    if st.captured is None:
        u = ms_to_units(v0) * NUDGE_COUPLING
        ball.vx -= st.m_dir[0] * u
        ball.vy -= st.m_dir[1] * u
    st.meter += 1.0
    if st.meter >= METER_TILT:
        trigger_tilt()
    elif st.meter >= METER_DANGER:
        show_msg('DANGER!', 1.0, RED)


# --------------------------------------------------------------------------
# Camera
# --------------------------------------------------------------------------
def set_camera(mode):
    """Select a view (mode modulo 4): 0 angled front, 1 top-down, 2 side (shows the tilt), 3 bar view."""
    st.cam_mode = mode % 4
    cam = base.camera
    if st.cam_mode == 0:
        cam.setPos(0, -72, 62)
        cam.lookAt(0, 4, 10)
    elif st.cam_mode == 1:
        cam.setPos(0, 1, TABLE_Y + 95)
        cam.setHpr(0, -90, 0)
    elif st.cam_mode == 2:
        cam.setPos(-72, -26, 22)
        cam.lookAt(0, 2, 12)
    else:
        cam.setPos(-26, -88, 24)
        cam.lookAt(4, 30, 14)


# --------------------------------------------------------------------------
# Input
# --------------------------------------------------------------------------
HELD = set()                 # names of keys currently held


def held(*names):
    """True if any of the named keys is currently held."""
    return any(n in HELD for n in names)


def on_key(key):
    """Handle one key press (called once per press).

    While the music menu is open everything goes to menu_key().  Otherwise:
    space -> nudge, r restart, c camera, m menu, n next track, arrow_up /
    arrow_down playfield angle +/-0.5 (4..9), escape quit.
    """
    if st.menu_open:
        menu_key(key)
        return
    if key == 'space':
        nudge()
    elif key == 'r':
        reset_game()
    elif key == 'c':
        set_camera(st.cam_mode + 1)
    elif key == 'm':
        show_menu(True)
    elif key == 'n':
        music.next()
    elif key == 'arrow_up':
        st.tilt = min(9.0, st.tilt + 0.5)
        apply_tilt()
    elif key == 'arrow_down':
        st.tilt = max(4.0, st.tilt - 0.5)
        apply_tilt()
    elif key == 'escape':
        music.stop()
        leave()


def _key_down(k):
    HELD.add(k)
    on_key(k)


def _key_up(k):
    HELD.discard(k)


_KEYS = ['arrow_left', 'arrow_right', 'arrow_up', 'arrow_down', 'a', 'd', 'space', 'enter', 'escape',
         'f5', 'm', 'n', 'c', 'r', 's', 'lshift', 'rshift', 'lcontrol', 'rcontrol'] + [str(i) for i in range(1, 10)]
for _k in _KEYS:
    base.accept(_k, _key_down, [_k])
    base.accept(_k + '-up', _key_up, [_k])


# --------------------------------------------------------------------------
# Physics logic
# --------------------------------------------------------------------------
def drive_flipper(f, sd):
    """Rotate a flipper toward its target for one sub-step and store its angular velocity.

    Target = up angle while active, rest angle otherwise.  Speed 32 rad/s up,
    14 rad/s down.  Within one step of the target the angle snaps and w = 0.
    f.w is the surface velocity World._contact uses to kick the ball.
    """
    target = f.up if f.active else f.rest
    speed = FLIP_UP_SPEED if f.active else FLIP_DOWN_SPEED
    diff = target - f.angle
    if abs(diff) <= speed * sd:
        f.angle = target
        f.w = 0.0
    else:
        f.w = math.copysign(speed, diff)
        f.angle += f.w * sd


MAX_BALL_SPEED = ms_to_units(6.0)


def pre_step(sd):
    """Forces before World.step: hole pinning, cabinet inertial force, rolling resistance, hole dish."""
    if st.captured is not None:
        h = holes[st.captured]
        ball.x, ball.y, ball.vx, ball.vy = h['x'], h['y'], 0.0, 0.0
        return
    if abs(st.m_acc) > 1e-4:
        ap = -NUDGE_COUPLING * ms_to_units(st.m_acc) * sd
        ball.vx += st.m_dir[0] * ap
        ball.vy += st.m_dir[1] * ap
    sp = math.hypot(ball.vx, ball.vy)
    if sp > 0:
        a_rr = ms_to_units(C_ROLL * G_EARTH * math.cos(math.radians(st.tilt)))
        k = max(0.0, sp - a_rr * sd) / sp
        ball.vx *= k
        ball.vy *= k
    if st.hole_cool > 0 or st.tilted:
        return
    for h in holes:
        dx, dy = h['x'] - ball.x, h['y'] - ball.y
        d = math.hypot(dx, dy)
        if 0 < d < 27:
            acc = accel_units(st.tilt) * 2.0 * (1 - d / 27)
            ball.vx += dx / d * acc * sd
            ball.vy += dy / d * acc * sd


def post_step(sd):
    """Game logic after World.step: speed limit, timers, hole hold/eject, bumpers,
    slingshots, lanes, ring, holes, gate, drain.  Every bonus event also calls add_puzzle()."""
    bx, by = ball.x, ball.y
    speed = math.hypot(ball.vx, ball.vy)
    if speed > MAX_BALL_SPEED:
        k = MAX_BALL_SPEED / speed
        ball.vx *= k
        ball.vy *= k
        speed = MAX_BALL_SPEED
    for b in bumpers:
        b['cool'] -= sd
    for s in slings:
        s['cool'] -= sd
    if st.captured is not None:
        st.capture_timer -= sd
        if st.capture_timer <= 0:
            ang = math.radians(GAP_CENTER + random.uniform(-25, 25))
            ev = ms_to_units(1.1)
            ball.vx, ball.vy = math.cos(ang) * ev, math.sin(ang) * ev
            st.captured = None
            st.hole_cool = 1.2
        return
    for b in ([] if st.tilted else bumpers):
        dx, dy = bx - b['x'], by - b['y']
        d = math.hypot(dx, dy)
        if 0 < d < b['r'] + BALL_R + 3 and b['cool'] <= 0:
            sp = max(BUMPER_KICK, speed * 0.9)
            ball.vx, ball.vy = dx / d * sp, dy / d * sp
            b['cool'] = 0.12
            b['flash'] = 0.25
            st.score += 100
            st.bonus += 100
            add_puzzle(100)
            spawn_sparks(bx, by, b['hue'])
    for s in ([] if st.tilted else slings):
        if dist_pt_seg((bx, by), s['a'], s['b']) < BALL_R + 8 and s['cool'] <= 0:
            fx, fy = s['front']
            vn = ball.vx * fx + ball.vy * fy
            add = max(0.0, SLING_KICK - max(0.0, vn))
            ball.vx += fx * add
            ball.vy += fy * add
            s['cool'] = 0.15
            s['flash'] = 0.2
            st.score += 25
            st.bonus += 25
            add_puzzle(25)
            spawn_sparks(bx, by, 30, 5)
    for i, (lx, ly) in enumerate(LANES):
        if not st.tilted and not st.lane_lit[i] and math.hypot(bx - lx, by - ly) < 12:
            st.lane_lit[i] = True
            st.score += 500
            add_puzzle(500)
            if all(st.lane_lit):
                st.mult = min(5, st.mult + 1)
                st.lane_lit = [False, False, False]
                show_msg(f'BONUS MULTIPLIER x{st.mult}', 1.8, MAGENTA)
    inside = math.hypot(bx - RING_C[0], by - RING_C[1]) < RING_R - 6
    if inside and not st.ring_inside and not st.tilted:
        st.score += 150
        add_puzzle(150)
        st.ring_flash = 0.8
    st.ring_inside = inside
    if st.hole_cool > 0:
        st.hole_cool -= sd
    elif not st.tilted:
        for i, h in enumerate(holes):
            if math.hypot(bx - h['x'], by - h['y']) < 10 and speed < ms_to_units(0.9):
                st.captured = i
                st.capture_timer = 1.3
                ball.vx = ball.vy = 0.0
                spawn_sparks(h['x'], h['y'], 300, 12)
                if not st.hole_filled[i]:
                    st.hole_filled[i] = True
                    st.score += 1000
                    st.bonus += 500
                    add_puzzle(500)
                    show_msg('HOLE BONUS +1000', 1.5, LIME)
                    if all(st.hole_filled):
                        st.balls += 1
                        st.score += 5000
                        st.hole_filled = [False, False, False]
                        st.ring_flash = 2.0
                        show_msg('EXTRA BALL!  +5000', 2.5, YELLOW)
                else:
                    st.score += 250
                    show_msg('HOLE ALREADY LIT +250', 1.2, CYAN)
                break
    if not st.gate_on and bx < 132 and by > 160:
        set_gate(True)
    if by < -312:
        drain()
    elif bx < -200 or bx > 200 or by > 380:
        respawn_ball()


def roll_ball(vx, vy, dt):
    """Rotate the ball's 8 surface dots as if it rolled without slipping.

    omega = (up x v)/r gives the unit axis (vy, 0, -vx)/speed in (x, UP, FORWARD)
    order and the angle speed/R*dt; each dot vector is rotated with Rodrigues'
    formula, renormalised, and the dot moved to 0.5*vector (ball surface).
    """
    sp = math.hypot(vx, vy)
    if sp < 1:
        return
    ax, az = vy / sp, -vx / sp
    ang = sp / BALL_R * dt
    c, s = math.cos(ang), math.sin(ang)
    for i, v in enumerate(roll_vecs):
        x, y, z = v
        kd = ax * x + az * z
        cx_, cy_, cz_ = -az * y, az * x - ax * z, ax * y
        nx = x * c + cx_ * s + ax * kd * (1 - c)
        ny = y * c + cy_ * s
        nz = z * c + cz_ * s + az * kd * (1 - c)
        n = math.sqrt(nx * nx + ny * ny + nz * nz)
        v[0], v[1], v[2] = nx / n, ny / n, nz / n
        roll_dots[i].setPos(v[0] * 0.5, v[2] * 0.5, v[1] * 0.5)


def update(dt):
    """One frame (see module docstring section 7).  dt = frame time in seconds.

    A. clamp dt, music watchdog, menu freeze.   B. flipper keys (Left/Right
    Arrow, A/D, Shift, Ctrl; dead when tilted).   C. plunger charge/launch.
    D. physics sub-steps.   E. tilt meter + cabinet motion.   F. game over parking.
    G. ball state, stuck rescue.   H. visuals.   I. HUD.
    """
    dt = min(dt, 1 / 30)
    music.tick(dt)
    if st.menu_open:
        draw_menu()
        return
    st.t += dt
    t = st.t

    # ---- B. flipper keys ----
    left_on = held('arrow_left', 'a', 'lshift', 'lcontrol') and not st.tilted
    right_on = held('arrow_right', 'd', 'rshift', 'rcontrol') and not st.tilted
    for f in flippers:
        f.active = left_on if f.side == 'L' else right_on
    btn_l.setColor(YELLOW if left_on else RED)
    btn_r.setColor(YELLOW if right_on else RED)

    # ---- C. plunger ----
    in_lane = ball.x > 148 and ball.y < -150
    space_down = held('space')
    if st.phase != 'over':
        if space_down and in_lane:
            st.charge = min(1.0, st.charge + dt * 1.4)
        elif st.space_prev and not space_down:
            if in_lane:
                v = plunger_ball_speed(max(st.charge, 0.05))
                ball.vx, ball.vy = 0.0, ms_to_units(v)
                st.phase = 'play'
                clear_tilt()
                show_msg(f'PLUNGER {st.charge * PULL_MAX_M * 1000:.0f} mm  ->  {v:.1f} m/s', 1.2, CYAN)
            st.charge = 0.0
    st.space_prev = space_down

    # ---- D. physics ----
    SUB = max(12, int(dt * 960))
    sd = dt / SUB
    for _ in range(SUB):
        for f in flippers:
            drive_flipper(f, sd)
        machine_step(sd)
        if st.phase != 'over':
            pre_step(sd)
            world.step(sd)
            post_step(sd)

    # ---- E. cabinet / tilt meter ----
    st.meter = max(0.0, st.meter - METER_DECAY * dt)
    machine.setPos(st.m_s * st.m_dir[0] * VISUAL_GAIN * WORLD_PER_M,
                   st.m_s * st.m_dir[1] * VISUAL_GAIN * WORLD_PER_M, 0)

    # ---- F. game over: park ball ----
    if st.phase == 'over':
        ball.x, ball.y, ball.vx, ball.vy = 2000.0, -2000.0, 0.0, 0.0

    # ---- G. ball state ----
    bx, by, vx, vy = ball.x, ball.y, ball.vx, ball.vy
    speed = math.hypot(vx, vy)
    st.speed_ms = units_to_ms(speed)
    if st.phase == 'play' and st.captured is None and speed < 12 and not (bx > 148 and by < -150):
        st.stuck_t += dt
        if st.stuck_t > 3:
            ball.vx, ball.vy = random.uniform(-150, 150), 350.0
            st.stuck_t = 0
    else:
        st.stuck_t = 0

    # ---- H. visuals ----
    if st.captured is not None:
        sink = max(0.0, min(1.0, st.capture_timer / 1.3))
        visual_ball.setPos(bx * S, by * S, 0.3 + 0.7 * sink)
        visual_ball.setScale(BALL_R * 2 * S * (0.55 + 0.45 * sink))
    else:
        visual_ball.setPos(bx * S, by * S, 1.0)
        visual_ball.setScale(BALL_R * 2 * S)
        if st.phase != 'over':
            roll_ball(vx, vy, dt)
    ball_shadow.setPos(bx * S + 0.15, by * S - 0.15, 0.12)
    ball_shadow2.setPos(bx * S + 0.22, by * S - 0.22, 0.11)
    if st.phase == 'over':
        ball_shadow.hide()
        ball_shadow2.hide()
    else:
        ball_shadow.show()
        ball_shadow2.show()

    if st.phase == 'play' and st.captured is None and speed > ms_to_units(0.9):
        st.hist.insert(0, (bx, by))
        st.hist = st.hist[:TRAIL_N * 2]
    else:
        st.hist = st.hist[:-2] if len(st.hist) > 2 else []
    fade = max(0.0, min(1.0, (speed - ms_to_units(0.6)) / ms_to_units(2.0)))
    for i, e in enumerate(trail):
        idx = i * 2 + 2
        if idx < len(st.hist):
            hx, hy = st.hist[idx]
            e.show()
            e.setPos(hx * S, hy * S, 0.14)
            k = 1 - i / TRAIL_N
            d = 0.25 + 1.5 * k * k
            e.setScale(d, d, 0.03)
            e.setColor(hsv(205 + 20 * k, 0.35, 0.95, 0.20 * k * k * fade))
        else:
            e.hide()

    for f in flippers:
        f.pivot.setH(math.degrees(f.angle))

    plunger_cap.setY((-299 - 28 * st.charge) * S)
    plunger_rod.setY(plunger_cap.getY() - 2.8)
    plunger_knob.setY(plunger_cap.getY() - 5.6)
    bar_fill.setSz(max(0.001, st.charge))
    bar_fill.setColor(hsv(120 - 120 * st.charge, 0.9, 0.95))

    for e, kind, ph in leds:
        if kind == 'cycle':
            e.setColor(C(t * 80 + ph, 0.85, 0.55 + 0.45 * abs(math.sin(t * 2.5 + ph * 0.05)), ph))
        else:
            v = 1.0 - ((t * 2.0 - ph) % 1.0)
            e.setColor(C(t * 40 + 190, 0.9, 0.15 + 0.85 * v, ph * 60))
    for e, ph in neon:
        e.setColor(C(t * 70 + ph, 0.75, 1, ph))
    for e, ph in inserts:
        v = 0.25 + 0.75 * max(0.0, math.sin((t * 1.5 - ph) * 2 * math.pi))
        e.setColor(C(t * 50 + ph * 360, 0.85, v, ph * 360))
    for parts, ph in stars:
        c = C(t * 90 + ph, 0.8, 0.6 + 0.4 * math.sin(t * 4 + ph), ph)
        for p in parts:
            p.setColor(c)
    for i, e in enumerate(lane_vis):
        e.setColor(hsv(55, 0.9, 0.75 + 0.25 * math.sin(t * 8)) if st.lane_lit[i] else hsv(200, 0.6, 0.35))
    for e, i in eq_bars:
        h = 0.3 + 0.9 * abs(math.sin(t * 2.2 + i * 0.7)) * abs(math.sin(t * 1.3 + i * 0.31)) + 0.5 * abs(math.sin(t * 5 + i))
        e.setSz(h)
        e.setZ(17.9 + h / 2)
        e.setColor(C(i * 21 + t * 60, 0.85, 1, i * 20))
    for parts, ph in arrows:
        v = max(0.2, 1.0 - ((t * 1.6 - ph) % 1.0))
        c = C(t * 50 + 300, 0.8, v, ph * 300)
        for p in parts:
            p.setColor(c)
    for e, ph in warm:
        e.setColor(C(38, 0.55, 0.85 + 0.12 * math.sin(t * 3 + ph), ph))
    puzzle_update(dt)
    for i, e in enumerate(puz_frame):
        e.setColor(hsv(t * 500 + i * 60, 1, 1) if st.puz_flash > 0 else C(t * 60 + i * 90, 0.8, 1, i * 50))

    for b in bumpers:
        if b['flash'] > 0:
            b['flash'] -= dt
            b['cap'].setColor(WHITE)
            b['cap'].setScale(4.4, 4.4, 2.9)
            b['skirt'].setColor(WHITE)
            for e in b['leds']:
                e.setColor(WHITE)
        else:
            b['cap'].setColor(hsv(b['hue'], 0.9, 0.95))
            b['cap'].setScale(3.8, 3.8, 2.4)
            b['skirt'].setColor(hsv(b['hue'], 0.8, 0.55))
            for k, e in enumerate(b['leds']):
                e.setColor(C(t * 140 + k * 30 + b['hue'], 0.9, 1, k * 30))
    for s in slings:
        if s['flash'] > 0:
            s['flash'] -= dt
            s['vis'].setColor(WHITE)
        else:
            s['vis'].setColor(hsv(t * 90, 0.9, 1))
    if st.ring_flash > 0:
        st.ring_flash -= dt
    for i, v in enumerate(ring_vis):
        v.setColor(hsv(t * 600 + i * 12, 0.9, 1) if st.ring_flash > 0 else C(t * 60 + i * 11, 0.8, 0.95, i * 11))
    for i, h in enumerate(holes):
        if st.hole_filled[i]:
            pulse = 0.6 + 0.4 * math.sin(t * 6)
            h['rim'].setColor(hsv(120, 0.9, pulse))
            h['glow'].setColor(hsv(120, 0.9, 0.5 * pulse))
        else:
            h['rim'].setColor(hsv(t * 100 + i * 120, 0.9, 0.9))
            h['glow'].setColor(hsv(t * 100 + i * 120, 0.9, 0.4))
    for s in sparks:
        if s['life'] > 0:
            s['life'] -= dt
            e = s['e']
            e.setX(e.getX() + s['vx'] * dt)
            e.setY(e.getY() + s['vf'] * dt)
            e.setZ(e.getZ() + s['vu'] * dt)
            s['vu'] -= 25 * dt
            if e.getZ() < 0.1:
                e.setZ(0.1)
                s['vu'] = abs(s['vu']) * 0.4
            e.setScale(max(0.001, 0.4 * s['life'] / s['mx']))
            if s['life'] <= 0:
                e.hide()

    # ---- I. HUD ----
    s_txt = f'SCORE {st.score:07d}'
    if s_txt != _last['score']:
        score_text.setText(s_txt)
        _last['score'] = s_txt
    marks = ''.join('[X]' if f else '[ ]' for f in st.hole_filled)
    i_txt = f'BALLS {st.balls}   BONUS x{st.mult}   HOLES {marks}   PUZZLE {st.puz_open}/{len(puz_tiles)}'
    if i_txt != _last['info']:
        info_text.setText(i_txt)
        _last['info'] = i_txt
    st.hud_t += dt
    if st.hud_t > 0.1:
        st.hud_t = 0.0
        a_ms2 = G_EARTH * math.sin(math.radians(st.tilt)) * ROLL_FACTOR
        p_txt = (f'TILT {st.tilt:.1f} deg   a = {a_ms2:.2f} m/s2 (rolling)   '
                 f'ball 27 mm / 80.5 g   speed {st.speed_ms:.2f} m/s')
        if p_txt != _last['phys']:
            phys_text.setText(p_txt)
            _last['phys'] = p_txt
    if st.msg_t > 0:
        st.msg_t -= dt
        if st.msg_t <= 0:
            msg_text.setText('')
    m_txt = music.hud_text()
    if m_txt != _last['music']:
        music_text.setText(m_txt)
        _last['music'] = m_txt
    frac = min(1.0, st.meter / METER_TILT)
    meter_fill.setSz(max(0.001, frac))
    meter_fill.setColor(hsv(120 - 120 * frac, 0.9, 0.95))
    if st.tilted:
        for e, ph in tilt_px:
            e.setColor(hsv(t * 700 + ph * 4, 1, 1))
        if st.phase != 'over':
            msg_text.setText('TILT')
            msg_text.setFg(hsv(t * 600, 1, 1))


_clock = ClockObject.getGlobalClock()


def game_task(task):
    """Panda3D task: run update() every frame with the real frame time."""
    update(_clock.getDt())
    return task.cont


set_camera(0)
reset_game()
music_autostart()
base.taskMgr.add(game_task, 'game')

if __name__ == '__main__':
    base.run()
