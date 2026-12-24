"""Cyberpunk robot district - builds the 3D scene in Blender (bpy) and renders it.
usage: python scene.py OUT.exr [res] [samples] [wide|robot] [save.blend]
env FONT = path to Chakra Petch Bold
"""
import bpy, bmesh, sys, math, random, os
from mathutils import Vector, Matrix
OUT=sys.argv[1]; RES=int(sys.argv[2]) if len(sys.argv)>2 else 600
SPP=int(sys.argv[3]) if len(sys.argv)>3 else 32
VIEW=sys.argv[4] if len(sys.argv)>4 else 'wide'
random.seed(7); R=random.uniform
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene; C=S.collection
FONT=bpy.data.fonts.load(os.environ['FONT']); CJK=bpy.data.fonts.load('/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc')

# ---------- materials ----------
def hexc(h):
    c=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in c)+(1,)
def base(name):
    m=bpy.data.materials.new(name); m.use_nodes=True
    n=m.node_tree.nodes; return m,n,m.node_tree.links,n.get('Principled BSDF')
def surf(name,col,rough=.6,metal=0.,mode=None,scale=1.,wear=.5,coat=0,puddle=False):
    """mode: 'wall' panels on vertical faces, 'floor' panels on horizontal ones, None = plain."""
    m,n,l,p=base(name); col=hexc(col); m.diffuse_color=col
    p.inputs['Metallic'].default_value=metal; p.inputs['Coat Weight'].default_value=coat
    geo=n.new('ShaderNodeNewGeometry')
    ns=n.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value=1.3; ns.inputs['Detail'].default_value=9; ns.inputs['Roughness'].default_value=.68
    l.new(geo.outputs['Position'],ns.inputs['Vector'])
    rp=n.new('ShaderNodeValToRGB'); e=rp.color_ramp.elements
    e[0].position=.3; e[0].color=tuple(c*.35 for c in col[:3])+(1,); e[1].position=.72; e[1].color=tuple(min(1,c*1.45) for c in col[:3])+(1,)
    l.new(ns.outputs['Fac'],rp.inputs['Fac']); out=rp.outputs['Color']
    def mix(a,b,f,t='MIX'):
        x=n.new('ShaderNodeMixRGB'); x.blend_type=t
        for k,v in (('Color1',a),('Color2',b),('Fac',f)):
            if hasattr(v,'links'): l.new(v,x.inputs[k])
            else: x.inputs[k].default_value=v
        return x.outputs[0]
    if mode:
        sp=n.new('ShaderNodeSeparateXYZ'); l.new(geo.outputs['Position'],sp.inputs[0])
        cb=n.new('ShaderNodeCombineXYZ')
        if mode=='wall':
            ad=n.new('ShaderNodeMath'); l.new(sp.outputs[0],ad.inputs[0]); l.new(sp.outputs[1],ad.inputs[1])
            l.new(ad.outputs[0],cb.inputs[0]); l.new(sp.outputs[2],cb.inputs[1])
        else: l.new(sp.outputs[0],cb.inputs[0]); l.new(sp.outputs[1],cb.inputs[1])
        bk=n.new('ShaderNodeTexBrick'); l.new(cb.outputs[0],bk.inputs['Vector'])
        for k,v in (('Scale',scale),('Mortar Size',.018),('Brick Width',1.5),('Row Height',.95),('Mortar Smooth',.3)): bk.inputs[k].default_value=v
        bk.inputs['Color1'].default_value=(.62,.62,.62,1); bk.inputs['Color2'].default_value=(1,1,1,1); bk.inputs['Mortar'].default_value=(.1,.1,.1,1)
        out=mix(out,bk.outputs['Color'],1,'MULTIPLY')
        bp=n.new('ShaderNodeBump'); bp.invert=True; bp.inputs['Strength'].default_value=.6; bp.inputs['Distance'].default_value=.04
        l.new(bk.outputs['Fac'],bp.inputs['Height']); l.new(bp.outputs[0],p.inputs['Normal'])
    if wear:
        bv=n.new('ShaderNodeBevel'); bv.samples=4; bv.inputs['Radius'].default_value=.05
        d=n.new('ShaderNodeVectorMath'); d.operation='DOT_PRODUCT'; l.new(bv.outputs[0],d.inputs[0]); l.new(geo.outputs['True Normal'],d.inputs[1])
        mr=n.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value=.995; mr.inputs['From Max'].default_value=.86; mr.inputs['To Max'].default_value=wear
        l.new(d.outputs['Value'],mr.inputs['Value'])
        out=mix(out,tuple(min(1,c*3+.07) for c in col[:3])+(1,),mr.outputs[0])
    l.new(out,p.inputs['Base Color'])
    rr=n.new('ShaderNodeMapRange'); l.new(ns.outputs['Fac'],rr.inputs['Value'])
    lo,hi=(.40,.60) if puddle else (.3,.7)
    rr.inputs['From Min'].default_value=lo; rr.inputs['From Max'].default_value=hi
    rr.inputs['To Min'].default_value=.06 if puddle else max(.05,rough-.18); rr.inputs['To Max'].default_value=min(1,rough+.12)
    if puddle:
        ns.inputs['Scale'].default_value=.33
    l.new(rr.outputs[0],p.inputs['Roughness']); return m
def glow(name,col,s=6):
    m,n,l,p=base(name); m.diffuse_color=hexc(col)
    p.inputs['Base Color'].default_value=(0,0,0,1); p.inputs['Emission Color'].default_value=hexc(col); p.inputs['Emission Strength'].default_value=s; return m
def holo(name,col,s=2.5,a=.35):
    m,n,l,p=base(name); o=n['Material Output']; t=n.new('ShaderNodeBsdfTransparent'); e=n.new('ShaderNodeEmission')
    e.inputs[0].default_value=hexc(col); e.inputs[1].default_value=s; x=n.new('ShaderNodeMixShader'); x.inputs[0].default_value=a
    l.new(t.outputs[0],x.inputs[1]); l.new(e.outputs[0],x.inputs[2]); l.new(x.outputs[0],o.inputs[0]); return m
