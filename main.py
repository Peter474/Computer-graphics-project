"""
Egyptian Scene - MERGE of Bernardo (1) + Peter Raafat (5) + Peter Emad (6)

WHO WROTE WHAT  (look for the big ### banners - each person's code lives ONLY there)
 PART 1  Bernardo       [REAL]    Sky gradient, sun (rotating rays), moon, stars, clouds + day/night maths (day_light, sunset_tint)
 PART 2  Mark           [REAL]    Pyramids, desert / dunes, Nile + waves
 PART 3  Peter Ibrahim  [REAL]    Camel caravan (hierarchical: body -> legs -> hooves, neck -> head)
 PART 4  Andrew         [REAL]    Boat (sail swings on mast), palm trees, boat controls (J / L)
 PART 5  Peter Raafat   [REAL]    Player bird (arrows / click-to-fly, flapping wing) + flock birds + mouse / arrow-key input
 PART 6  Peter Emad     [REAL]    Engine, game loop, projection, HUD, shared helpers

HOW TO ADD A MEMBER'S CODE
  1. Find his banner (START OF PART n ... END OF PART n).
  2. Delete what is between START and END (placeholder) and paste his functions there.
  3. His functions are called from display() / update() / keyboard() in PART 6 - keep the same names.
  4. Run it. Put any new state he needs inside class State.

CONTROLS
  SPACE pause | D day | N night | A auto day-night | +/- speed | R reset | ESC quit
  Arrows: fly the bird | Left click: bird flies to the point | Right click: flock bird
  J / L: steer boat | C: add a cloud

RUN
  pip install PyOpenGL PyOpenGL_accelerate
  python this_file.py
"""
import math
import random
import sys

from OpenGL.GL import *
from OpenGL.GLU import *
from OpenGL.GLUT import *

W, H = 1000.0, 600.0          # virtual world size (orthographic)
PI = math.pi


# ------------------------------- state --------------------------------------
# >> Shared variables of the whole program (time, light, positions, keys); one object S.
class State:
    t = 0.0
    tod = 0.10                # time of day (0..1), 0.25 = noon
    speed = 1.0
    light = 1.0               # daylight 0..1
    sinA = 1.0
    paused = False
    auto = True
    boat_x = 300.0
    boat_dir = 1.0
    key_l = key_r = key_u = key_d = False   # arrow keys -> player bird
    key_bl = key_br = False                 # J / L keys   -> boat
    pb_x, pb_y = 500.0, 400.0               # player bird (Peter Raafat's part)
    pb_face = 1.0
    pb_wing = 0.0
    pb_dir = 1
    pb_target = None
    last_ms = 0
    win_w, win_h = 1000, 600
    vp_x = vp_y = 0.0
    vp_s = 1.0
    clouds = []               # [x, y, scale, speed]
    birds = []                # [x, y, speed, phase]
    stars = []


S = State()


##########################################################################
###  PART 6  -  PETER EMAD  (shared tools)                               ###
###  Helpers everybody uses: C() = colour that darkens at night, CA() = raw colour with alpha,  ###
###  circle(), rect(), text(), clampf(), mixf()                          ###
###  STATUS: RECEIVED (Peter Emad = team leader)                         ###
##########################################################################
##############  START OF PART 6 (shared tools)  ##############


# >> Keeps a number between a minimum and a maximum.
def clampf(v, a, b):
    return a if v < a else (b if v > b else v)


# >> Blends two numbers (t=0 gives a, t=1 gives b).
def mixf(a, b, t):
    return a + (b - a) * t


# >> Sets the colour, darkened and bluer at night.
def C(r, g, b):
    """Color affected by time of day (darker + bluer at night)."""
    s = 0.30 + 0.70 * S.light
    glColor3f(r * s * (0.70 + 0.30 * S.light),
              g * s * (0.78 + 0.22 * S.light), b * s)


# >> Sets a raw colour with transparency (no night darkening).
def CA(r, g, b, a=1.0):
    """Raw colour with alpha (NOT darkened at night)."""
    glColor4f(r, g, b, a)


# >> Draws a filled circle (triangle fan).
def circle(cx, cy, r, seg=32):
    glBegin(GL_TRIANGLE_FAN)
    glVertex2f(cx, cy)
    for i in range(seg + 1):
        a = 2 * PI * i / seg
        glVertex2f(cx + r * math.cos(a), cy + r * math.sin(a))
    glEnd()


# >> Draws a filled rectangle from its bottom-left corner.
def rect(x, y, w, h):
    glBegin(GL_QUADS)
    glVertex2f(x, y)
    glVertex2f(x + w, y)
    glVertex2f(x + w, y + h)
    glVertex2f(x, y + h)
    glEnd()


# >> Writes on-screen text at a position.
def text(x, y, s):
    glRasterPos2f(x, y)
    for ch in s:
        glutBitmapCharacter(GLUT_BITMAP_HELVETICA_12, ord(ch))


##############  END OF PART 6 (shared tools)  ##############


##########################################################################
###  PART 1  -  BERNARDO                                                 ###
###  Sky gradient, sun (rotating rays), moon, stars, clouds + day/night maths (day_light, sunset_tint)  ###
###  STATUS: RECEIVED from Bernardo - this is his own code (only small fixes to fit the project).  ###
###  Everything of this part lives ONLY between START and END.           ###
##########################################################################
##############  START OF PART 1  -  BERNARDO  ##############


HORIZON_Y = H * 0.30


