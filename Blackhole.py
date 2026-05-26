import sys
import math
import random
import time as _time
from OpenGL.GL   import *
from OpenGL.GLU  import *
from OpenGL.GLUT import *

W, H        = 960, 720
cam_yaw     = 0.0        
cam_pitch   = 15.0       
cam_dist    = 3.5       

bh_mass       = 1.0      
disk_tilt     = 15.0     
disk_rot      = 0.0     

show_disk     = True
show_jets     = True
show_lensing  = True
show_particles= True
show_fog      = True

pulse_active  = False
pulse_t       = 0.0      
PULSE_DUR     = 1.2

sim_time   = 0.0
last_frame = 0.0

class Particle:
    __slots__ = ('x','y','z','vx','vy','vz',
                 'r','g','b','a','size','life','max_life')
    def __init__(self,x,y,z,vx,vy,vz,r,g,b,a,size,life):
        self.x=x; self.y=y; self.z=z
        self.vx=vx; self.vy=vy; self.vz=vz
        self.r=r; self.g=g; self.b=b; self.a=a
        self.size=size; self.life=life; self.max_life=life
    def update(self,dt):
        self.x+=self.vx*dt; self.y+=self.vy*dt; self.z+=self.vz*dt
        self.life-=dt
        self.a = max(0.0, self.life/self.max_life)

particles = []

def spawn_accretion_particles(count=6):
    """Spawn new particles spiralling in from the disk."""
    for _ in range(count):
        angle  = random.uniform(0, 2*math.pi)
        r_dist = random.uniform(0.6, 1.6) * bh_mass
        x =  r_dist * math.cos(angle)
        y =  r_dist * math.sin(angle) * 0.18   
        z =  random.uniform(-0.04, 0.04) * bh_mass
        spd     = random.uniform(0.15, 0.45)
        inward  = random.uniform(0.04, 0.12)
        vx = (-math.sin(angle)*spd - math.cos(angle)*inward) * 0.7
        vy = ( math.cos(angle)*spd*0.18 - math.sin(angle)*inward*0.18)
        vz = random.uniform(-0.02, 0.02)
        heat = random.random()
        if   heat > 0.75: col = (1.0, 1.0, 0.9)
        elif heat > 0.45: col = (1.0, 0.65, 0.2)
        elif heat > 0.20: col = (1.0, 0.35, 0.05)
        else:              col = (0.7, 0.15, 0.02)
        particles.append(Particle(
            x,y,z, vx,vy,vz,
            *col, random.uniform(0.6,1.0),
            random.uniform(2.0,4.5),
            random.uniform(1.8,4.0)
        ))

def spawn_shockwave_particles():
    """Radial burst from the event horizon on SPACE."""
    for _ in range(500):
        theta = random.uniform(0, 2*math.pi)
        phi   = random.uniform(0, math.pi)
        spd   = random.uniform(0.6, 2.8)
        vx = spd*math.sin(phi)*math.cos(theta)
        vy = spd*math.sin(phi)*math.sin(theta)
        vz = spd*math.cos(phi)
        t  = random.random()
        col = (1.0, 0.5+0.5*t, 0.1*t)
        particles.append(Particle(
            0,0,0, vx,vy,vz,
            *col, 1.0,
            random.uniform(2,5),
            random.uniform(0.8, 2.5)
        ))

random.seed(7)
BG_STARS = []
for _ in range(2200):
    th = random.uniform(0, 2*math.pi)
    ph = math.acos(random.uniform(-1,1))
    rd = random.uniform(9,13)
    roll = random.random()
    if   roll < 0.55: col = (1.0,0.95,0.8)
    elif roll < 0.78: col = (1.0,0.7,0.4)
    elif roll < 0.90: col = (1.0,1.0,1.0)
    elif roll < 0.97: col = (0.8,0.9,1.0)
    else:              col = (0.55,0.65,1.0)
    sz = random.choices([1.0,1.5,2.5,3.5],[55,28,13,4])[0]
    BG_STARS.append((
        rd*math.sin(ph)*math.cos(th),
        rd*math.sin(ph)*math.sin(th),
        rd*math.cos(ph),
        *col, sz
    ))