WALL=surf('wall','6d6670',.62,.25,'wall',1); WALL2=surf('wall2','57596a',.6,.3,'wall',1.25); WALL3=surf('wall3','7a6a60',.65,.2,'wall',1)
ROOF=surf('roof','4c4a55',.55,.2,'floor',.7); GROUND=surf('ground','35363f',.55,.0,'floor',.42,wear=0,puddle=True)
SLAB=surf('slab','5d5c66',.5,.1,'floor',.8); DARK=surf('dark','25262d',.42,.75); STEEL=surf('steel','62646e',.36,.9)
RUST=surf('rust','9a5526',.55,.55); ORNG=surf('orange','e0701a',.4,.2); YEL=surf('yellow','c98a1c',.5,.1,wear=0)
RED=surf('red','b81f22',.35,.2); GRN=surf('green','3f6b35',.45,.3); CRATE=surf('crate','6b4a30',.6,.3)
BLK=surf('blk','0d0e12',.3,.4,wear=.3); WHITE=surf('white','d6d8de',.28,.15,coat=.6,wear=.2); GREY=surf('grey','4a4d58',.32,.7)
G=dict(pink=glow('pink','ff3fa4',4.2),pur=glow('pur','a838ff',5.5),purl=glow('purl','8a24ff',1.3),blue=glow('blue','2f9dff',4.8),cy=glow('cy','35d9ff',4),cyl=glow('cyl','2ab8f0',1.6),
  org=glow('org','ff5a14',5),warm=glow('warm','ffb648',2.2),warmd=glow('warmd','ff9c38',1.1),amb=glow('amb','ffb52e',4.5),red=glow('redg','ff2222',8),wh=glow('wh','fff0d8',7))
H_CY=holo('holo','3fd0ff',2.2,.32); H_P=holo('holop','c050ff',1.8,.3)
m,n,l,p=base('visor'); p.inputs['Base Color'].default_value=hexc('3a0f9c'); p.inputs['Metallic'].default_value=.9; p.inputs['Roughness'].default_value=.07
p.inputs['Emission Color'].default_value=hexc('6a28ff'); p.inputs['Emission Strength'].default_value=.55; VISOR=m

# ---------- geometry ----------
PAR=[None]
def add(ob,mat=None,smooth=False):
    C.objects.link(ob)
    if mat: ob.data.materials.append(mat)
    if PAR[0]: ob.parent=PAR[0]
    return ob
def mesh(name,bm,mat,loc=(0,0,0),rot=(0,0,0),bev=0,seg=2,smooth=False):
    if smooth:
        for f in bm.faces: f.smooth=True
    me=bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o=add(bpy.data.objects.new(name,me),mat); o.location=loc; o.rotation_euler=rot
    if bev:
        b=o.modifiers.new('b','BEVEL'); b.width=bev; b.segments=seg; b.limit_method='ANGLE'; b.angle_limit=.6
        if seg>2:
            for f in me.polygons: f.use_smooth=True
            w=o.modifiers.new('w','WEIGHTED_NORMAL'); w.keep_sharp=False
    return o
def box(c,s,mat,bev=.03,rot=(0,0,0),seg=2,taper=None):
    bm=bmesh.new(); bmesh.ops.create_cube(bm,size=1)
    for v in bm.verts:
        k=taper if taper and v.co.z<0 else 1
        v.co=Vector((v.co.x*s[0]*k,v.co.y*s[1]*k,v.co.z*s[2]))
    return mesh('box',bm,mat,c,rot,min(bev,min(s)*.45),seg)
def rod(a,b,r,mat,r2=None,n=14,bev=0,smooth=True):
    a,b=Vector(a),Vector(b); d=b-a; bm=bmesh.new()
    bmesh.ops.create_cone(bm,cap_ends=True,segments=n,radius1=r,radius2=r if r2 is None else r2,depth=d.length)
    for f in bm.faces: f.smooth=smooth and len(f.verts)==4
    o=mesh('rod',bm,mat,(a+b)/2,bev=bev); o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); return o
def ball(c,r,mat,sc=(1,1,1),rot=(0,0,0)):
    bm=bmesh.new(); bmesh.ops.create_uvsphere(bm,u_segments=36,v_segments=20,radius=r)
    for v in bm.verts: v.co=Vector([v.co[i]*sc[i] for i in range(3)])
    return mesh('ball',bm,mat,c,rot,smooth=True)
def ring(c,R0,r,mat,rot=(0,0,0)):
    bm=bmesh.new(); N,M=40,10; vs=[[bm.verts.new(((R0+r*math.cos(b))*math.cos(a),(R0+r*math.cos(b))*math.sin(a),r*math.sin(b))) for b in [j*2*math.pi/M for j in range(M)]] for a in [i*2*math.pi/N for i in range(N)]]
    for i in range(N):
        for j in range(M): bm.faces.new((vs[i][j],vs[(i+1)%N][j],vs[(i+1)%N][(j+1)%M],vs[i][(j+1)%M]))
    return mesh('ring',bm,mat,c,rot,smooth=True)
def text(s,c,size,mat,rot=(math.pi/2,0,0),font=None,ext=.03,sp=1.,line=1.):
    t=bpy.data.curves.new('t','FONT'); t.body=s; t.font=font or FONT; t.size=size; t.extrude=ext; t.align_x='CENTER'; t.align_y='CENTER'; t.space_character=sp; t.space_line=line
    o=add(bpy.data.objects.new('txt_'+s[:8],t),mat); o.location=c; o.rotation_euler=rot; return o
def light(c,col,power,size=1.,kind='AREA',to=None,spot=70):
    d=bpy.data.lights.new('L',kind); d.color=hexc(col)[:3]; d.energy=power
    if kind=='AREA': d.size=size
    else: d.shadow_soft_size=size
    if kind=='SPOT': d.spot_size=math.radians(spot); d.spot_blend=.7
    o=add(bpy.data.objects.new('L',d)); o.location=c
    if to: o.rotation_euler=(Vector(to)-Vector(c)).to_track_quat('-Z','Y').to_euler()
    return o