ORBIT_RX = W * 0.58


ORBIT_RY = H * 0.62


ORBIT_CX = W * 0.5


# >> Blends two numbers (same idea as mixf).
def lerp(a, b, t):
    """Linear interpolation: t=0 -> a, t=1 -> b."""
    return a + (b - a) * t


# >> Blends two RGB colours.
def mix(c1, c2, t):
    """Mix two RGB colors."""
    return (lerp(c1[0], c2[0], t), lerp(c1[1], c2[1], t), lerp(c1[2], c2[2], t))


# >> Smooth 0-to-1 transition between two limits.
def smoothstep(e0, e1, x):
    """0 below e0, 1 above e1, smooth S-curve in between."""
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


# >> Position on the big oval path used by the sun and moon.
def _orbit(angle):
    x = ORBIT_CX - ORBIT_RX * math.cos(angle)
    y = HORIZON_Y + ORBIT_RY * math.sin(angle)
    return x, y


# >> Sun (x, y) for a time of day.
def sun_position(tod):
    return _orbit(tod * 2 * math.pi)


# >> Moon (x, y); always opposite the sun.
def moon_position(tod):
    return _orbit(tod * 2 * math.pi + math.pi)


# >> How high the sun is: 1 top, 0 horizon, -1 underground.
def sun_height(tod=None):
    """sin(angle): +1 = sun at the top, 0 = on the horizon, -1 = underground."""
    if tod is None:
        tod = S.tod
    return math.sin(tod * 2 * math.pi)


# >> Brightness 0 (night) to 1 (day) from the sun height.
def day_light(tod):
    """Brightness from the sun's height: 0 = night, 1 = day.
    Starts rising a little before the sun touches the horizon (dawn)."""
    return smoothstep(-0.15, 0.35, sun_height(tod))


# >> How orange the sky is at sunrise and sunset.
def sunset_tint():
    """How 'orange' the sky is: 1 when the sun is on the horizon
    (sunrise or sunset), fading to 0 when it is high or deep below."""
    return max(0.0, 1.0 - abs(sun_height() - 0.02) / 0.35)


# >> Sky gradient (horizon to top) that changes day to night.
def draw_sky():
    glShadeModel(GL_SMOOTH)
    night_top, night_hor = (0.02, 0.03, 0.12), (0.06, 0.08, 0.22)
    day_top, day_hor = (0.25, 0.55, 0.95), (0.70, 0.88, 1.00)
    orange = (1.00, 0.55, 0.20)                       # sunset color

    top = mix(night_top, day_top, S.light)            # blend night <-> day
    hor = mix(night_hor, day_hor, S.light)
    tint = sunset_tint()
    hor = mix(hor, orange, tint * 0.9)
    top = mix(top, (0.45, 0.25, 0.45), tint * 0.4)

    # DRAWS: the sky (one big quad). COLOUR: light blue at the horizon fading to deep blue at the top; dark navy at night, orange at sunset
    glBegin(GL_QUADS)                                 # vertex colours -> smooth gradient
    CA(*hor); glVertex2f(0, 0)
    CA(*hor); glVertex2f(W, 0)
    CA(*top); glVertex2f(W, H)
    CA(*top); glVertex2f(0, H)
    glEnd()


_rng = random.Random(7)


STARS = [(_rng.uniform(0, W), _rng.uniform(H * 0.35, H), _rng.uniform(1.5, 3.5),
          _rng.uniform(0, 6.28)) for _ in range(120)]   # x, y, size, phase


# >> Twinkling stars, visible only at night.
def draw_stars():
    visibility = max(0.0, 1.0 - S.light * 1.8)
    if visibility <= 0.01:
        return
    for (x, y, size, phase) in STARS:
        twinkle = 0.6 + 0.4 * math.sin(S.t * 2.0 + phase)
        glPointSize(size)
        glBegin(GL_POINTS)
        # DRAWS: each star as a tiny point. COLOUR: pale yellow-white
        CA(1.0, 1.0, 0.9, visibility * twinkle)
        glVertex2f(x, y)
        glEnd()


# >> Sun with glow and rotating rays.
def draw_sun(x, y):
    if y < HORIZON_Y - 130:
        return                                         # underground, skip

    tint = sunset_tint()
    core = mix((1.0, 0.95, 0.5), (1.0, 0.45, 0.12), tint)

    # DRAWS: 3 soft glow circles around the sun. COLOUR: yellow (orange at sunset)
    for r, a in [(110, 0.10), (85, 0.14), (65, 0.20)]:     # glow
        CA(core[0], core[1], core[2], a)
        circle(x, y, r)

    glPushMatrix()
    glTranslatef(x, y, 0)
    glRotatef(S.t * 20.0, 0, 0, 1)                     # whole ray ring rotates
    CA(core[0], core[1], core[2], 0.85)
    n_rays = 12
    for i in range(n_rays):
        glPushMatrix()
        glRotatef(i * 360.0 / n_rays, 0, 0, 1)         # each ray rotated around the sun
        # DRAWS: one ray (a thin triangle); the loop repeats it 12 times around the sun
        glBegin(GL_TRIANGLES)
        glVertex2f(-6, 42)
        glVertex2f(6, 42)
        glVertex2f(0, 80)
        glEnd()
        glPopMatrix()
    glPopMatrix()

    # DRAWS: the sun disc. COLOUR: bright yellow (orange at sunset)
    CA(core[0], core[1], core[2], 1.0)                 # core disc
    circle(x, y, 38)