def draw_circle(r, segs=72):
    glBegin(GL_LINE_LOOP)
    for i in range(segs):
        a = 2*math.pi*i/segs
        glVertex3f(r*math.cos(a), r*math.sin(a), 0.0)
    glEnd()

def glow_sphere(radius, r,g,b, layers=7):
    glPushAttrib(GL_ALL_ATTRIB_BITS)
    glDisable(GL_LIGHTING)
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE)
    glDepthMask(GL_FALSE)
    q = gluNewQuadric()
    for i in range(layers):
        t = i/(layers-1)
        alpha = (1.0-t)*0.55 + 0.03
        glColor4f(r,g,b,alpha)
        gluSphere(q, radius*(1.0+t*1.8), 28,14)
    gluDeleteQuadric(q)
    glDepthMask(GL_TRUE)
    glPopAttrib()

def solid_black_sphere(radius):
    glPushAttrib(GL_ALL_ATTRIB_BITS)
    glDisable(GL_LIGHTING)
    glDisable(GL_BLEND)
    glColor3f(0,0,0)
    q = gluNewQuadric()
    gluSphere(q, radius, 32,16)
    gluDeleteQuadric(q)
    glPopAttrib()

def draw_accretion_disk():
    inner = 0.20 * bh_mass
    outer = 0.72 * bh_mass
    rings = 14
    segs  = 128

    glPushAttrib(GL_ALL_ATTRIB_BITS)
    glDisable(GL_LIGHTING)
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE)
    glDepthMask(GL_FALSE)
    glPushMatrix()
    glRotatef(disk_tilt, 1,0,0)
    glRotatef(disk_rot,  0,0,1)

    for ring in range(rings):
        ti = ring/rings
        to = (ring+1)/rings
        ri = inner + (outer-inner)*ti
        ro = inner + (outer-inner)*to
        hi  = 1.0 - ti*0.75
        ho  = 1.0 - to*0.75
        ai  = (1.0-ti)*0.85 + 0.08
        ao  = (1.0-to)*0.85 + 0.03
        glBegin(GL_QUAD_STRIP)
        for seg in range(segs+1):
            a  = 2*math.pi*seg/segs
            ca = math.cos(a); sa = math.sin(a)
            glColor4f(min(1.0, hi*1.0+0.3),
                      min(1.0, hi*0.6+0.1),
                      hi*0.15, ai)
            glVertex3f(ri*ca, ri*sa, 0)
            glColor4f(min(1.0, ho*1.0+0.2),
                      min(1.0, ho*0.45),
                      ho*0.05, ao)
            glVertex3f(ro*ca, ro*sa, 0)
        glEnd()

    glPopMatrix()
    glDepthMask(GL_TRUE)
    glPopAttrib()

def draw_jets():
    length = 1.2 * bh_mass
    base_r = 0.035 * bh_mass

    glPushAttrib(GL_ALL_ATTRIB_BITS)
    glDisable(GL_LIGHTING)
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE)
    glDepthMask(GL_FALSE)

    q = gluNewQuadric()
    for direction in (1,-1):
        glPushMatrix()
        glRotatef(90*direction, 1,0,0)
        for layer in range(5):
            t = layer/4.0
            alpha = 0.55 - t*0.50
            # inner blue-white, outer fades purple
            glColor4f(0.5+0.2*(1-t), 0.65+0.2*(1-t), 1.0, alpha)
            gluCylinder(q, base_r*(1-t*0.85), 0.0, length*(0.7+t*0.5), 20,3)
        glPopMatrix()
    gluDeleteQuadric(q)
    glDepthMask(GL_TRUE)
    glPopAttrib()

def draw_lensing_rings():
    glPushAttrib(GL_ALL_ATTRIB_BITS)
    glDisable(GL_LIGHTING)
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE)
    glLineWidth(1.2)

    configs = [
        (0.235*bh_mass, 70,  0.7, 0.75, 1.6 * bh_mass, 0.7),
        (0.215*bh_mass, -70, 0.6, 0.72, 1.4 * bh_mass, 0.5),
        (0.255*bh_mass, 55,  0.8, 0.80, 1.3 * bh_mass, 0.35),
        (0.195*bh_mass, -55, 0.5, 0.65, 1.2 * bh_mass, 0.2),
        (0.27 *bh_mass, 40,  0.9, 0.82, 1.1 * bh_mass, 0.15),
    ]
    for (rad, tilt, r, g, scale, alpha) in configs:
        glColor4f(r, g, 0.15, alpha)
        glPushMatrix()
        glRotatef(tilt, 1,0,0)
        draw_circle(rad * scale)
        glPopMatrix()

    glPopAttrib()

