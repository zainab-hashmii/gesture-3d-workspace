"""Small still life, compiled once per OpenGL context."""
from math import sin, cos, pi, sqrt
from random import Random
from OpenGL.GL import *
from OpenGL.GLU import *
from .shapes import draw_cube
from .miniatures import PARTS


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
    for y,r,h,c in [(-.5,.34,.08,'ad653d'),(-.45,.39,.74,'fc6345'),
                    (.29,.40,.045,'ffdc96'),(.336,.35,.002,'422735'),
                    (-.33,.393,.04,'ffcf73'),(-.25,.393,.02,'ffcf73')]:
        part(c,(-.09,y,0),(r,h,r),'pot')
    for i in range(33):
        a = i*pi/32
        part('fc6345',(.25+.26*sin(a),-.06+.26*cos(a),0),(.061,)*3)
    # Enamel sunrise medallion and coffee crema.
    part('b57a49',(-.09,.34,0),(.32,.003,.32),'pot')
    part('512634',(-.09,.345,.01),(.30,.003,.29),'pot')
    part('ffe2a6',(-.09,.02,.378),(.19,.19,.028))
    part('f5874c',(-.09,.045,.402),(.105,.105,.012))
    for i in range(3):
        part('284351',(-.09,-.005-i*.043,.415),(.153-i*.016,.012,.012))
    for i in range(5):
        a = i*pi/4
        part('ffedbc',(-.09+.24*cos(a),.02+.23*sin(a),
                       sqrt(.39**2-(.24*cos(a))**2)),(.014,)*3)


def camera():
    part('26364a',(0,-.12,0),(1.15,.73,.51),'box')
    for y,h in [(-.47,.06),(.20,.16)]:
        part('efdfb8',(0,y,0),(1.17,h,.54),'box')
    part('26364a',(0,.31,0),(.43,.20,.42),'box')
    part('84cccf',(0,.32,.215),(.26,.09,.02),'box')
    for side in (-1,1):
        part('c49156',(side*.585,.07,0),(.055,.105,.12),'box')
        part('452f30',(side*.51,-.15,.263),(.1,.55,.025),'box')
        for i in range(6):
            part('fdda9b',(side*.51,.065-i*.083,.28),(.012,.021,.006),'box')
    part('9b6038',(-.41,.28,0),(.103,.05,.103),'pot')
    part('ffba67',(-.41,.33,0),(.073,.03,.073),'pot')
    part('273745',(.4,.28,0),(.099,.06,.099),'pot')
    part('f9db9c',(.4,.34,0),(.085,.01,.085),'pot')
    for z,r,c in [(.26,.34,'131f32'),(.33,.30,'e2c193'),(.37,.26,'172033'),
                  (.42,.20,'396080'),(.43,.155,'122039')]:
        part(c,(0,-.09,z),(r,r,.06),'lens')
    part('a7e6eb',(-.055,-.035,.49),(.055,.05,.012))
    for i in range(24):
        a = i*pi/12
        part('fff1c9',(.28*cos(a),-.09+.28*sin(a),.394),(.009,.009,.006))
    part('508e9a',(.059,-.15,.49),(.031,.031,.013))
    part('fd6846',(.43,.03,.261),(.05,.05,.02))


def cactus():
    part('2199a0',(0,-.5,0),(.34,.38,.34),'pot')
    part('ffc56a',(0,-.19,0),(.38,.10,.38),'pot')
    for y in (-.455,-.238):
        part('ffdf99',(0,y,0),(.346,.021,.346),'pot')
    for i in range(12):
        glPushMatrix()
        glRotatef(i*30,0,1,0)
        part('fff0ce',(0,-.34,.34),(.098,.098,.016),'box',45)
        part('ad563e',(0,-.34,.354),(.05,.05,.012),'box',45)
        glPopMatrix()
    part('553228',(0,-.088,0),(.34,.01,.34),'pot')
    for x,y,w,h,a in [(0,.22,.19,.45,0),(-.24,.19,.12,.24,46),(.23,.29,.12,.25,-39)]:
        part('41946c',(x,y,0),(w,h,w),angle=a)
        for i in range(-1,2):
            part('ffef9d',(x+i*h*.53*sin(-a*pi/180),y+i*h*.53*cos(a*pi/180),w*.96),(.018,)*3)
    for i in range(6):
        part('ff5372',(.09*cos(i*pi/3),.65+.07*sin(i*pi/3),.08),(.06,)*3)
    part('ffce51',(0,.65,.13),(.055,)*3)