# ---------- building kit ----------
class B:
    """Box building. F = front face (-y), S = side face (+x). 'a' runs along the face from its centre."""
    def __init__(s,x,y,w,d,h,mat=WALL,z=0,trim=True):
        s.x,s.y,s.w,s.d,s.h,s.z=x,y,w,d,h,z
        box((x,y,z+h/2),(w,d,h),mat,.08)
        if trim:
            box((x,y,z+.2),(w+.24,d+.24,.4),DARK,.05)
            t=z+h
            for sx in(-1,1): box((x+sx*(w/2-.1),y,t+.14),(.34,d+.2,.42),mat,.05)
            for sy in(-1,1): box((x,y+sy*(d/2-.1),t+.14),(w+.2,.34,.42),mat,.05)
            box((x,y,t+.01),(w-.4,d-.4,.06),ROOF,.0)
            for sx,sy in((-1,-1),(1,-1),(1,1)):   # corner armour
                box((x+sx*w/2,y+sy*d/2,z+h/2),(.34,.34,h-.1),DARK,.05)
                for k in range(int(h)): box((x+sx*(w/2+.03),y+sy*(d/2+.03),z+.7+k),(.38,.38,.12),STEEL,.02)
    def p(s,f,a,z,o):
        return (s.x+a,s.y-s.d/2-o,s.z+z) if f=='F' else (s.x+s.w/2+o,s.y+a,s.z+z)
    def b(s,f,a,z,w,h,d,mat,o=None,bev=.03):
        c=s.p(f,a,z,d/2 if o is None else o); return box(c,(w,d,h) if f=='F' else (d,w,h),mat,bev)
    def t(s,f,a,z,o,txt,size,mat,**k):
        return text(txt,s.p(f,a,z,o),size,mat,rot=(math.pi/2,0,0 if f=='F' else math.pi/2),**k)
    def win(s,f,a,z,w=.8,h=1.,mat=None,bars=1):
        mat=mat or random.choice([G['warm'],G['warm'],G['warmd'],G['cyl'],BLK])
        s.b(f,a,z,w+.24,h+.24,.14,DARK); s.b(f,a,z,w,h,.05,mat,.15,0)
        for i in range(bars): s.b(f,a+(i+1)*w/(bars+1)-w/2,z,.05,h,.08,DARK,.17,0)
        s.b(f,a,z+h*.12,w,.05,.08,DARK,.17,0); s.b(f,a,z-h/2-.16,w+.36,.1,.3,STEEL)
    def ac(s,f,a,z):
        s.b(f,a,z,.8,.6,.45,GREY); c=s.p(f,a-.1,z,.46); 
        ring(c,.2,.025,BLK,(math.pi/2,0,0) if f=='F' else (0,math.pi/2,0)); s.b(f,a,z-.4,.9,.06,.5,DARK)
    def pipe(s,f,a,z0,z1,r=.07,mat=RUST):
        rod(s.p(f,a,z0,.16),s.p(f,a,z1,.16),r,mat)
        for k in range(int((z1-z0)/1.1)+1): s.b(f,a,z0+.2+k*1.1,.26,.08,.26,DARK)
    def door(s,f,a,w,h,mat):
        s.b(f,a,h/2+.1,w+.5,h+.35,.22,DARK,bev=.05); s.b(f,a,h/2+.05,w,h,.06,mat,.23,0)
        for i in range(5): s.b(f,a-w/2+i*w/4,h/2+.05,.09,h,.12,DARK,.26)
        for z in(.55,h*.62): s.b(f,a,z,w,.12,.12,DARK,.26)
    def sign(s,f,a,z,w,h,edge,back=BLK,o=.22):
        s.b(f,a,z,w,h,.2,back,o,.06); k=o+.12
        for dz in(-1,1): s.b(f,a,z+dz*(h/2-.07),w-.14,.05,.05,edge,k,.02)
        for da in(-1,1): s.b(f,a+da*(w/2-.07),z,.05,h-.14,.05,edge,k,.02)
        for da in(-1,1): s.b(f,a+da*w*.35,z,.12,h+.3,.2,STEEL,o-.12)
    def roofstuff(s,n=5,ant=True,lo=-.36):
        t=s.z+s.h+.05
        for _ in range(n):
            x=s.x+R(-.36,.36)*s.w; y=s.y+R(lo,.36)*s.d; k=random.random()*(1 if ant else .64)
            if k<.4:
                box((x,y,t+.28),(R(.7,1.3),R(.6,1),.55),random.choice([GREY,DARK,WALL2]),.05); rod((x,y,t+.5),(x,y,t+.66),.25,BLK)
            elif k<.65: rod((x,y,t),(x,y,t+.5),.22,STEEL); rod((x,y,t+.5),(x,y,t+.62),.34,DARK,.2)
            elif k<.85: rod((x,y,t),(x,y,t+R(1.4,2.6)),.03,STEEL); ball((x,y,t+1.4),.06,G['red'])
            else: box((x,y,t+.1),(1.2,.9,.14),STEEL,.03)
        x0=s.x-s.w*.4; rod((x0,s.y-s.d*.3,t+.15),(x0+s.w*.8,s.y-s.d*.3,t+.15),.06,RUST)
def rail(a,b,z,mat=RUST,h=.85,step=1.1):
    a,b=Vector((*a,z)),Vector((*b,z)); n=max(1,round((b-a).length/step))
    for i in range(n+1):
        p=a.lerp(b,i/n); rod(p,p+Vector((0,0,h)),.04,mat,n=8)
    for k in(.5,1): rod(a+Vector((0,0,h*k)),b+Vector((0,0,h*k)),.035,mat,n=8)
def vending(x,y,body,face,rz=0,z=0):
    e=bpy.data.objects.new('vend',None); C.objects.link(e); e.location=(x,y,z); e.rotation_euler.z=rz; PAR[0]=e
    box((0,0,1.05),(1.15,.8,2.1),body,.06); box((-.14,-.41,1.3),(.74,.04,1.2),face,0)
    for r in range(4):
        box((-.14,-.44,.82+r*.3),(.78,.08,.04),DARK,0)
        for c in range(5): rod((-.42+c*.14,-.46,.85+r*.3),(-.42+c*.14,-.46,1.02+r*.3),.042,random.choice([RED,WHITE,ORNG,GRN,GREY]),n=10)
    box((.4,-.42,1.45),(.2,.05,.4),BLK,.01); box((.4,-.45,1.55),(.14,.02,.1),G['cy'],0); box((-.1,-.42,.38),(.7,.05,.24),BLK,.02); PAR[0]=None
