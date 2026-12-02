
import math
import random
import sys

from OpenGL.GL import *
from OpenGL.GLU import *
from OpenGL.GLUT import *

W, H = 1000.0, 600.0          # virtual world size: x 0..1000, y 0..600
PI = math.pi


# ------------------------------- shared state -------------------------------
class State:
    t = 0.0                   # shared animation time (seconds * speed)
    tod = 0.10                # time of day: 0 = sunrise, 0.25 = noon, 0.5 = sunset, 0.75 = midnight
    speed = 1.0
    light = 1.0               # daylight amount: 0 (night) .. 1 (day)
    sinA = 1.0                # sin of sun angle (also used for sunrise/sunset tint)
    paused = False
    auto = True               # automatic day/night cycle
    win_w, win_h = 1000, 600
    vp_x = vp_y = 0.0         # letterbox viewport offset (pixels)
    vp_s = 1.0                # pixels per world unit
    last_ms = 0
    clouds = [[100, 480, 1.0, 12], [450, 530, 1.3, 8], [780, 455, 0.8, 15]]   # x, y, scale, speed
    # ---- Part 5 (Peter Raafat): player bird ----
    key_l = key_r = key_u = key_d = False
    pb_x, pb_y = 500.0, 400.0
    pb_face = 1.0
    pb_wing = 0.0
    pb_dir = 1
    pb_target = None


S = State()


# ------------------------------- helpers ------------------------------------
def clampf(v, a, b):
    return a if v < a else (b if v > b else v)


def mixf(a, b, t):
    """Linear interpolation: t=0 -> a, t=1 -> b."""
    return a + (b - a) * t


def C(r, g, b):
    """Colour that gets darker and bluer at night (everyone uses this for scenery)."""
    s = 0.30 + 0.70 * S.light
    glColor3f(r * s * (0.70 + 0.30 * S.light),
              g * s * (0.78 + 0.22 * S.light), b * s)


def CA(r, g, b, a=1.0):
    """Raw colour with alpha (NOT darkened at night)."""
    glColor4f(r, g, b, a)


def circle(cx, cy, r, seg=32):
    glBegin(GL_TRIANGLE_FAN)
    glVertex2f(cx, cy)
    for i in range(seg + 1):
        a = 2 * PI * i / seg
        glVertex2f(cx + r * math.cos(a), cy + r * math.sin(a))
    glEnd()


def rect(x, y, w, h):
    glBegin(GL_QUADS)
    glVertex2f(x, y); glVertex2f(x + w, y)
    glVertex2f(x + w, y + h); glVertex2f(x, y + h)
    glEnd()


def text(x, y, s):
    glRasterPos2f(x, y)
    for ch in s:
        glutBitmapCharacter(GLUT_BITMAP_HELVETICA_12, ord(ch))


# ============================================================================
#  PART 1 - Bernardo : SKY, SUN, MOON, STARS, CLOUDS   (+ day/night maths)
#  Uses CA(r, g, b, a) = raw colour with alpha: these objects compute their own
#  brightness from S.light, so they must NOT be darkened a second time by C().
# ============================================================================
HORIZON_Y = H * 0.30
ORBIT_RX = W * 0.58
ORBIT_RY = H * 0.62
ORBIT_CX = W * 0.5


def lerp(a, b, t):
    """Linear interpolation: t=0 -> a, t=1 -> b."""
    return a + (b - a) * t


def mix(c1, c2, t):
    """Mix two RGB colors."""
    return (lerp(c1[0], c2[0], t), lerp(c1[1], c2[1], t), lerp(c1[2], c2[2], t))


def smoothstep(e0, e1, x):
    """0 below e0, 1 above e1, smooth S-curve in between."""
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def _orbit(angle):
    x = ORBIT_CX - ORBIT_RX * math.cos(angle)
    y = HORIZON_Y + ORBIT_RY * math.sin(angle)
    return x, y


def sun_position(tod):
    return _orbit(tod * 2 * math.pi)


def moon_position(tod):
    return _orbit(tod * 2 * math.pi + math.pi)


def sun_height(tod=None):
    """sin(angle): +1 = sun at the top, 0 = on the horizon, -1 = underground."""
    if tod is None:
        tod = S.tod
    return math.sin(tod * 2 * math.pi)


def day_light(tod):
    """Brightness from the sun's height: 0 = night, 1 = day.
    Starts rising a little before the sun touches the horizon (dawn)."""
    return smoothstep(-0.15, 0.35, sun_height(tod))


def sunset_tint():
    """How 'orange' the sky is: 1 when the sun is on the horizon
    (sunrise or sunset), fading to 0 when it is high or deep below."""
    return max(0.0, 1.0 - abs(sun_height() - 0.02) / 0.35)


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

    glBegin(GL_QUADS)                                 # vertex colours -> smooth gradient
    CA(*hor); glVertex2f(0, 0)
    CA(*hor); glVertex2f(W, 0)
    CA(*top); glVertex2f(W, H)
    CA(*top); glVertex2f(0, H)
    glEnd()