# >> Moon with glow and craters.
def draw_moon(x, y):
    if y < HORIZON_Y - 100:
        return

    # DRAWS: soft glow around the moon. COLOUR: pale blue
    CA(0.85, 0.9, 1.0, 0.12); circle(x, y, 75)         # outer glow
    CA(0.85, 0.9, 1.0, 0.18); circle(x, y, 55)         # inner glow
    # DRAWS: the moon disc. COLOUR: pale cream
    CA(0.93, 0.94, 0.88, 1.0); circle(x, y, 34)        # moon body

    # DRAWS: the craters. COLOUR: grey, a bit darker than the moon
    CA(0.70, 0.72, 0.70, 0.7)                          # craters
    for dx, dy, r in [(-10, 8, 7), (11, -6, 5), (-3, -14, 4), (12, 12, 3)]:
        circle(x + dx, y + dy, r)


# >> One cloud made of overlapping circles.
def draw_cloud(x, y, scale=1.0):
    # COLOUR: white in the day, grey-blue at night, pinkish at sunset
    base = mix((0.25, 0.28, 0.38), (1.0, 1.0, 1.0), S.light)
    base = mix(base, (1.0, 0.75, 0.6), sunset_tint() * 0.6)

    glPushMatrix()
    glTranslatef(x, y, 0)
    glScalef(scale, scale, 1)
    CA(base[0], base[1], base[2], 0.85)
    # DRAWS: the cloud = 6 overlapping circles
    for dx, dy, r in [(0, 0, 30), (32, 8, 36), (68, 0, 30), (34, -8, 32), (-22, -6, 22), (92, -6, 22)]:
        circle(dx, dy, r)
    glPopMatrix()


# >> Moves clouds right and wraps them around.
def update_clouds(dts):
    """Clouds drift to the right and wrap around. dts = dt * speed."""
    for c in S.clouds:
        c[0] += c[3] * dts
        if c[0] > W + 120:
            c[0] = -150


# >> Key C adds a new cloud.
def bernardo_keys(k):
    """Keys that belong to the sky part: C = add a cloud."""
    if k in "cC" and len(S.clouds) < 14:
        S.clouds.append([-100, random.uniform(420, 560), 0.7 + random.random() * 0.7, 6 + random.random() * 12])


##############  END OF PART 1  -  BERNARDO  ##############


##########################################################################
###  PART 2  -  MARK                                                     ###
###  Pyramids, desert / dunes, Nile + waves                              ###
###  STATUS: RECEIVED from Mark - this is his own code, pasted exactly as he sent it (no changes).  ###
###  Everything of this part lives ONLY between START and END.           ###
##########################################################################
##############  START OF PART 2  -  MARK  ##############


SAND_TOP = 236.0
NILE_Y = 66.0


# >> Pyramid: two shaded faces, stone lines, golden tip.
def draw_pyramid(cx, base, w, h):
    """Two faces (one lit, one shaded), stone courses and a golden capstone.
    The lit face follows the sun: left in the morning, right in the evening."""
    left, right, top = cx - w / 2.0, cx + w / 2.0, base + h
    edge = cx + w * 0.12                       # front edge between the two faces

    k = 0.5 + 0.5 * math.cos(S.tod * 2 * PI)   # 1 = light from left, 0 = from right
    lf = mixf(0.68, 1.00, k)                   # brightness of left face
    rf = mixf(1.00, 0.68, k)                   # brightness of right face

    # DRAWS: the two faces of the pyramid. COLOUR: sandy gold; the face away from the sun is darker
    glBegin(GL_TRIANGLES)
    C(0.93 * lf, 0.76 * lf, 0.46 * lf)
    glVertex2f(left, base); glVertex2f(edge, base); glVertex2f(cx, top)
    C(0.93 * rf, 0.76 * rf, 0.46 * rf)
    glVertex2f(edge, base); glVertex2f(right, base); glVertex2f(cx, top)
    glEnd()

    glLineWidth(1)                             # stone courses
    C(0.55, 0.42, 0.24)
    # DRAWS: the horizontal stone rows and the front edge. COLOUR: dark brown
    glBegin(GL_LINES)
    y = base + 14
    while y < top - 10:
        t = (y - base) / h                     # 0 at the base, 1 at the tip
        xl, xe, xr = mixf(left, cx, t), mixf(edge, cx, t), mixf(right, cx, t)
        glVertex2f(xl, y); glVertex2f(xe, y)
        glVertex2f(xe, y); glVertex2f(xr, y)
        y += 12
    glVertex2f(edge, base); glVertex2f(cx, top)
    glEnd()

    t = 0.88                                   # capstone = top 12% of the pyramid
    y = base + h * t
    # DRAWS: the golden cap on top. COLOUR: bright gold
    glBegin(GL_TRIANGLES)
    C(1.00 * lf, 0.86 * lf, 0.35 * lf)
    glVertex2f(mixf(left, cx, t), y); glVertex2f(mixf(edge, cx, t), y); glVertex2f(cx, top)
    C(1.00 * rf, 0.86 * rf, 0.35 * rf)
    glVertex2f(mixf(edge, cx, t), y); glVertex2f(mixf(right, cx, t), y); glVertex2f(cx, top)
    glEnd()