def crate(x,y,s,z=0,rz=0,mat=CRATE):
    box((x,y,z+s/2),(s,s,s),mat,.03,(0,0,rz))
    for k in(.12,.88): box((x,y,z+s*k),(s*1.06,s*1.06,s*.1),DARK,.02,(0,0,rz))
def barrel(x,y,mat=GRN):
    rod((x,y,0),(x,y,1.05),.36,mat,n=28)
    for z in(.05,.36,.7,1.03): ring((x,y,z),.36,.035,mat)
    rod((x,y,1.03),(x,y,1.06),.3,DARK,n=24)

# ---------- ground ----------
box((0,0,-.25),(110,110,.5),GROUND,0)
for x,y,w,d in((-3.9,-2.6,6,6),(2.5,5,10,2.2),(-9.5,-.6,9,2.4),(13,-3.1,7,2.4)): box((x,y,.05),(w,d,.16),SLAB,.04)
def strip(x0,y0,x1,y1,mat=YEL,w=.13,dash=0):
    L=math.hypot(x1-x0,y1-y0); a=math.atan2(y1-y0,x1-x0); n=int(L/dash) if dash else 1
    for i in range(n):
        t=(i+.5)/n; box((x0+(x1-x0)*t,y0+(y1-y0)*t,.012),(L/n*(.55 if dash else 1),w,.02),mat,0,(0,0,a))
strip(-2,-7,20,-7,dash=1.4); strip(-.4,-5.9,8.5,-5.9); strip(8.5,-5.9,8.5,3.6); strip(-.4,1.2,-.4,3.6); strip(8.8,-14,8.8,-7.4,dash=1.3); strip(-7,-12,3,-12)
for i in range(9): box((-.2+i*.55,3.45,.014),(.26,.8,.02),YEL,0,(0,0,-.6))
for x,y,a in((5.6,1.6,0),(6.6,-4.2,1.57)):
    box((x,y,.014),(.24,1,.02),ORNG,0,(0,0,a))
    for s in(-1,1): box((x+math.cos(a)*s*.2-math.sin(a)*.42,y+math.sin(a)*s*.2+math.cos(a)*.42,.014),(.2,.62,.02),ORNG,0,(0,0,a+s*.8))
for _ in range(90):
    x,y=R(-12,14),R(-14,6); box((x,y,.015),(R(.05,.3),R(.05,.25),R(.02,.08)),random.choice([DARK,SLAB,GREY]),.01,(0,0,R(0,3)))
for x,y in((1,-9),(7,-1),(-7.5,-10),(4,2.2)): 
    rod((x,y,0),(x,y,.03),.5,DARK,n=28); ring((x,y,.03),.42,.025,STEEL)

# ---------- HQ: robot factory ----------
b=B(-10.6,3.6,9,6,6.6,WALL); B(-13.2,8.5,5,6,8.6,WALL3).roofstuff(5)
b.door('F',1.4,2.6,2.6,G['warm']); b.b('F',1.4,3.15,3.6,.18,1.1,DARK); b.b('F',1.4,3.03,3.2,.05,.9,G['wh'],.5,0)
b.sign('F',1.5,4.1,3.7,1.1,G['pink'],o=.3); b.t('F',1.5,4.1,.44,'ROBOT 24/7',.66,G['pink'])
for a in(-3.6,-2.3,-1.1): b.win('F',a,4.9,.8,1.1); 
b.win('F',-3.3,2.1,1.2,1.2,G['cyl']); b.win('F',3.6,1.9,.55,1.2,G['cyl']); b.win('F',4,5.4,.5,.9,G['warm'],0); b.ac('F',-1.3,2.6); b.pipe('F',-2,.3,6.3)
for a in(-1.9,.1,1.9): b.win('S',a,5,.9,1.1,random.choice([G['warm'],G['warmd']]))
b.win('S',-1.6,2.2,.9,1.2,G['cyl']); b.pipe('S',1,.3,6.4); b.ac('S',2.2,2.6); b.roofstuff(6,False,.0)
for a in(-2.3,0,2.3): rod(b.p('F',a+.2,6.7,-.9),b.p('F',a+.2,8.3,-.9),.07,STEEL)
b.sign('F',.2,8.2,7,1.9,G['pink'],o=-.6); b.t('F',.95,8.42,-.44,'NEXUS',1.35,G['pink'],sp=1.08); b.t('F',.95,7.65,-.44,'R O B O T I C S',.36,G['pink'])
c=b.p('F',-2.4,8.2,-.44)
for r_,mt in((.68,G['pink']),(.36,G['pur'])):   # hex logo
    pts=[(c[0]+r_*math.sin(k*math.pi/3),c[1],c[2]+r_*math.cos(k*math.pi/3)) for k in range(7)]
    for i in range(6): rod(pts[i],pts[i+1],.045,mt)
# vertical sign
box((-15.3,.3,4.4),(1.35,.3,5),BLK,.1)
for s in(-1,1): box((-15.3+s*.6,.12,4.4),(.06,.06,4.8),G['pur'],.02); box((-15.3,.12,4.4+s*2.4),(1.2,.06,.06),G['pur'],.02)
text('未\n来\n都\n市',(-15.3,.12,4.4),.98,G['pur'],font=CJK,line=1.12,ext=.02)
for i in range(6): box((-5.3,2.2+i*.42,.14+i*.28),(1.9,.44,.28),SLAB,.02)   # stairs
box((-5.3,5.6,.85),(1.9,2.4,1.7),WALL2,.05); rail((-4.35,2.1),(-4.35,4.4),.9); rail((-4.35,4.5),(-4.35,6.7),1.7)
vending(-7.3,-.1,GREY,G['cyl'],0,.13); crate(-12.6,-.2,.9,.13); crate(-12.5,-.1,.6,1.03,.4); 