_rng = random.Random(7)
STARS = [(_rng.uniform(0, W), _rng.uniform(H * 0.35, H), _rng.uniform(1.5, 3.5),
          _rng.uniform(0, 6.28)) for _ in range(120)]   # x, y, size, phase


def draw_stars():
    visibility = max(0.0, 1.0 - S.light * 1.8)
    if visibility <= 0.01:
        return
    for (x, y, size, phase) in STARS:
        twinkle = 0.6 + 0.4 * math.sin(S.t * 2.0 + phase)
        glPointSize(size)
        glBegin(GL_POINTS)
        CA(1.0, 1.0, 0.9, visibility * twinkle)
        glVertex2f(x, y)
        glEnd()


def draw_sun(x, y):
    if y < HORIZON_Y - 130:
        return                                         # underground, skip

    tint = sunset_tint()
    core = mix((1.0, 0.95, 0.5), (1.0, 0.45, 0.12), tint)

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
        glBegin(GL_TRIANGLES)
        glVertex2f(-6, 42)
        glVertex2f(6, 42)
        glVertex2f(0, 80)
        glEnd()
        glPopMatrix()
    glPopMatrix()

    CA(core[0], core[1], core[2], 1.0)                 # core disc
    circle(x, y, 38)


def draw_moon(x, y):
    if y < HORIZON_Y - 100:
        return

    CA(0.85, 0.9, 1.0, 0.12); circle(x, y, 75)         # outer glow
    CA(0.85, 0.9, 1.0, 0.18); circle(x, y, 55)         # inner glow
    CA(0.93, 0.94, 0.88, 1.0); circle(x, y, 34)        # moon body

    CA(0.70, 0.72, 0.70, 0.7)                          # craters
    for dx, dy, r in [(-10, 8, 7), (11, -6, 5), (-3, -14, 4), (12, 12, 3)]:
        circle(x + dx, y + dy, r)


def draw_cloud(x, y, scale=1.0):
    base = mix((0.25, 0.28, 0.38), (1.0, 1.0, 1.0), S.light)
    base = mix(base, (1.0, 0.75, 0.6), sunset_tint() * 0.6)

    glPushMatrix()
    glTranslatef(x, y, 0)
    glScalef(scale, scale, 1)
    CA(base[0], base[1], base[2], 0.85)
    for dx, dy, r in [(0, 0, 30), (32, 8, 36), (68, 0, 30), (34, -8, 32), (-22, -6, 22), (92, -6, 22)]:
        circle(dx, dy, r)
    glPopMatrix()


# ------------------------------- day / night logic --------------------------
def update_day_night():
    """tod (0..1) -> light.  Brightness comes from Bernardo's day_light(tod)."""
    S.sinA = sun_height(S.tod)
    S.light = day_light(S.tod)


# ------------------------------- PART 5: Peter Raafat's bird ----------------
def draw_bird():
    """PART 5 - Peter Raafat: player-controlled bird (arrows / left-click).
    His original drawing code, drawn in the shared 1000x600 world with
    translate + scale + flip, and the wing as a child matrix."""
    glPushMatrix()
    glTranslatef(S.pb_x, S.pb_y, 0)
    glScalef(26 * S.pb_face, 26, 1)          # 26 px per bird unit; flip when facing left
    # Body
    glColor3f(0.55, 0.3, 0.15)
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
    glBegin(GL_TRIANGLE_FAN)
    glVertex2f(0, 0)
    for i in range(21):
        a = i * 2 * PI / 20
        glVertex2f(.27 * math.cos(a), .27 * math.sin(a))
    glEnd()
    glPopMatrix()
    # Tail and beak
    glColor3f(.4, .2, .1)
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
    glBegin(GL_TRIANGLES)
    glVertex2f(0, 0); glVertex2f(-1.2, .5); glVertex2f(-.6, 1.2)
    glEnd()
    glPopMatrix()
    glPopMatrix()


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


# ------------------------------- HUD ----------------------------------------
def draw_hud():
    glColor4f(1, 1, 1, 0.9)
    text(10, H - 18, "Egyptian Scene  |  SPACE pause  D day  N night  A auto-cycle  +/- speed  |  Arrows: bird  Click: go to point")
    extra = ("[PAUSED] " if S.paused else "") + ("" if S.auto else "[manual time]")
    text(10, H - 34, "Speed x%.2f %s   light=%.2f" % (S.speed, extra, S.light))


# ------------------------------- engine -------------------------------------
def display():
    glClear(GL_COLOR_BUFFER_BIT)
    glLoadIdentity()
    # Drawing order = painter's algorithm: far things first, near things last.
    draw_sky()                               # Part 1 (Bernardo)
    draw_stars()
    draw_sun(*sun_position(S.tod))
    draw_moon(*moon_position(S.tod))
    for c in S.clouds:
        draw_cloud(c[0], c[1], c[2])
    placeholder_ground_and_pyramid()
    placeholder_nile()
    draw_bird()                              # Part 5
    draw_hud()
    glutSwapBuffers()                        # double buffering: show finished frame