# >> One wavy band of sand.
def draw_dune(base_y, amp, freq, phase, crest, foot):
    """One wavy band of sand: crest colour on top, foot colour at the bottom."""
    # DRAWS: one band of sand with a wavy top. COLOUR: light sand at the top, darker at the bottom
    glBegin(GL_QUAD_STRIP)
    for i in range(101):
        x = W * i / 100.0
        y = base_y + amp * math.sin(x * freq + phase)
        C(*foot); glVertex2f(x, 0)
        C(*crest); glVertex2f(x, y)
    glEnd()


# >> Desert: three dune layers, far to near.
def draw_ground():
    # far -> near, so the nearer dunes cover the farther ones
    draw_dune(SAND_TOP, 9, 0.012, 0.8, (0.95, 0.80, 0.50), (0.86, 0.68, 0.40))
    draw_dune(188, 14, 0.009, 3.6, (0.93, 0.76, 0.45), (0.82, 0.63, 0.35))
    draw_dune(140, 10, 0.015, 1.9, (0.90, 0.72, 0.41), (0.78, 0.58, 0.31))


# >> Height of a moving wave at position x.
def water_y(x, base, amp, freq, speed):
    """Height of a travelling sine wave at position x."""
    return base + amp * math.sin(x * freq - S.t * speed)


# >> River bank, water gradient and moving wave lines.
def draw_nile():
    # green river bank
    # DRAWS: the river bank. COLOUR: green
    glBegin(GL_QUAD_STRIP)
    for i in range(101):
        x = W * i / 100.0
        C(0.30, 0.52, 0.18)
        glVertex2f(x, NILE_Y - 6)
        glVertex2f(x, NILE_Y + 5 + 2 * math.sin(x * 0.07))
    glEnd()

    # water body: light at the surface, deep blue at the bottom
    # DRAWS: the water. COLOUR: light blue at the surface, deep blue at the bottom
    glBegin(GL_QUAD_STRIP)
    for i in range(201):
        x = W * i / 200.0
        C(0.04, 0.22, 0.45); glVertex2f(x, 0)
        C(0.20, 0.58, 0.80); glVertex2f(x, water_y(x, NILE_Y, 2.5, 0.05, 2.0))
    glEnd()

    # moving wave lines
    glLineWidth(2)
    # DRAWS: 3 rows of moving wave lines. COLOUR: pale blue
    for row, (base, speed) in enumerate(((52, 1.6), (34, 2.2), (15, 2.9))):
        C(0.55, 0.80, 0.95)
        for start in range(-1, 9):
            x0 = start * 130 + row * 45 + math.fmod(S.t * 12 * speed, 130)
            glBegin(GL_LINE_STRIP)
            for j in range(13):
                x = x0 + j * 5
                glVertex2f(x, water_y(x, base, 3, 0.10, speed))
            glEnd()
    glLineWidth(1)


##############  END OF PART 2  -  MARK  ##############


##########################################################################
###  PART 3  -  PETER IBRAHIM                                            ###
###  Camel caravan (hierarchical: body -> legs -> hooves, neck -> head)  ###
###  STATUS: RECEIVED from Peter Ibrahim - this is his own code, pasted exactly as he sent it (no changes).  ###
###  Everything of this part lives ONLY between START and END.           ###
##########################################################################
##############  START OF PART 3  -  PETER IBRAHIM  ##############


# >> Draws a filled ellipse.
def ellipse(x, y, rx, ry):
    glBegin(GL_POLYGON)
    for i in range(30):
        a = 2 * math.pi * i / 30
        glVertex2f(x + rx * math.cos(a), y + ry * math.sin(a))
    glEnd()


# >> Camel leg: upper leg swings, lower leg bends (nested matrices).
def draw_leg(x, phase, walk):
    swing = 22 * math.sin(walk + phase)
    bend = -25 * max(0.0, math.cos(walk + phase))
    glPushMatrix()
    glTranslatef(x, -8, 0)
    glRotatef(swing, 0, 0, 1)
    # DRAWS: the upper leg (swings from the hip)
    rect(-4, -26, 8, 28)
    glPushMatrix()
    glTranslatef(0, -26, 0)
    glRotatef(bend, 0, 0, 1)
    # DRAWS: the lower leg (bends at the knee)
    rect(-3, -24, 6, 25)
    glColor3f(0.25, 0.15, 0.08)
    # DRAWS: the hoof. COLOUR: dark brown
    rect(-4, -28, 10, 5)
    glPopMatrix()
    glPopMatrix()


# >> Walking camel: body, legs, hump, saddle, neck and head.
def draw_camel(x, y, s, walk, lead=False):
    glPushMatrix()
    glTranslatef(x, y + 2 * s * math.sin(2 * walk), 0)
    glScalef(s, s, 1)
    # DRAWS: the two far legs, darker brown (behind the body)
    for lx, ph in ((-22, math.pi), (28, 3 * math.pi / 2)):
        glColor3f(0.55, 0.36, 0.18); draw_leg(lx, ph, walk)
    glColor3f(0.76, 0.54, 0.28)
    # DRAWS: the body. COLOUR: sandy brown
    ellipse(0, 0, 40, 18)
    # DRAWS: the hump
    ellipse(-4, 15, 18, 16)
    glColor3f(0.70, 0.15, 0.12)
    # DRAWS: the saddle blanket. COLOUR: red
    rect(-18, 6, 28, 12)
    glColor3f(0.45, 0.28, 0.14)
    # DRAWS: the tail. COLOUR: dark brown
    glBegin(GL_LINES); glVertex2f(-38, 2); glVertex2f(-50, -16); glEnd()
    # DRAWS: the two near legs, lighter brown (in front of the body)
    for lx, ph in ((-28, 0.0), (22, math.pi / 2)):
        glColor3f(0.72, 0.50, 0.25); draw_leg(lx, ph, walk)
    glPushMatrix()
    glTranslatef(32, 4, 0)
    glRotatef(4 * math.sin(walk), 0, 0, 1)
    glColor3f(0.76, 0.54, 0.28)
    # DRAWS: the neck
    glBegin(GL_QUADS)
    glVertex2f(-6, -8); glVertex2f(8, -6); glVertex2f(28, 34); glVertex2f(17, 38)
    glEnd()
    glPushMatrix()
    glTranslatef(23, 37, 0)
    # DRAWS: the head
    ellipse(7, 0, 14, 8)
    # DRAWS: the ear
    rect(-2, 5, 4, 9)
    glColor3f(0.05, 0.05, 0.05)
    # DRAWS: the eye. COLOUR: black
    ellipse(8, 2, 2, 2)
    glPopMatrix()
    glPopMatrix()
    glPopMatrix()