# ---------- Hotel ----------
h=B(-7.6,14.8,6.4,6,7.6,WALL2); h.sign('F',-.2,5.9,4.8,1.8,G['pur'],o=.3); h.t('F',-.2,5.9,.44,'HOTEL',1.4,G['pur'],sp=1.05)
h.door('F',.2,2.2,2.7,G['purl']); h.b('F',.2,3.3,3.2,.2,1.1,DARK)
for a in(-2.3,2.4): h.win('F',a,3.9,.7,1); h.win('F',a,1.7,.7,1,G['warm'])
h.sign('S',-1.7,5.6,1.4,3.3,G['org'],o=.35); h.t('S',-1.7,5.6,.5,'酒\n店',1.15,G['org'],font=CJK,line=1.15)
for a in(.3,2): h.win('S',a,5.8,.8,1); h.win('S',a,3.4,.8,1)
h.roofstuff(6); rod((-2.4,16,0),(-2.4,16,7.4),1.45,RUST,n=32); rod((-2.4,16,7.4),(-2.4,16,8.4),1.45,DARK,.5,n=32)
for z in(1.5,3,4.5,6,7.4): ring((-2.4,16,z),1.47,.08,DARK)

# ---------- Robo lab ----------
q=B(3.1,9,9.4,5.8,5.8,WALL3)
q.sign('F',-1,4.55,6.4,1.7,G['blue'],o=.3); q.t('F',-1.75,4.55,.44,'ROBO LAB',1.02,G['blue'])
o=q.p('F',1.45,4.55,.46)   # robot-head pictogram
for (x0,z0,x1,z1) in((-.4,-.45,.4,-.45),(.4,-.45,.4,.3),(.4,.3,-.4,.3),(-.4,.3,-.4,-.45),(0,.3,0,.58),(-.2,-.25,.2,-.25),(-.55,-.2,-.55,.1),(.55,-.2,.55,.1)): rod((o[0]+x0,o[1],o[2]+z0),(o[0]+x1,o[1],o[2]+z1),.04,G['cy'])
for sx in(-.18,.18): ball((o[0]+sx,o[1],o[2]+.05),.09,G['cy'])
q.door('F',-1,3,3,G['purl']); q.b('F',-1,3.45,4,.16,.9,DARK); q.win('F',3.1,1.7,1.3,1.6,G['cy'],1); q.win('F',3.4,4.6,.9,1,G['warm'],1)
vending(-.95,5.45,GREY,G['purl'],0,.13); q.b('F',1.15,.95,.5,1.7,.4,GREY); q.b('F',1.15,1.4,.3,.3,.04,G['cy'],.42,0)
for a in(-1.7,0,1.7): q.win('S',a,4.4,.8,1)
q.win('S',-1.5,1.9,.9,1.2,G['warm']); q.pipe('S',.9,.3,5.6); q.ac('S',2,2.2); q.pipe('S',2.7,.3,5.6,.05,STEEL); q.roofstuff(7,False)
rail((-1.4,11.7),(7.6,11.7),6); rail((7.6,6.4),(7.6,11.7),6)

# ---------- Volt noodle / energy bar ----------
v=B(14.2,.9,6,5.6,4.2,WALL3); v.sign('F',-.5,3.15,4.2,1.35,G['amb'],CRATE,o=.35); v.t('F',-.95,3.15,.5,'VOLT',1.08,G['amb'],sp=1.05)
o=v.p('F',1.05,3.15,.52)
for a_,b_ in(((.18,.5),(-.2,-.02)),((-.2,-.02),(.2,.04)),((.2,.04),(-.15,-.5))): rod((o[0]+a_[0],o[1],o[2]+a_[1]),(o[0]+b_[0],o[1],o[2]+b_[1]),.055,G['amb'])
vending(13.1,-2.45,RED,G['wh'],0,.13); vending(14.4,-2.45,RED,G['wh'],0,.13); barrel(15.9,-2.7); barrel(16.6,-3.3,RUST); crate(11.8,-2.6,1,.13,.2); v.roofstuff(6); rail((11.4,-1.7),(17,-1.7),4.4); v.win('S',0,2.2,1,1.2,G['warm'])

# ---------- kiosk ----------
k=B(-10.2,-6.6,4.4,4,3.3,WALL2); k.win('F',-.7,1.9,1.9,1.1,G['warm'],3); k.win('F',1.4,1.9,.7,1,G['cyl'],0); k.win('S',-.6,1.9,1.3,1.1,G['warm'],2); k.b('S',1.2,1.2,.9,2.1,.1,G['purl']); k.roofstuff(3); rail((-12.3,-8.5),(-8.1,-8.5),3.5)
k.b('F',0,2.9,3.6,.12,.06,G['pur'],.1)

# ---------- energy core ----------
cx,cy=-3.9,-2.6
rod((cx,cy,.1),(cx,cy,.6),2.1,SLAB,n=8,smooth=False); rod((cx,cy,.6),(cx,cy,.95),1.75,DARK,n=48); ring((cx,cy,.97),1.62,.04,G['cy'])
rod((cx,cy,.9),(cx,cy,3.6),1.12,G['cyl'],n=48)
for i in range(12):
    a=i*math.pi/6; x,y=cx+1.2*math.cos(a),cy+1.2*math.sin(a); rod((x,y,.9),(x,y,3.6),.07,DARK)
for z in(1.5,2.25,3): ring((cx,cy,z),1.2,.06,DARK)
rod((cx,cy,3.6),(cx,cy,4.25),1.55,STEEL,n=48,bev=.05); rod((cx,cy,4.25),(cx,cy,4.5),1.65,DARK,1.3,n=48); rod((cx,cy,4.5),(cx,cy,4.62),.85,G['cy'],n=48); ring((cx,cy,4.56),1.0,.09,STEEL)
for i in range(16):
    a=i*math.pi/8; box((cx+1.56*math.cos(a),cy+1.56*math.sin(a),3.92),(.06,.3,.2),G['warm'],0,(0,0,a))
for i in range(4):
    a=i*math.pi/2+math.pi/4; x,y=cx+2.7*math.cos(a),cy+2.7*math.sin(a); box((x,y,.45),(.35,.35,.8),YEL,.05); box((x,y,.88),(.2,.2,.08),G['amb'],.02)