def draw_hawking_glow(t_norm):
    """Faint bluish quantum glow just outside horizon — always on."""
    rad = 0.155 * bh_mass
    glPushAttrib(GL_ALL_ATTRIB_BITS)
    glDisable(GL_LIGHTING)
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE)
    glDepthMask(GL_FALSE)
    q = gluNewQuadric()
    flicker = 0.12 + 0.05*math.sin(sim_time*3.7)
    glColor4f(0.3, 0.55, 1.0, flicker)
    gluSphere(q, rad*1.35, 24,12)
    gluDeleteQuadric(q)
    glDepthMask(GL_TRUE)
    glPopAttrib()

def draw_pulse(t):
    """Expanding shockwave ring when SPACE pressed."""
    if not pulse_active:
        return
    progress = pulse_t / PULSE_DUR   # 0→1
    ease     = 1.0 - (1.0-progress)**2
    ring_r   = ease * 2.5 * bh_mass
    alpha    = (1.0-progress) * 0.9

    glPushAttrib(GL_ALL_ATTRIB_BITS)
    glDisable(GL_LIGHTING)
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE)
    glLineWidth(2.0)

    for layer in range(4):
        lr = ring_r * (1.0 + layer*0.04)
        la = alpha * (1.0 - layer*0.22)
        glColor4f(1.0, 0.7, 0.2, la)
        glPushMatrix()
        glRotatef(disk_tilt, 1,0,0)
        draw_circle(lr, segs=80)
        glPopMatrix()
        # also a sphere shell
        q = gluNewQuadric()
        gluQuadricDrawStyle(q, GLU_LINE)
        glColor4f(0.6, 0.4, 1.0, la*0.3)
        gluSphere(q, lr*0.9, 16,8)
        gluDeleteQuadric(q)

    glPopAttrib()

def draw_starfield():
    glPushAttrib(GL_ALL_ATTRIB_BITS)
    glDisable(GL_LIGHTING)
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE)
    glEnable(GL_POINT_SMOOTH)
    glDepthMask(GL_FALSE)
    groups = {}
    for s in BG_STARS:
        groups.setdefault(s[6],[]).append(s)
    for sz,grp in groups.items():
        glPointSize(sz)
        glBegin(GL_POINTS)
        for (x,y,z,r,g,b,_) in grp:
            glColor4f(r,g,b,0.88)
            glVertex3f(x,y,z)
        glEnd()
    glDepthMask(GL_TRUE)
    glPopAttrib()

def draw_particles_gl():
    if not particles:
        return
    glPushAttrib(GL_ALL_ATTRIB_BITS)
    glDisable(GL_LIGHTING)
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE)
    glEnable(GL_POINT_SMOOTH)
    glDepthMask(GL_FALSE)
    buckets = {}
    for p in particles:
        buckets.setdefault(round(p.size),[]).append(p)
    for sz,grp in buckets.items():
        glPointSize(float(sz))
        glBegin(GL_POINTS)
        for p in grp:
            glColor4f(p.r,p.g,p.b,p.a)
            glVertex3f(p.x,p.y,p.z)
        glEnd()
    glDepthMask(GL_TRUE)
    glPopAttrib()

def apply_fog():
    glEnable(GL_FOG)
    glFogi(GL_FOG_MODE, GL_EXP2)
    glFogfv(GL_FOG_COLOR,(GLfloat*4)(0.0,0.0,0.02,1.0))
    glFogf(GL_FOG_DENSITY, 0.12)
    glHint(GL_FOG_HINT, GL_NICEST)

def clear_fog():
    glDisable(GL_FOG)

def draw_string_hud(x,y,text,r=1,g=1,b=1,a=0.85):
    glColor4f(r,g,b,a)
    glRasterPos2f(x,y)
    for ch in text:
        glutBitmapCharacter(GLUT_BITMAP_8_BY_13, ord(ch))