##############  END OF PART 3  -  PETER IBRAHIM  ##############


##########################################################################
###  PART 4  -  ANDREW                                                   ###
###  Boat (sail swings on mast), palm trees, boat controls (J / L)       ###
###  STATUS: RECEIVED from Andrew - his boat + palm code is pasted exactly as he sent it (see ADAPTER below for sizing).  ###
###  Everything of this part lives ONLY between START and END.           ###
##########################################################################
##############  START OF PART 4  -  ANDREW  ##############


# Andrew's part: Boat + Palm trees (Python / PyOpenGL, immediate mode)
# Function names match the C++ and C# versions.
# t = global time in seconds.
# (his two import lines are not repeated here - they are already at the top of this file)


# >> One palm leaf.
def leaf(length):
    """One palm frond, points along +x."""
    glColor3f(0.1, 0.5, 0.15)
    # DRAWS: one palm leaf. COLOUR: green
    glBegin(GL_POLYGON)
    glVertex2f(0, 0)
    glVertex2f(length * 0.5, 0.025)
    glVertex2f(length, 0)
    glVertex2f(length * 0.5, -0.012)
    glEnd()


# >> Palm tree: trunk plus 6 swaying leaves.
def draw_palm(x, y, t):
    glPushMatrix()
    glTranslatef(x, y, 0)

    # Trunk
    glColor3f(0.45, 0.3, 0.12)
    # DRAWS: the trunk. COLOUR: brown
    glBegin(GL_QUADS)
    glVertex2f(-0.01, 0);   glVertex2f(0.01, 0)
    glVertex2f(0.006, 0.25); glVertex2f(-0.006, 0.25)
    glEnd()

    # Move origin to the top of the trunk
    glTranslatef(0, 0.25, 0)

    # Sway: x is a phase offset so trees don't move in sync
    sway = math.sin(t + x * 5.0) * 5.0
    angles = [15, 45, 75]

    for side in (1, -1):              # right, then mirrored left
        for a in angles:
            glPushMatrix()
            glScalef(side, 1, 1)      # -1 mirrors the frond
            glRotatef(a + sway, 0, 0, 1)
            # DRAWS: one leaf; the loops draw 3 on each side (6 in total)
            leaf(0.15)
            glPopMatrix()

    glPopMatrix()


# >> Boat: bobbing hull, mast and a swinging sail.
def draw_boat(x, y, direction, t):
    """direction = +1 or -1 (direction the boat faces)."""
    glPushMatrix()
    glTranslatef(x, y + math.sin(t * 2.0) * 0.01, 0)   # bob (up/down)
    glRotatef(math.sin(t * 1.5) * 4.0, 0, 0, 1)        # rock (tilt)
    glScalef(direction, 1, 1)                          # flip direction

    # Hull (polygon)
    glColor3f(0.5, 0.28, 0.1)
    # DRAWS: the hull. COLOUR: brown
    glBegin(GL_POLYGON)
    glVertex2f(-0.14, 0.02); glVertex2f(0.14, 0.02)
    glVertex2f(0.09, -0.03); glVertex2f(-0.09, -0.03)
    glEnd()

    # Mast
    glColor3f(0.3, 0.15, 0.05)
    # DRAWS: the mast. COLOUR: dark brown
    glBegin(GL_QUADS)
    glVertex2f(-0.004, 0.02); glVertex2f(0.004, 0.02)
    glVertex2f(0.004, 0.16);  glVertex2f(-0.004, 0.16)
    glEnd()

    # Sail = child of the boat (nested matrix)
    glPushMatrix()
    glTranslatef(0, 0.02, 0)                           # pivot at mast base
    glRotatef(math.sin(t * 1.2) * 8.0, 0, 0, 1)        # swing around mast
    glColor3f(0.95, 0.92, 0.8)
    # DRAWS: the sail (swings around the mast). COLOUR: cream white
    glBegin(GL_TRIANGLES)
    glVertex2f(0.006, 0.01)
    glVertex2f(0.006, 0.14)
    glVertex2f(0.1, 0.01)
    glEnd()
    glPopMatrix()

    glPopMatrix()