# ---------- lamp + holo barriers ----------
lx,ly=6.4,-.6
rod((lx,ly,0),(lx,ly,.5),.34,DARK,n=8); rod((lx,ly,.5),(lx,ly,6.2),.11,RUST); box((lx,ly,2.7),(.5,.4,.8),DARK,.05); box((lx,ly-.22,2.8),(.25,.03,.3),G['cy'],0)
rod((lx,ly,6.2),(lx-.7,ly-.5,6.7),.08,RUST); rod((lx-.7,ly-.5,6.7),(lx-2,ly-1.4,6.6),.08,RUST); a=math.atan2(-.9,-1.3)
box((lx-2.2,ly-1.55,6.52),(1.3,.4,.18),DARK,.05,(0,0,a)); box((lx-2.2,ly-1.55,6.41),(1.1,.28,.05),G['wh'],0,(0,0,a))
light((lx-2.2,ly-1.55,6.3),'ffc070',1500,.25,'SPOT',(lx-2.6,ly-1.9,0),105)
for i in range(3):
    x=6.9+i*1.75; y=-1.0-i*.15; box((x,y,.15),(1.65,.4,.28),DARK,.04); box((x,y,1.05),(1.5,.03,1.4),H_CY,0)
    for s in(-1,1): box((x+s*.76,y,1.05),(.05,.06,1.5),G['cy'],.01)
    for zz in(.33,1.78): box((x,y,zz),(1.55,.06,.05),G['cy'],.01)
    text('CẤM VÀO',(x,y-.03,1.05),.27,G['cy'],ext=.005)

# ---------- foreground rooftops & background city ----------
f1=B(4.2,-16.5,7,6,2.6,WALL2); f1.roofstuff(8,False); rail((.8,-13.7),(7.6,-13.7),2.8); f2=B(-5,-16,6.5,5,3,WALL3); f2.roofstuff(6,False); f2.win('S',0,1.8,1,1,G['warm']); f1.win('S',-1,1.4,1.2,.9,G['warm']); f1.win('S',1,1.4,1.2,.9,G['cyl'])
B(-17.5,-9.5,6,6,2.8,WALL).roofstuff(6); B(-19,-1.5,5,6,4.2,WALL3).roofstuff(5); f3=B(17,-11.5,5,5,2.4,WALL); f3.roofstuff(6,False)
for (x,y,w,d,hh) in((-21,7,7,7,10),(-22,17,8,7,9),(-16,16,6,6,11),(-14,24,7,7,13),(-5,24,8,6,10),(4,19,8,7,8),(13,15,8,7,7),(12.5,8.5,5,6,3.6),(20,9,7,7,6),(13,24,9,7,10),(22,-1,6,9,5),(-24,27,10,8,14),(-28,2,7,8,8),(3,28,8,7,13),(-13,33,9,7,16)):
    z=B(x,y,w,d,hh,random.choice([WALL,WALL2,WALL3])); z.roofstuff(5)
    for f,L in(('F',w),('S',d)):
        for r in range(int(hh/1.9)):
            for c_ in range(int(L/1.7)):
                if random.random()<.55: z.win(f,-L/2+1.1+c_*1.7,1.4+r*1.9,.8,1.,bars=1)
        if hh>7 and random.random()<.7:
            g=random.choice(['pink','cy','org','pur']); z.b(f,L*.3,hh*.62,.25,hh*.5,.2,G[g],.25)
for a_,b_,s_ in(((-6.2,3.6,7),(-1.4,9,6),.7),((-4.6,14,7.6),(0,11,6),.6),((-14.5,-.3,6.8),(-11.5,-5,3.5),.6),((7.8,8,5.9),(12,2,4.4),.7),((-15,7,8.8),(-10.5,14,7.6),.8)):  # hanging cables
    for j in range(3):
        P=[Vector(a_).lerp(Vector(b_),i/14)+Vector((j*.15,0,-4*(s_+j*.2)*(i/14)*(1-i/14))) for i in range(15)]
        for i in range(14): rod(P[i],P[i+1],.025,BLK,n=6)
rod((-7,10.3,1),(3,12.5,1),.3,RUST); 
crate(8.6,4.6,.9,0,.3); crate(9.4,5,.7,0,1); crate(-1.6,6.2,.8,0,.2); barrel(8.3,3.4,RUST); crate(-7.4,-8.9,.9,0,.5); barrel(-6.6,-8,GRN); crate(10.4,-9.8,1.1,0,.3); crate(10.7,-9.9,.7,1.1,.8)

