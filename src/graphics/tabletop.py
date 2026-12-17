"""Small still life, compiled once per OpenGL context."""
from math import sin, cos, pi
from random import Random
from OpenGL.GL import *
from OpenGL.GLU import *
from .shapes import draw_cube


def color(hexcode):
    glColor3ub(*bytes.fromhex(accents.get(hexcode, hexcode)))


def part(tint, xyz, size, kind='ball', angle=0):
    glPushMatrix()
    glTranslatef(*xyz)
    glRotatef(angle, 0, 0, 1)
    glScalef(*size)
    color(tint)
    if kind == 'box':
        draw_cube()
    elif kind == 'ball':
        gluSphere(quad, 1, 32, 20)
    else:
        if kind == 'pot':
            glRotatef(-90, 1, 0, 0)
        gluCylinder(quad, 1, 1, 1, 48, 1)
        glTranslatef(0, 0, 1)
        gluDisk(quad, 0, 1, 48, 1)
        glTranslatef(0, 0, -1)
        glRotatef(180, 1, 0, 0)
        gluDisk(quad, 0, 1, 48, 1)
    glPopMatrix()


def mug():
    for y,r,h,c in [(-.5,.34,.08,'ae4935'),(-.45,.39,.74,'fc6345'),
                    (.29,.40,.045,'fff0c6'),(.336,.35,.002,'50291d'),
                    (-.33,.393,.04,'ffcf73'),(-.25,.393,.02,'ffcf73')]:
        part(c,(-.09,y,0),(r,h,r),'pot')
    for i in range(33):
        a = i*pi/32
        part('fc6345',(.25+.26*sin(a),-.06+.26*cos(a),0),(.061,)*3)
    part('ffdc87',(-.09,.03,.38),(.13,.13,.02))


def camera():
    part('26364a',(0,-.12,0),(1.15,.73,.51),'box')
    for y,h in [(-.47,.06),(.20,.16)]:
        part('efdfb8',(0,y,0),(1.17,h,.54),'box')
    part('26364a',(0,.31,0),(.43,.20,.42),'box')
    part('84cccf',(0,.32,.215),(.26,.09,.02),'box')
    part('fe6746',(-.41,.28,0),(.093,.065,.093),'pot')
    for z,r,c in [(.26,.34,'131f32'),(.33,.30,'e2c193'),(.37,.26,'172033'),
                  (.42,.20,'396080'),(.43,.155,'122039')]:
        part(c,(0,-.09,z),(r,r,.06),'lens')
    part('a7e6eb',(-.055,-.035,.49),(.055,.05,.012))
    part('fd6846',(.43,.03,.261),(.05,.05,.02))


def cactus():
    part('2199a0',(0,-.5,0),(.34,.38,.34),'pot')
    part('ffc56a',(0,-.19,0),(.38,.10,.38),'pot')
    part('553228',(0,-.088,0),(.34,.01,.34),'pot')
    for x,y,w,h,a in [(0,.22,.19,.45,0),(-.24,.19,.12,.24,46),(.23,.29,.12,.25,-39)]:
        part('44b474',(x,y,0),(w,h,w),angle=a)
        for i in range(-1,2):
            part('ffef9d',(x+i*h*.53*sin(-a*pi/180),y+i*h*.53*cos(a*pi/180),w*.96),(.018,)*3)
    for i in range(6):
        part('ff5372',(.09*cos(i*pi/3),.65+.07*sin(i*pi/3),.08),(.06,)*3)
    part('ffce51',(0,.65,.13),(.055,)*3)


def landscape():
    rng = Random(42)
    glBegin(GL_QUAD_STRIP)
    for y,c in [(0,'578ccc'),(160,'ffab91'),(249,'ffe3a1'),(250,'85d2ce'),(420,'28799a'),(700,'245270')]:
        color(c)
        glVertex2f(0,y)
        glVertex2f(1000,y)
    glEnd()
    color('fff6cd')
    glBegin(GL_POLYGON)
    for i in range(80):
        glVertex2f(626+53*cos(i*pi/40),150+53*sin(i*pi/40))
    glEnd()
    for layer,c in enumerate(['bc8097','796994','42577b']):
        color(c)
        glBegin(GL_QUAD_STRIP)
        for x in range(0,1011,10):
            glVertex2f(x,178+28*layer+32*sin(x/77+layer)+13*sin(x/29)+rng.uniform(-5,5))
            glVertex2f(x,250+layer*7)
        glEnd()
    glBegin(GL_LINES)
    for i in range(220):
        y=rng.uniform(265,410)
        x=rng.uniform(0,1000)
        color('ffe1a1' if abs(x-626)<80 else '93d5ce')
        glVertex2f(x,y)
        glVertex2f(x+rng.uniform(4,45),y)
    glEnd()
    for y in [398,437,490,562,655]:
        for offset,c in [(0,'874638'),(3,'ffc789'),(6,'d98759')]:
            color(c)
            glRectf(0,y+offset,1000,700)
        color('e99e69')
        for i in range(32):
            x=rng.uniform(0,1000)
            v=y+rng.uniform(8,65)
            glRectf(x,v,x+rng.uniform(20,180),v+1)


def compile_scene(colors=(), previous=None):
    global quad
    global accents
    accents = dict(zip(('fc6345','26364a','2199a0'), colors))
    if previous:
        for index in previous.values():
            glDeleteLists(index, 1)
    quad = gluNewQuadric()
    lists = {}
    for name,draw in [('sky',landscape),('cube-1',mug),('sphere-1',camera),('pyramid-1',cactus)]:
        lists[name] = glGenLists(1)
        glNewList(lists[name],GL_COMPILE)
        draw()
        glEndList()
    gluDeleteQuadric(quad)
    return lists


def render_table(controls, lists):
    glDisable(GL_LIGHTING)
    glDisable(GL_DEPTH_TEST)
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    glOrtho(0,1000,700,0,-1,1)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    glCallList(lists['sky'])
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    for obj in controls.objects:
        glPushMatrix()
        glTranslatef(*obj.position)
        glScalef(*([obj.scale]*3))
        for r,c in [( .64,'ffe688' if controls.selected_id==obj.object_id else 'bf6948'),(.54,'9d513e')]:
            color(c)
            glBegin(GL_POLYGON)
            for i in range(64):
                glVertex3f(r*cos(i*pi/32),-.51,r*.78*sin(i*pi/32))
            glEnd()
        glPopMatrix()
    glEnable(GL_DEPTH_TEST)
    glEnable(GL_LIGHTING)
    for obj in controls.objects:
        glPushMatrix()
        glMultMatrixf(obj.opengl_matrix())
        glCallList(lists[obj.object_id])
        glPopMatrix()