# ---------------------------------------------------------------------------
#  ADAPTER + BOAT CONTROLS  -  written by Claude, NOT Andrew's code.
#  Andrew drew everything in tiny units (0.25 = a palm trunk, 0.28 = a boat).
#  The project world is 1000 x 600 pixels, so the adapter just scales his
#  functions up (glScalef) and places them. His functions above are untouched.
# ---------------------------------------------------------------------------
UNIT = 480.0            # 1 of Andrew's units = 480 world pixels
BOAT_WATER_Y = 64.0     # boat sits on the Nile surface (Mark's NILE_Y = 66)


# >> Scales Andrew's palm to the world and puts it at (x, y).
def place_palm(x, y, h, phase):
    """Draw Andrew's palm with its trunk h pixels tall, standing at world (x, y)."""
    k = UNIT * h / 120.0                      # his trunk is 0.25 units -> 0.25 * UNIT = 120 px
    glPushMatrix()
    glScalef(k, k, 1)
    draw_palm(x / k, y / k, S.t + phase)
    glPopMatrix()


# >> Scales Andrew's boat to the world and puts it on the river.
def place_boat():
    """Draw Andrew's boat at the boat's current position / direction."""
    glPushMatrix()
    glScalef(UNIT, UNIT, 1)
    draw_boat(S.boat_x / UNIT, BOAT_WATER_Y / UNIT, S.boat_dir, S.t)
    glPopMatrix()


# ---------------------------------------------------------------------------
#  BOAT CONTROLS (J / L keys + movement) - written by Claude, NOT Andrew's code.
# ---------------------------------------------------------------------------

# >> Moves the boat with J / L, or drifts slowly; bounces at the edges.
def update_boat(dts):
    """Boat moves with J / L keys, otherwise drifts slowly. dts = dt * speed."""
    if S.key_bl:
        vel, S.boat_dir = -140, -1.0
    elif S.key_br:
        vel, S.boat_dir = 140, 1.0
    else:
        vel = S.boat_dir * 15
    S.boat_x += vel * dts
    if S.boat_x < 70:
        S.boat_x, S.boat_dir = 70, 1.0
    if S.boat_x > 930:
        S.boat_x, S.boat_dir = 930, -1.0


# >> J / L pressed: start steering the boat.
def andrew_keys(k):
    """Keys that belong to the boat part: J / L pressed."""
    if k in "jJ":
        S.key_bl = True
    elif k in "lL":
        S.key_br = True


# >> J / L released: stop steering.
def andrew_keys_up(k):
    """J / L released."""
    if k in "jJ":
        S.key_bl = False
    elif k in "lL":
        S.key_br = False


##############  END OF PART 4  -  ANDREW  ##############


##########################################################################
###  PART 5  -  PETER RAAFAT                                             ###
###  Player bird (arrows / click-to-fly, flapping wing) + flock birds + mouse / arrow-key input  ###
###  STATUS: RECEIVED from Peter Raafat - this is his own code (only small fixes to fit the project).  ###
###  Everything of this part lives ONLY between START and END.           ###
##########################################################################
##############  START OF PART 5  -  PETER RAAFAT  ##############


# >> Small background bird with flapping wings.
def draw_ambient_bird(b):
    flap = math.sin(b[3]) * 30
    glPushMatrix()
    glTranslatef(b[0], b[1], 0)
    glColor3f(0.12, 0.12, 0.16)
    glLineWidth(2)
    for s in (-1, 1):
        glPushMatrix()
        glScalef(s, 1, 1)
        glRotatef(flap, 0, 0, 1)
        # DRAWS: the inner part of the wing. COLOUR: dark grey
        glBegin(GL_LINES); glVertex2f(0, 0); glVertex2f(12, 0); glEnd()
        glTranslatef(12, 0, 0)
        glRotatef(-flap * 0.8, 0, 0, 1)
        # DRAWS: the outer part of the wing
        glBegin(GL_LINES); glVertex2f(0, 0); glVertex2f(9, -3); glEnd()
        glPopMatrix()
    glPopMatrix()


# >> The player's bird: body, head, beak, tail and flapping wing.
def draw_bird():
    """PART 5 - Peter Raafat: player-controlled bird (arrows / left-click).
    His original drawing code, drawn in the shared 1000x600 world with
    translate + scale + flip, and the wing as a child matrix."""
    glPushMatrix()
    glTranslatef(S.pb_x, S.pb_y, 0)
    glScalef(26 * S.pb_face, 26, 1)          # 26 px per bird unit; flip when facing left
    # Body
    glColor3f(0.55, 0.3, 0.15)
    # DRAWS: the body. COLOUR: brown
    glBegin(GL_TRIANGLE_FAN)
    glVertex2f(0, 0)
    for i in range(31):
        a = i * 2 * PI / 30
        glVertex2f(.8 * math.cos(a), .35 * math.sin(a))
    glEnd()
    # Head
    glPushMatrix()
    glTranslatef(.65, .2, 0)
    glColor3f(.7, .4, .2)
    # DRAWS: the head. COLOUR: lighter brown
    glBegin(GL_TRIANGLE_FAN)
    glVertex2f(0, 0)
    for i in range(21):
        a = i * 2 * PI / 20
        glVertex2f(.27 * math.cos(a), .27 * math.sin(a))
    glEnd()
    glPopMatrix()
    # Tail and beak
    glColor3f(.4, .2, .1)
    # DRAWS: the tail (dark brown) and the beak (orange)
    glBegin(GL_TRIANGLES)
    glVertex2f(-.6, .1); glVertex2f(-1.2, .4); glVertex2f(-1.1, -.2)
    glColor3f(1, .65, 0)
    glVertex2f(.85, .2); glVertex2f(1.2, .1); glVertex2f(.85, 0)
    glEnd()
    # Wing rotates around its joint
    glPushMatrix()
    glTranslatef(-.1, .2, 0)
    glRotatef(S.pb_wing, 0, 0, 1)
    glColor3f(.75, .45, .2)
    # DRAWS: the wing (light brown); it rotates to flap
    glBegin(GL_TRIANGLES)
    glVertex2f(0, 0); glVertex2f(-1.2, .5); glVertex2f(-.6, 1.2)
    glEnd()
    glPopMatrix()
    glPopMatrix()