def draw_hud():
    glPushAttrib(GL_ALL_ATTRIB_BITS)
    glDisable(GL_LIGHTING)
    glDisable(GL_DEPTH_TEST)
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA)

    glMatrixMode(GL_PROJECTION)
    glPushMatrix(); glLoadIdentity()
    glOrtho(0,W,0,H,-1,1)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix(); glLoadIdentity()

    pad = 14

    lines = [
        ("W/S",         "mass  +/-"),
        ("A/D",         "disk tilt +/-"),
        ("LEFT/RIGHT",  "orbit camera"),
        ("UP/DOWN",     "zoom"),
        ("Q/E",         "pitch view"),
        ("SPACE",       "shockwave pulse"),
        ("R",           "reset"),
        ("ESC",         "quit"),
    ]
    glColor4f(0,0,0,0.45)
    glBegin(GL_QUADS)
    glVertex2f(pad-4,   H-20-len(lines)*18-8)
    glVertex2f(220,     H-20-len(lines)*18-8)
    glVertex2f(220,     H-14)
    glVertex2f(pad-4,   H-14)
    glEnd()
    for i,(key,desc) in enumerate(lines):
        y = H - 30 - i*18
        draw_string_hud(pad,   y, key,  0.7,0.8,1.0)
        draw_string_hud(pad+96, y, desc, 0.55,0.55,0.55)

    toggles = [
        ("1", "Accretion disk",  show_disk),
        ("2", "Jet streams",     show_jets),
        ("3", "Lensing rings",   show_lensing),
        ("4", "Particle stream", show_particles),
        ("5", "Warp fog",        show_fog),
    ]
    rx = W - 195
    glColor4f(0,0,0,0.45)
    glBegin(GL_QUADS)
    glVertex2f(rx-4, H-14-len(toggles)*18-8)
    glVertex2f(W-pad,H-14-len(toggles)*18-8)
    glVertex2f(W-pad,H-14)
    glVertex2f(rx-4, H-14)
    glEnd()
    for i,(key,label,on) in enumerate(toggles):
        y = H-30-i*18
        draw_string_hud(rx,      y, f"[{key}]", 0.7,0.8,1.0)
        if on:
            draw_string_hud(rx+36, y, f"{label}", 0.9,1.0,0.6)
        else:
            draw_string_hud(rx+36, y, f"{label} (off)", 0.4,0.4,0.4)

    mass_label = f"Mass: {bh_mass:.2f}  |  Disk tilt: {disk_tilt:.0f} deg  |  Zoom: {cam_dist:.1f}"
    mx = W//2 - len(mass_label)*4
    glColor4f(0,0,0,0.4)
    glBegin(GL_QUADS)
    glVertex2f(mx-6,4); glVertex2f(mx+len(mass_label)*8+6,4)
    glVertex2f(mx+len(mass_label)*8+6,20); glVertex2f(mx-6,20)
    glEnd()
    draw_string_hud(mx, 7, mass_label, 1.0,0.9,0.5)

    title = "Black Hole Visualizer"
    tx = W//2 - len(title)*5
    draw_string_hud(tx, H-16, title, 1.0,0.65,0.1, 0.9)

    glMatrixMode(GL_PROJECTION); glPopMatrix()
    glMatrixMode(GL_MODELVIEW);  glPopMatrix()
    glPopAttrib()

def display():
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glLoadIdentity()

    cy = math.radians(cam_pitch)
    cx = math.radians(cam_yaw)
    eye_x = cam_dist * math.cos(cy) * math.sin(cx)
    eye_y = cam_dist * math.sin(cy)
    eye_z = cam_dist * math.cos(cy) * math.cos(cx)
    gluLookAt(eye_x,eye_y,eye_z, 0,0,0, 0,1,0)

    if show_fog:
        apply_fog()
    else:
        clear_fog()

    glDepthMask(GL_FALSE)
    draw_starfield()
    glDepthMask(GL_TRUE)

    if show_lensing:
        draw_lensing_rings()

    if show_disk:
        draw_accretion_disk()

    if show_jets:
        draw_jets()

    if show_particles:
        draw_particles_gl()

    draw_hawking_glow(sim_time)

    draw_pulse(pulse_t)

    glow_sphere(0.135*bh_mass, 1.0, 0.65, 0.1, layers=5)
    solid_black_sphere(0.12*bh_mass)

    clear_fog()

    draw_hud()

    glutSwapBuffers()