# ---------- robots ----------
def robot(loc,rz,sc,shell=WHITE,acc=ORNG,eye='cy',pose='hero'):
    e=bpy.data.objects.new('ROBOT_'+pose,None); C.objects.link(e); e.location=loc; e.rotation_euler.z=rz; e.scale=(sc,)*3; PAR[0]=e; g=G[eye]
    def sh(c,s,mat=None,b=.05,rot=(0,0,0),t=None): return box(c,s,mat or shell,b,rot,5,t)
    hip=.98
    # legs
    for s in(-1,1):
        st=.05 if s>0 else -.07; H=Vector((s*.13,0,hip-.02)); K=Vector((s*.18,-.05+st*-1,.54)); A=Vector((s*.2,.02-st,.13))
        ball(H,.09,GREY); rod(H,K,.06,BLK,.05); rod(K,A,.05,BLK,.04)
        ax=(K-H).to_track_quat('-Z','Y').to_euler(); mid=H.lerp(K,.5); sh(mid+Vector((s*.015,-.02,0)),(.17,.19,.32),None,.06,ax,.8)
        sh(mid+Vector((s*.105,-.02,.02)),(.02,.09,.2),acc,.008,ax)
        rod(K-Vector((.085,0,0)),K+Vector((.085,0,0)),.068,GREY,n=24,bev=.012); sh(K+Vector((0,-.065,.01)),(.11,.05,.13),acc,.022)
        for q_ in(-1,1): ring(K+Vector((q_*.088,0,0)),.04,.009,g,(0,math.pi/2,0))
        ax=(A-K).to_track_quat('-Z','Y').to_euler(); m2=K.lerp(A,.55); sh(m2+Vector((0,-.015,0)),(.16,.19,.29),None,.055,ax,.74); sh(m2+Vector((0,-.115,.03)),(.035,.012,.16),g,.005,ax)
        rod(K.lerp(A,.35)+Vector((0,.11,0)),A+Vector((0,.08,.02)),.018,STEEL)
        ball(A,.06,GREY); sh((A.x,A.y-.05,.075),(.16,.31,.11),None,.045); sh((A.x,A.y-.17,.055),(.165,.1,.075),GREY,.03); sh((A.x,A.y-.05,.018),(.175,.33,.035),BLK,.012); sh((A.x,A.y-.05,.04),(.18,.26,.012),g,.004)
    # pelvis, waist, torso
    sh((0,0,hip),(.24,.18,.15),GREY,.05); sh((0,-.085,hip-.02),(.1,.06,.16),shell,.025,(.1,0,0),.6)
    for s in(-1,1): sh((s*.16,0,hip+.05),(.07,.2,.13),acc,.03,(0,s*.2,0))
    for i in range(4): rod((0,0,hip+.07+i*.045),(0,0,hip+.105+i*.045),.1-.004*i,BLK,n=28,bev=.008)
    sh((0,0,1.42),(.42,.27,.36),shell,.09,(0,0,0),.72); sh((0,-.02,1.23),(.24,.22,.1),GREY,.035)
    for s in(-1,1): sh((s*.115,-.125,1.49),(.17,.07,.17),shell,.035,(.15,0,s*.16)); sh((s*.12,-.168,1.42),(.11,.012,.014),g,.004,(0,0,s*.16)); sh((s*.17,-.1,1.33),(.03,.08,.12),acc,.012,(0,s*.25,0))
    rod((0,-.11,1.4),(0,-.165,1.4),.072,GREY,n=32,bev=.01); ring((0,-.17,1.4),.055,.011,STEEL,(math.pi/2,0,0)); rod((0,-.15,1.4),(0,-.172,1.4),.044,g,n=28)
    sh((0,.18,1.44),(.32,.16,.36),GREY,.05); ring((0,.262,1.46),.08,.014,g,(math.pi/2,0,0))
    for s in(-1,1): rod((s*.11,.24,1.2),(s*.11,.2,1.3),.05,BLK,.035); rod((s*.11,.24,1.195),(s*.11,.24,1.2),.04,g); rod((s*.13,.2,1.6),(s*.15,.24,1.92 if s>0 else 1.74),.008,STEEL)
    ball((.15,.24,1.92),.014,G['red'])
    # head
    rod((0,0,1.58),(0,0,1.69),.058,BLK,n=24); ring((0,0,1.62),.07,.014,GREY)
    ball((0,.005,1.8),.148,shell,(.93,1.03,1.06)); ball((0,-.034,1.805),.134,VISOR,(.93,.98,.88)); sh((0,-.1,1.69),(.13,.09,.05),GREY,.02)
    sh((0,.0,1.955),(.05,.2,.03),acc,.012)
    for s in(-1,1):
        rod((s*.125,.01,1.8),(s*.168,.01,1.8),.056,GREY,n=28,bev=.01); ring((s*.17,.01,1.8),.036,.008,g,(0,math.pi/2,0)); sh((s*.165,.04,1.9),(.014,.04,.16),acc,.006,(-.3,0,0))
        sh((s*.048,-.163,1.815),(.045,.014,.02),g,.007,(0,0,s*.28))
    # arms
    P={'hero':((-1,(-.33,.0,1.18),(-.36,-.12,.92)),(1,(.37,-.03,1.2),(.42,-.25,1.38))),
       'wave':((-1,(-.33,.02,1.18),(-.34,-.1,.92)),(1,(.45,0,1.42),(.5,-.08,1.75))),
       'work':((-1,(-.33,-.05,1.19),(-.22,-.3,1.16)),(1,(.33,-.05,1.19),(.22,-.3,1.16)))}[pose]
    for s,E_,W_ in P:
        Sh=Vector((s*.275,0,1.52)); E,W=Vector(E_),Vector(W_); ball(Sh,.085,GREY)
        sh(Sh+Vector((s*.045,0,.025)),(.17,.22,.17),shell,.06,(0,s*.3,0)); sh(Sh+Vector((s*.09,0,.1)),(.1,.17,.025),acc,.01,(0,s*.45,0))
        rod(Sh,E,.05,BLK,.042); ax=(E-Sh).to_track_quat('-Z','Y').to_euler(); sh(Sh.lerp(E,.6),(.115,.13,.15),shell,.04,ax,.85)
        ball(E,.057,GREY); ring(E+Vector((s*.045,0,0)),.032,.008,g,(0,math.pi/2,0)); rod(E,W,.038,BLK,.034)
        ax=(W-E).to_track_quat('-Z','Y').to_euler(); sh(E.lerp(W,.55),(.125,.135,.19),shell,.045,ax,.75); sh(E.lerp(W,.86),(.115,.12,.022),g,.008,ax)
        d=(W-E).normalized(); sh(W+d*.055,(.09,.05,.1),GREY,.02,ax); sd=Vector((1,0,0)) if abs(d.x)<.8 else Vector((0,1,0))
        for i in range(4): f0=W+d*.1+sd*(i-1.5)*.023; f1_=f0+d*.045+Vector((0,-.008,0)); rod(f0,f1_,.011,shell); rod(f1_,f1_+d*.035+Vector((0,-.02,0)),.009,BLK)
        rod(W+d*.05-sd*s*.045,W+d*.11-sd*s*.075+Vector((0,-.02,0)),.012,shell)
        if pose=='hero' and s>0:   # hologram in palm
            top=W+Vector((0,-.02,.27)); ball(top,.085,H_CY); ring(top,.12,.005,G['cy'],(.5,.3,0)); ring(top,.145,.004,G['pur'],(-.6,.5,0)); ball(top,.032,G['cy'])
    PAR[0]=None; return e