# >> Moves the bird with arrows or toward the clicked point; flaps the wing.
def update_player_bird(dt):
    spd = 260 * dt
    dx = dy = 0.0
    if S.key_l: dx -= spd
    if S.key_r: dx += spd
    if S.key_u: dy += spd
    if S.key_d: dy -= spd
    S.pb_x += dx; S.pb_y += dy
    if S.pb_target:                                        # fly to clicked point
        tx, ty = S.pb_target
        ddx, ddy = tx - S.pb_x, ty - S.pb_y
        d = math.hypot(ddx, ddy)
        if d <= spd:
            S.pb_x, S.pb_y, S.pb_target = tx, ty, None
        elif d:
            S.pb_x += ddx / d * spd; S.pb_y += ddy / d * spd
            dx = ddx
    if dx > 0: S.pb_face = 1.0
    elif dx < 0: S.pb_face = -1.0
    S.pb_x = clampf(S.pb_x, 35, W - 35)
    S.pb_y = clampf(S.pb_y, 25, H - 25)
    S.pb_wing += S.pb_dir * 140 * dt                       # wing flap
    if abs(S.pb_wing) >= 35:
        S.pb_wing = 35.0 if S.pb_wing > 0 else -35.0
        S.pb_dir *= -1


# >> Moves the background birds and wraps them around.
def update_ambient_birds(dts):
    """Flock birds in the background (team-leader extra). dts = dt * speed."""
    for i, b in enumerate(S.birds):
        b[0] += b[2] * dts
        b[3] += 9 * dts
        b[1] += math.sin(S.t + i) * 0.3
        if b[0] > W + 30:
            b[0] = -30


# >> Arrow key pressed: remember it.
def special(k, x, y):
    if k == GLUT_KEY_LEFT:
        S.key_l = True
    if k == GLUT_KEY_RIGHT:
        S.key_r = True
    if k == GLUT_KEY_UP:
        S.key_u = True
    if k == GLUT_KEY_DOWN:
        S.key_d = True


# >> Arrow key released: forget it.
def special_up(k, x, y):
    if k == GLUT_KEY_LEFT:
        S.key_l = False
    if k == GLUT_KEY_RIGHT:
        S.key_r = False
    if k == GLUT_KEY_UP:
        S.key_u = False
    if k == GLUT_KEY_DOWN:
        S.key_d = False


# >> Left click: bird flies there. Right click: add a background bird.
def mouse(btn, state, x, y):
    if state != GLUT_DOWN:
        return
    wx = (x - S.vp_x) / S.vp_s
    wy = (S.win_h - y - S.vp_y) / S.vp_s
    if btn == GLUT_LEFT_BUTTON:
        S.pb_target = (wx, wy)                             # player bird flies there
    elif btn == GLUT_RIGHT_BUTTON and len(S.birds) < 20:
        S.birds.append([wx, wy, 40 + random.random() * 30, random.random() * 6])


##############  END OF PART 5  -  PETER RAAFAT  ##############


##########################################################################
###  PART 6  -  PETER EMAD  (engine)                                     ###
###  Window / game loop (timer -> update -> display -> swap buffers), orthographic projection,  ###
###  HUD text, time keys (Space, D, N, A, +/-, R), drawing order (painter's algorithm).  ###
###  STATUS: RECEIVED (Peter Emad = team leader)                         ###
##########################################################################
##############  START OF PART 6 (engine)  ##############


# >> Writes the help text and speed on screen.
def draw_hud():
    glColor4f(1, 1, 1, 0.9)
    # DRAWS: the help text. COLOUR: white
    text(10, H - 18, "Egyptian Scene  |  SPACE pause  D day  N night  A auto-cycle  +/- speed  J/L: boat")
    text(10, H - 34, "Arrows: fly bird   Left click: bird goes there   Right click: flock bird   C: cloud   R: reset")
    extra = ("[PAUSED] " if S.paused else "") + ("" if S.auto else "[manual time]")
    text(10, H - 50, "Speed x%.2f %s" % (S.speed, extra))


# >> Draws the whole scene, far to near, then swaps buffers.
def display():
    glClear(GL_COLOR_BUFFER_BIT)
    glLoadIdentity()
    # Painter's algorithm: far things first, near things last.
    draw_sky()                                       # PART 1  Bernardo
    draw_stars()                                     # PART 1
    draw_sun(*sun_position(S.tod))                   # PART 1
    draw_moon(*moon_position(S.tod))                 # PART 1
    for c in S.clouds:                               # PART 1
        draw_cloud(c[0], c[1], c[2])
    draw_pyramid(300, 222, 200, 150)                 # PART 2  Mark
    draw_pyramid(560, 222, 280, 210)                 # PART 2
    draw_pyramid(790, 222, 150, 110)                 # PART 2
    draw_ground()                                    # PART 2
    place_palm(60, 118, 120, 0)                       # PART 4  Andrew
    place_palm(930, 120, 140, 2)                      # PART 4
    place_palm(880, 105, 95, 4)                       # PART 4
    for i in range(3):                               # PART 3  Peter Ibrahim: caravan wraps around
        x = math.fmod(S.t * 35 - i * 130 + 2800, 1400) - 250
        draw_camel(x, 195 - i * 6, 1.0 - i * 0.04, S.t * 4 - i, i == 0)   # y = body centre (his camel's feet hang ~62 px below)
    draw_nile()                                      # PART 2
    place_boat()                                      # PART 4
    for b in S.birds:                                # PART 5  Peter Raafat
        draw_ambient_bird(b)
    draw_bird()                                      # PART 5  (player bird)
    draw_hud()                                       # PART 6  Peter Emad
    glutSwapBuffers()                                # double buffering: show the finished frame


