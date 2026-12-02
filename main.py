import math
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


# ------------------------------- day / night logic --------------------------
def update_day_night():
    """tod (0..1) -> angle -> sinA -> light.  light is read by C() and the sky."""
    S.sinA = math.sin(S.tod * 2 * PI)
    S.light = clampf(0.5 + S.sinA * 1.6, 0, 1)


def sun_position():
    a = S.tod * 2 * PI                       # sun moves on a big arc over the pyramids
    return 500 + 430 * math.cos(a), 200 + 380 * math.sin(a)


def moon_position():
    a = S.tod * 2 * PI + PI                  # moon is always opposite the sun
    return 500 + 430 * math.cos(a), 200 + 380 * math.sin(a)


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
    placeholder_sky()
    sx, sy = sun_position()
    mx, my = moon_position()
    if sy > -80:
        placeholder_sun(sx, sy)
    if my > -50:
        placeholder_moon(mx, my)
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
    glutCreateWindow(b"Parts 5 + 6 - Engine + Bird")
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
#  the real functions (draw_sky, draw_sun, draw_moon, draw_pyramid, draw_ground,
#  draw_nile ...) belong to Bernardo and Mark.
# ============================================================================
def placeholder_sky():
    d = S.light
    glBegin(GL_QUADS)
    glColor3f(mixf(0.08, 0.70, d), mixf(0.10, 0.85, d), mixf(0.25, 1.0, d))
    glVertex2f(0, 220); glVertex2f(W, 220)
    glColor3f(mixf(0.02, 0.25, d), mixf(0.03, 0.55, d), mixf(0.12, 0.95, d))
    glVertex2f(W, H); glVertex2f(0, H)
    glEnd()


def placeholder_sun(x, y):
    glColor3f(1.0, 0.9, 0.3); circle(x, y, 38)


def placeholder_moon(x, y):
    glColor3f(0.92, 0.94, 0.85); circle(x, y, 30)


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