def flat(tint, *points):
    color(tint)
    glBegin(GL_TRIANGLE_FAN)
    for x,y in points:
        glVertex2f(x,y)
    glEnd()


def oval(tint,x,y,w,h):
    flat(tint,*[(x+w*cos(i*pi/32),y+h*sin(i*pi/32)) for i in range(64)])


def gradient(stops):
    glBegin(GL_QUAD_STRIP)
    for y,c in stops:
        color(c)
        glVertex2f(0,y)
        glVertex2f(1000,y)
    glEnd()


def ridge(tint, profile, base):
    color(tint)
    glBegin(GL_QUAD_STRIP)
    for x,y in profile:
        glVertex2f(x,y)
        glVertex2f(x,base)
    glEnd()


def saguaro(x,y,h,tint):
    r=h*.052
    color(tint)
    glRectf(x-r,y-h,x+r,y)
    oval(tint,x,y-h,r,r)
    for side,level in ((1,.6),(-1,.43)):
        ax=x+side*h*.17
        top=y-h*level
        glRectf(x,top-r,ax,top+r)
        glRectf(ax-r*.78,top-h*.19,ax+r*.78,top)
        oval(tint,ax,top,r*.78,r)
        oval(tint,ax,top-h*.19,r*.78,r*.78)


def landscape():
    """Paint the canyon in layers, once, behind the playable scene."""
    rng = Random(42)
    gradient([(0,'373862'),(110,'ac6584'),(185,'f58a72'),
              (257,'ffbe76'),(318,'ffe39a'),(700,'fcaa73')])
    for i in range(62):
        x,y=rng.uniform(0,1000),rng.uniform(0,158)
        r=rng.choice([.6,1,1.3])
        color('ffdfbc')
        glRectf(x-r,y-r,x+r,y+r)
    for x,y in [(275,144),(742,123),(124,169),(406,116)]:
        flat('ffeabd',(x,y-6),(x+1.4,y),(x,y+6),(x-1.4,y))
        flat('ffeabd',(x-4,y),(x,y-1.3),(x+4,y),(x,y+1.3))
    for r,c in [(86,'fb9a69'),(76,'ffad6c'),(66,'ffc46e'),(56,'fff0ad')]:
        oval(c,564,211,r,r)
    for x,y,w in [(365,175,135),(615,219,87),(447,236,99),(110,203,123),(735,155,86)]:
        oval('ffb47e',x,y,w,2)
        oval('ffcc92',x+w*.23,y-5,w*.42,1.6)
    for x,y,w in [(416,191,10),(449,177,7),(435,206,5)]:
        for sign in [-1,1]:
            flat('613953',(x,y),(x+sign*w,y-5),(x+sign*w*.35,y-4),(x,y-2))
    ridge('d66c60',[(0,225),(165,220),(345,267),(393,256),(470,276),
                    (530,267),(615,280),(760,242),(1000,208)],316)
    for flip in (False,True):
        glPushMatrix()
        if flip:
            glTranslatef(1000,16,0)
            glScalef(-1,1,1)
        ridge('b05253',[(0,120),(132,174),(175,230),(240,251),(276,254),
                        (294,220),(298,191),(307,188),(311,174),(351,174),
                        (355,185),(364,188),(370,233),(399,260),(506,302)],309)
        ridge('8b4052',[(270,264),(307,227),(311,174),(344,175),(339,239),
                        (351,261),(418,292),(465,304)],308)
        flat('ff9762',(351,174),(355,185),(364,188),(370,233),(340,259))
        ridge('713750',[(0,149),(88,138),(111,147),(118,165),(131,168),
                         (141,219),(164,242),(190,236),(199,216),(224,216),
                         (232,253),(316,284),(432,313)],318)
        glPopMatrix()
    gradient([(308,'ffc483'),(327,'df9182'),(363,'958098'),(445,'39637e'),(550,'263e58')])
    for i in range(340):
        y=rng.uniform(310,463)
        x=rng.uniform(0,1000)
        color('f2ab88' if y<348 else '7294a3')
        glRectf(x,y,x+rng.uniform(2,25),y+1)
    for i in range(64):
        y=309+i*2
        w=(1-i/75)*rng.uniform(18,72)
        x=564+rng.uniform(-13,13)
        color(rng.choice(['ffda85','ffb870','ffedab']))
        glRectf(x-w,y,x+w,y+1.4)
    for side in (0,1):
        glPushMatrix()
        if side:
            glTranslatef(1000,0,0)
            glScalef(-1,1,1)
        ridge('49324e',[(0,226),(88,244),(165,296),(260,310),(390,314)],320)
        ridge('27273f',[(0,315),(85,343),(177,412),(259,453)],492)
        saguaro(51,391,181 if side else 215,'27273f')
        saguaro(121,395,86,'27273f')
        for i in range(22):
            x=rng.uniform(0,171)
            flat('27273f',(x,418),(x+rng.uniform(-31,24),rng.uniform(365,413)),(x+12,418))
        glPopMatrix()
    # Warm, perspective-cut planks with tapered grain and brass fasteners.
    for y,h,base,shade in [(450,36,'b76549','934735'),(486,54,'a45340','823c35'),
                           (540,76,'904537','703238'),(616,86,'753338','612c35')]:
        gradient([(y,'4a2631'),(y+3,'ffb56e'),(y+5,base),(y+h,shade)])
        for i in range(42):
            x=rng.uniform(-70,1000)
            v=y+rng.uniform(6,h-1)
            w=rng.uniform(20,165)
            flat(shade,(x,v),(x+w*.4,v-1.4),(x+w,v),(x+w*.6,v+.6))
        for x in (30,970):
            oval('5b3034',x,y+14,4,2.6)
            oval('f0aa62',x,y+13,3,1.6)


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
    for key,parts in PARTS.items():
        lists[key] = glGenLists(1)
        glNewList(lists[key],GL_COMPILE)
        for tint,center,size,kind,angle in parts:
            part(tint,center,tuple(v/2 for v in size) if kind=="ball" else size,kind,angle)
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
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA)
        selected = controls.selected_id == obj.object_id
        glBegin(GL_TRIANGLE_FAN)
        glColor4f(.10,.04,.12,.68)
        glVertex3f(0,-.51,0)
        glColor4f(.10,.04,.12,0)
        for i in range(65):
            glVertex3f(.69*cos(i*pi/32),-.51,.51*sin(i*pi/32))
        glEnd()
        if selected:
            glColor4f(1,.85,.29,1)
            glBegin(GL_QUAD_STRIP)
            for i in range(65):
                for radius in (.62,.67):
                    glVertex3f(radius*cos(i*pi/32),-.51,radius*.78*sin(i*pi/32))
            glEnd()
        glPopMatrix()
    glDisable(GL_BLEND)
    glEnable(GL_DEPTH_TEST)
    glEnable(GL_LIGHTING)
    for obj in controls.objects:
        glPushMatrix()
        glMultMatrixf(obj.opengl_matrix())
        glCallList(lists[obj.object_id])
        glPopMatrix()