def update(dt):
    if not S.paused:
        S.t += dt * S.speed
        if S.auto:
            S.tod += dt * S.speed / 60.0     # one full day = 60 seconds
        update_player_bird(dt * S.speed)     # Part 5
        for c in S.clouds:                   # clouds drift right and wrap around
            c[0] += c[3] * dt * S.speed
            if c[0] > W + 120:
                c[0] = -150
    update_day_night()


def timer(_):
    now = glutGet(GLUT_ELAPSED_TIME)
    dt = min((now - S.last_ms) / 1000.0, 0.1)    # dt = real seconds since last frame
    S.last_ms = now                               # (makes speed independent of PC speed)
    update(dt)
    glutPostRedisplay()
    glutTimerFunc(16, timer, 0)              # ~60 frames per second


def reshape(w, h):
    S.win_w, S.win_h = w, max(h, 1)
    S.vp_s = min(w / W, S.win_h / H)         # keep the 1000x600 aspect ratio (no stretching)
    vw, vh = int(W * S.vp_s), int(H * S.vp_s)
    S.vp_x, S.vp_y = (w - vw) / 2.0, (S.win_h - vh) / 2.0
    glViewport(int(S.vp_x), int(S.vp_y), vw, vh)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluOrtho2D(0, W, 0, H)                   # orthographic projection (2D project)
    glMatrixMode(GL_MODELVIEW)


def reset_scene():
    S.t, S.tod, S.speed = 0.0, 0.10, 1.0
    S.paused, S.auto = False, True
    S.pb_x, S.pb_y, S.pb_face, S.pb_wing, S.pb_dir, S.pb_target = 500.0, 400.0, 1.0, 0.0, 1, None
    S.key_l = S.key_r = S.key_u = S.key_d = False


def keyboard(key, x, y):
    k = key.decode("latin-1") if isinstance(key, bytes) else key
    if k == "\x1b":
        sys.exit(0)
    elif k == " ":
        S.paused = not S.paused
    elif k in "dD":
        S.auto, S.tod = False, 0.25          # noon
    elif k in "nN":
        S.auto, S.tod = False, 0.75          # midnight
    elif k in "aA":
        S.auto = not S.auto
    elif k in "+=":
        S.speed = min(S.speed + 0.25, 4.0)
    elif k in "-_":
        S.speed = max(S.speed - 0.25, 0.25)
    elif k in "rR":
        reset_scene()


def special(k, x, y):
    if k == GLUT_KEY_LEFT: S.key_l = True
    if k == GLUT_KEY_RIGHT: S.key_r = True
    if k == GLUT_KEY_UP: S.key_u = True
    if k == GLUT_KEY_DOWN: S.key_d = True


def special_up(k, x, y):
    if k == GLUT_KEY_LEFT: S.key_l = False
    if k == GLUT_KEY_RIGHT: S.key_r = False
    if k == GLUT_KEY_UP: S.key_u = False
    if k == GLUT_KEY_DOWN: S.key_d = False


def mouse(btn, state, x, y):
    if btn == GLUT_LEFT_BUTTON and state == GLUT_DOWN:
        wx = (x - S.vp_x) / S.vp_s                   # pixels -> world coordinates
        wy = (S.win_h - y - S.vp_y) / S.vp_s
        S.pb_target = (wx, wy)


def main():
    glutInit(sys.argv)
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB)      # GLUT_DOUBLE = double buffering
    glutInitWindowSize(1000, 600)
    glutCreateWindow(b"Parts 1 + 5 + 6")
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    glEnable(GL_LINE_SMOOTH)
    glShadeModel(GL_SMOOTH)
    reset_scene()
    glutDisplayFunc(display)
    glutReshapeFunc(reshape)
    glutKeyboardFunc(keyboard)
    glutSpecialFunc(special)
    glutSpecialUpFunc(special_up)
    glutMouseFunc(mouse)
    S.last_ms = glutGet(GLUT_ELAPSED_TIME)
    glutTimerFunc(16, timer, 0)
    glutMainLoop()


# ============================================================================
#  PLACEHOLDERS - only so this file runs alone. DELETE when merging into main.py;
#  the real functions (draw_pyramid, draw_ground, draw_nile, camels, boat ...)
#  belong to Mark, Peter Ibrahim and Andrew.
# ============================================================================
def placeholder_ground_and_pyramid():
    C(0.9, 0.75, 0.45); rect(0, 100, W, 120)
    glBegin(GL_TRIANGLES)
    C(0.98, 0.85, 0.55); glVertex2f(500, 222 + 160)
    C(0.80, 0.62, 0.35); glVertex2f(380, 222); glVertex2f(620, 222)
    glEnd()


def placeholder_nile():
    C(0.15, 0.5, 0.75); rect(0, 0, W, 100)


if __name__ == "__main__":
    main()