def update(_v):
    global sim_time, last_frame, disk_rot, particles
    global pulse_active, pulse_t

    now = _time.time()
    dt  = min(now - last_frame, 0.05)
    last_frame = now
    sim_time  += dt

    disk_rot += dt * (30.0 / max(bh_mass, 0.3))

    if pulse_active:
        pulse_t += dt
        if pulse_t >= PULSE_DUR:
            pulse_active = False
            pulse_t      = 0.0

    particles = [p for p in particles if p.life > 0]
    for p in particles:
        p.update(dt)

    if show_particles and len(particles) < 350:
        spawn_accretion_particles(8)

    glutPostRedisplay()
    glutTimerFunc(16, update, 0)

def keyboard(key, x, y):
    global show_disk, show_jets, show_lensing, show_particles, show_fog
    global pulse_active, pulse_t
    global cam_dist, cam_pitch, bh_mass, disk_tilt

    if   key == b'\x1b': sys.exit(0)
    elif key == b'w': bh_mass   = min(3.0, round(bh_mass+0.1,1))
    elif key == b's': bh_mass   = max(0.3, round(bh_mass-0.1,1))
    elif key == b'a': disk_tilt = (disk_tilt - 5.0) % 360
    elif key == b'd': disk_tilt = (disk_tilt + 5.0) % 360
    elif key == b'q': cam_pitch = min(85.0,  cam_pitch + 5.0)
    elif key == b'e': cam_pitch = max(-85.0, cam_pitch - 5.0)
    elif key == b'1': show_disk      = not show_disk
    elif key == b'2': show_jets      = not show_jets
    elif key == b'3': show_lensing   = not show_lensing
    elif key == b'4': show_particles = not show_particles
    elif key == b'5': show_fog       = not show_fog
    elif key == b' ':
        pulse_active = True
        pulse_t      = 0.0
        spawn_shockwave_particles()
    elif key in (b'r',b'R'):
        bh_mass      = 1.0
        disk_tilt    = 15.0
        cam_dist     = 3.5
        cam_pitch    = 15.0
        show_disk    = show_jets = show_lensing = True
        show_particles = show_fog = True
        pulse_active = False
        particles.clear()

def special_key(key, x, y):
    global cam_yaw, cam_dist
    if   key == GLUT_KEY_LEFT:  cam_yaw   = (cam_yaw  - 4.0) % 360
    elif key == GLUT_KEY_RIGHT: cam_yaw   = (cam_yaw  + 4.0) % 360
    elif key == GLUT_KEY_UP:    cam_dist  = max(1.2, cam_dist - 0.15)
    elif key == GLUT_KEY_DOWN:  cam_dist  = min(9.0, cam_dist + 0.15)

def reshape(w,h):
    global W,H
    W,H = w, max(h,1)
    glViewport(0,0,W,H)
    glMatrixMode(GL_PROJECTION); glLoadIdentity()
    gluPerspective(50.0, W/H, 0.01, 60.0)
    glMatrixMode(GL_MODELVIEW)

def init_gl():
    glClearColor(0.0,0.0,0.01,1.0)
    glEnable(GL_DEPTH_TEST)
    glDepthFunc(GL_LEQUAL)
    glShadeModel(GL_SMOOTH)
    glHint(GL_PERSPECTIVE_CORRECTION_HINT, GL_NICEST)
    glDisable(GL_LIGHTING)

def main():
    global last_frame
    glutInit(sys.argv)
    glutInitDisplayMode(GLUT_DOUBLE|GLUT_RGB|GLUT_DEPTH)
    glutInitWindowSize(W,H)
    glutInitWindowPosition(80,60)
    glutCreateWindow(b"Black Hole Visualizer - PyOpenGL")
    init_gl()

    glMatrixMode(GL_PROJECTION); glLoadIdentity()
    gluPerspective(50.0, W/H, 0.01, 60.0)
    glMatrixMode(GL_MODELVIEW)

    for _ in range(40):
        spawn_accretion_particles(8)

    last_frame = _time.time()

    glutDisplayFunc(display)
    glutReshapeFunc(reshape)
    glutKeyboardFunc(keyboard)
    glutSpecialFunc(special_key)
    glutTimerFunc(16, update, 0)

    glutMainLoop()

if __name__ == "__main__":
    main()