# >> Advances time, day/night and all moving objects each frame.
def update(dt):
    if not S.paused:
        S.t += dt * S.speed
        if S.auto:
            S.tod += dt * S.speed / 60.0             # one full day = 60 seconds
        dts = dt * S.speed
        update_clouds(dts)                           # PART 1  Bernardo
        update_boat(dts)                             # PART 4  Andrew
        update_player_bird(dts)                      # PART 5  Peter Raafat
        update_ambient_birds(dts)                    # PART 5
    S.light = day_light(S.tod)                       # PART 1 maths -> brightness used by C()


# >> Game loop: measures dt, updates, redraws, repeats every 16 ms.
def timer(_):
    now = glutGet(GLUT_ELAPSED_TIME)
    dt = min((now - S.last_ms) / 1000.0, 0.1)
    S.last_ms = now
    update(dt)
    glutPostRedisplay()
    glutTimerFunc(16, timer, 0)


# >> Handles window resize and sets the 2D orthographic view.
def reshape(w, h):
    S.win_w, S.win_h = w, max(h, 1)
    S.vp_s = min(w / W, S.win_h / H)
    vw, vh = int(W * S.vp_s), int(H * S.vp_s)
    S.vp_x, S.vp_y = (w - vw) / 2.0, (S.win_h - vh) / 2.0
    glViewport(int(S.vp_x), int(S.vp_y), vw, vh)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluOrtho2D(0, W, 0, H)                                 # orthographic projection
    glMatrixMode(GL_MODELVIEW)


# >> Puts everything back to its starting state.
def reset_scene():
    S.t, S.tod, S.speed = 0.0, 0.10, 1.0             # PART 6  Peter Emad: time
    S.paused, S.auto = False, True
    S.clouds = [[100, 480, 1.0, 12], [450, 530, 1.3, 8], [780, 455, 0.8, 15]]   # PART 1  Bernardo
    S.boat_x, S.boat_dir = 300.0, 1.0                # PART 4  Andrew
    S.key_bl = S.key_br = False
    S.pb_x, S.pb_y, S.pb_face, S.pb_wing, S.pb_dir, S.pb_target = 500.0, 400.0, 1.0, 0.0, 1, None   # PART 5  Peter Raafat
    S.key_l = S.key_r = S.key_u = S.key_d = False
    S.birds = [[100.0 + i * 70, 400.0 + (i % 2) * 25 + i * 8, 45.0, float(i)] for i in range(4)]


# >> Normal keys: pause, day, night, speed, reset, quit (+ cloud and boat keys).
def keyboard(key, x, y):
    k = key.decode("latin-1") if isinstance(key, bytes) else key
    # ---- PART 6  Peter Emad: time / engine keys ----
    if k == "\x1b":
        sys.exit(0)
    elif k == " ":
        S.paused = not S.paused
    elif k in "dD":
        S.auto, S.tod = False, 0.25                  # noon
    elif k in "nN":
        S.auto, S.tod = False, 0.75                  # midnight
    elif k in "aA":
        S.auto = not S.auto
    elif k in "+=":
        S.speed = min(S.speed + 0.25, 4.0)
    elif k in "-_":
        S.speed = max(S.speed - 0.25, 0.25)
    elif k in "rR":
        reset_scene()
    # ---- keys that belong to other parts ----
    bernardo_keys(k)                                 # PART 1: C = cloud
    andrew_keys(k)                                   # PART 4: J / L = boat


# >> Normal key released (stops the boat).
def keyboard_up(key, x, y):
    k = key.decode("latin-1") if isinstance(key, bytes) else key
    andrew_keys_up(k)                                # PART 4: J / L released


# >> Creates the window, registers the callbacks, starts the loop.
def main():
    glutInit(sys.argv)
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB)
    glutInitWindowSize(1000, 600)
    glutCreateWindow(b"Egyptian Scene - OpenGL Course Project")
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    glEnable(GL_LINE_SMOOTH)
    glEnable(GL_POINT_SMOOTH)
    glShadeModel(GL_SMOOTH)
    random.seed(7)
    reset_scene()
    glutDisplayFunc(display)
    glutReshapeFunc(reshape)
    glutKeyboardFunc(keyboard)
    glutKeyboardUpFunc(keyboard_up)
    glutSpecialFunc(special)
    glutSpecialUpFunc(special_up)
    glutMouseFunc(mouse)
    S.last_ms = glutGet(GLUT_ELAPSED_TIME)
    glutTimerFunc(16, timer, 0)
    glutMainLoop()


##############  END OF PART 6 (engine)  ##############


if __name__ == "__main__":
    main()