HX,HY=3.0,-3.6
robot((HX,HY,0),math.radians(30),1.95)
ring((HX,HY,.03),1.25,.025,G['cy']); ring((HX,HY,.03),1.42,.012,G['cy'])
robot((-1.0,1.9,0),math.radians(50),1.25,GREY,YEL,'org','work'); crate(-.5,1.3,.7,0,.4)
robot((8.9,-3.9,0),math.radians(-20),1.25,ORNG,WHITE,'cy','wave')
robot((5.0,4.9,.13),math.radians(10),1.25,GREY,RED,'pink','work')
def drone(x,y,z,g,sc=1,rz=0):
    e=bpy.data.objects.new('DRONE',None); C.objects.link(e); e.location=(x,y,z); e.scale=(sc,)*3; e.rotation_euler.z=rz; PAR[0]=e
    ball((0,0,0),.34,WHITE,(1,1,.72)); ball((0,-.2,-.02),.2,BLK); ball((0,-.33,-.03),.09,G[g]); ring((0,0,0),.35,.03,ORNG)
    for sx in(-1,1):
        for sy in(-1,1): p=(sx*.62,sy*.62,.1); rod((0,0,.02),p,.035,DARK); ring(p,.27,.035,GREY); rod((p[0],p[1],.02),(p[0],p[1],.16),.06,BLK); box((p[0],p[1],.13),(.48,.04,.01),STEEL,0,(0,0,R(0,3))); ball((p[0],p[1],0),.03,G[g])
    PAR[0]=None
drone(.3,-6.4,3.6,'cy',1.15,.7); drone(-1.6,3,6.2,'red',1.1,.3); drone(7.2,-10.2,3.4,'org',1.1,.9)
def dog(x,y,rz):
    e=bpy.data.objects.new('DOGBOT',None); C.objects.link(e); e.location=(x,y,0); e.rotation_euler.z=rz; e.scale=(1.25,)*3; PAR[0]=e
    box((0,0,.62),(.34,.85,.24),WHITE,.08,seg=5); box((0,.05,.76),(.2,.5,.08),ORNG,.03,seg=4); box((0,-.58,.78),(.26,.34,.22),WHITE,.07,(.1,0,0),5); box((0,-.75,.79),(.2,.03,.09),G['cy'],.012); rod((0,-.4,.66),(0,-.52,.74),.06,BLK)
    for sx in(-1,1):
        for sy in(-1,1): a=Vector((sx*.2,sy*.32,.6)); b_=Vector((sx*.24,sy*.32+.14,.34)); c_=Vector((sx*.24,sy*.32-.02,.04)); ball(a,.085,GREY); rod(a,b_,.055,WHITE,.04); ball(b_,.05,ORNG); rod(b_,c_,.035,BLK,.025); ball(c_,.045,BLK)
    rod((0,.42,.68),(0,.6,.95),.02,BLK); ball((0,.6,.96),.03,G['cy']); PAR[0]=None
dog(5.2,-5.2,math.radians(20))

# ---------- lighting ----------
light((-9,-1.2,7.6),'ff3fa4',420,3,to=(-8,-2,0)); light((-9.2,-1,2.9),'ffc070',170,2,to=(-9,-3,0)); light((-15,-1.5,4),'a02bff',260,2,to=(-12,-6,2))
light((-7.6,10.3,4.5),'a02bff',420,3,to=(-6,7,0)); light((-2.6,13,4),'ff5a14',420,2,to=(1,12,3)); light((2,4.2,2.6),'a030ff',420,3,to=(2.5,1,0)); light((2,4.4,5),'2f9dff',220,3,to=(2,2,1))
light((13.6,-4,3.2),'ffae40',330,2.5,to=(13,-6,0)); light((13.6,-4.6,1.8),'ffd9a0',130,1.5,to=(12,-8,0)); light((cx,cy,5.4),'35c8ff',160,1.5,to=(cx,cy,0)); 
for dx,dy in((2.4,0),(0,-2.4)): light((cx+dx,cy+dy,1.8),'35c8ff',110,1.2,to=(cx+2*dx,cy+2*dy,.3))
light((HX+3.2,HY-4.2,4.6),'cfe0ff',190,1.6,to=(HX,HY,1.9)); light((HX-3,HY+1.6,4.2),'ff48c0',240,1.2,to=(HX,HY,2.2)); light((HX+2.5,HY+2.4,3.6),'30b8ff',200,1.2,to=(HX,HY,2.2))
sun=light((0,0,30),'8f98ff',1.5,.15,'SUN',to=(12,8,0)); s2=light((0,0,30),'ff9a5c',.75,.2,'SUN',to=(-14,10,0))
w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=hexc('2a2566'); w.node_tree.nodes['Background'].inputs[1].default_value=.6

# ---------- camera & render ----------
cam=bpy.data.cameras.new('cam'); co=bpy.data.objects.new('cam',cam); C.objects.link(co); S.camera=co
if VIEW=='wide': tgt=Vector((-.4,.9,1.5)); el,az,dist,cam.lens=math.radians(38),math.radians(-47),62,86
else: tgt=Vector((HX+.05,HY,2.0)); el,az,dist,cam.lens=math.radians(9),math.radians(-66),14,85
co.location=tgt+Vector((math.cos(el)*math.cos(az),math.cos(el)*math.sin(az),math.sin(el)))*dist; co.rotation_euler=(tgt-co.location).to_track_quat('-Z','Y').to_euler(); cam.clip_end=300
if VIEW!='wide': cam.clip_start=dist-4; cam.dof.use_dof=True; cam.dof.focus_distance=dist-.3; cam.dof.aperture_fstop=.8
S.render.engine='CYCLES'; cy_=S.cycles; cy_.device='CPU'; cy_.samples=SPP; cy_.use_adaptive_sampling=True; cy_.adaptive_threshold=.02; cy_.use_denoising=True; cy_.denoiser='OPENIMAGEDENOISE'
cy_.max_bounces=5; cy_.sample_clamp_indirect=6; cy_.caustics_reflective=False; cy_.caustics_refractive=False
S.render.resolution_x=RES; S.render.resolution_y=RES if VIEW=='wide' else int(RES*1.25); S.render.image_settings.file_format='OPEN_EXR'; S.render.image_settings.color_depth='16'; S.render.filepath=OUT
if len(sys.argv)>5: 
    FONT.pack(); bpy.ops.wm.save_as_mainfile(filepath=sys.argv[5],compress=True)
print('objects',len(bpy.data.objects)); bpy.ops.render.render(write_still=True)
