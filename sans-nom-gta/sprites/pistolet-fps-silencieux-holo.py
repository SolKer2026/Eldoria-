import math
from PIL import Image, ImageDraw
W,H=192,144;F=144.0
def hexc(h):h=h.lstrip('#');return (int(h[0:2],16),int(h[2:4],16),int(h[4:6],16))
RAMPS={
 'metal':['#1c1f27','#2e323d','#454b59','#646c7e','#9aa3b6','#d0d6e2'],
 'poly': ['#15171c','#1f2228','#2b2f37','#3a3f4a','#4f5562','#6a7180'],
 'skin': ['#5e3a24','#8d5a3b','#b57a52','#d39b74','#e9bf9a','#f6dcc4'],
 'sleeve':['#121219','#1b1b26','#262636','#33334a','#44445e','#5a5a78'],
 'dark': ['#08090c','#0d0f14','#14161c','#1a1d24','#22262e','#2a2e38'],
 'cuff': ['#1a1a24','#24243a','#30304a','#3e3e5c','#50506e','#666688'],
 'barrel':['#3a3f48','#5a616e','#7d8696','#a6afbf','#cfd6e2','#f2f5fa'],
 'brass':['#5a3a10','#8a5a18','#b8862a','#d8a83a','#f0cc60','#fff0a0'],
 'mag':  ['#101216','#181b20','#22252c','#2e323a','#3e434d','#555b67'],
 'supp': ['#0e0f12','#17191d','#212429','#2d3138','#41464f','#5e646f'],
 'glass':['#000000']*6,
}
LIGHT=(-.45,.78,.44);l=math.sqrt(sum(c*c for c in LIGHT));LIGHT=tuple(c/l for c in LIGHT)
def rx(p,a,c=(0,0,0)):
    x,y,z=p[0]-c[0],p[1]-c[1],p[2]-c[2];ca,sa=math.cos(a),math.sin(a);return (x+c[0],y*ca-z*sa+c[1],y*sa+z*ca+c[2])
def ry(p,a,c=(0,0,0)):
    x,y,z=p[0]-c[0],p[1]-c[1],p[2]-c[2];ca,sa=math.cos(a),math.sin(a);return (x*ca+z*sa+c[0],y+c[1],-x*sa+z*ca+c[2])
def rz(p,a,c=(0,0,0)):
    x,y,z=p[0]-c[0],p[1]-c[1],p[2]-c[2];ca,sa=math.cos(a),math.sin(a);return (x*ca-y*sa+c[0],x*sa+y*ca+c[1],z+c[2])
FACES=[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]
def box(x0,x1,y0,y1,z0,z1,mat,local=None,bias=0):
    c=[(x,y,z) for x in(x0,x1) for y in(y0,y1) for z in(z0,z1)]
    if local:c=[local(p) for p in c]
    return [([c[i] for i in f],mat,bias) for f in FACES]
def prism(cx,cy,z0,z1,rad,n,mat,local=None,bias=0):
    ring=lambda z:[(cx+rad*math.cos(2*math.pi*(k+.5)/n),cy+rad*math.sin(2*math.pi*(k+.5)/n),z) for k in range(n)]
    A,B=ring(z0),ring(z1);fs=[[A[k],A[(k+1)%n],B[(k+1)%n],B[k]] for k in range(n)]+[A[::-1],B]
    cen=(cx,cy,(z0+z1)/2);out=[]
    for f in fs:
        a,b,d=f[0],f[1],f[-1];u=[b[i]-a[i] for i in range(3)];v=[d[i]-a[i] for i in range(3)]
        nn=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]];fc=[sum(p[i] for p in f)/len(f) for i in range(3)]
        if sum(nn[i]*(fc[i]-cen[i]) for i in range(3))<0:f=f[::-1]
        out.append(([local(p) for p in f] if local else f,mat,bias))
    return out
def quad(pts,mat,bias=0,local=None):
    if local:pts=[local(p) for p in pts]
    return [(pts,mat,bias)]
gl=lambda p:rx(p,-.33,(0,0,-2.5))          # repère de la poignée (inclinée)
def beam(p0,p1,w,h,mat,local=None,bias=0,up=(0,1,0)):
    d=[p1[i]-p0[i] for i in range(3)];L=math.sqrt(sum(x*x for x in d));d=[x/L for x in d]
    sd=[d[1]*up[2]-d[2]*up[1],d[2]*up[0]-d[0]*up[2],d[0]*up[1]-d[1]*up[0]];sl=math.sqrt(sum(x*x for x in sd)) or 1;sd=[x/sl for x in sd]
    uu=[sd[1]*d[2]-sd[2]*d[1],sd[2]*d[0]-sd[0]*d[2],sd[0]*d[1]-sd[1]*d[0]]
    c=[]
    for t in(0,1):
        for a in(-1,1):
            for b in(-1,1):
                base=p0 if t==0 else p1;c.append(tuple(base[i]+sd[i]*w*a+uu[i]*h*b for i in range(3)))
    # ordre des sommets compatible avec FACES (x=a, y=b, z=t)
    cc=[None]*8
    for t in(0,1):
        for ai,a in enumerate((-1,1)):
            for bi,b in enumerate((-1,1)):cc[ai*4+bi*2+t]=c[t*4+ai*2+bi]
    if local:cc=[local(p) for p in cc]
    return [([cc[i] for i in f],mat,bias) for f in FACES]

def CAMO(lst,o):return [(a,b,c,o) for (a,b,c) in lst]
def model(st):
    r=st.get('slide',0);mo=st.get('mag',0);wb=st.get('wrist',0);md=st.get('magDrop',0)    # r>0 : culasse reculée ; mo>0 : chargeur descendu
    T=[]
    # canon : visible quand la culasse recule
    T+=box(-.62,.62,1.0,2.25,-18.3,-13,'barrel',bias=.6)
    T+=quad([(-.35,1.3,-18.32),(.35,1.3,-18.32),(.35,1.95,-18.32),(-.35,1.95,-18.32)],'dark',bias=.4)
    # silencieux vissé sur le canon (ne recule pas)
    if ATT.get('supp'):
        T+=box(-.5,.5,1.1,2.15,-19.2,-18.3,'barrel',bias=.3)
        T+=prism(0,1.55,-29.5,-19.0,1.55,12,'supp',bias=.1)
        for z0 in(-19.5,-28.6):T+=prism(0,1.55,z0-.8,z0,1.66,12,'mag',bias=.05)
        T+=quad([(-.4,1.15,-29.52),(.4,1.15,-29.52),(.4,1.95,-29.52),(-.4,1.95,-29.52)],'dark',bias=-.3)
    # culasse
    T+=box(-1.3,1.3,0,3.0,-18+r,0+r,'metal')
    if not ATT.get('holo'):T+=box(-1.0,-.32,3.0,3.6,-1.4+r,-.5+r,'dark',bias=-.2);T+=box(.32,1.0,3.0,3.6,-1.4+r,-.5+r,'dark',bias=-.2)
    else:   # viseur holographique monté sur la culasse
        T+=box(-1.15,1.15,3.0,3.45,-6.8+r,-2.2+r,'supp',bias=-.15)
        T+=box(-1.15,-.82,3.45,5.25,-6.4+r,-3.1+r,'supp',bias=-.18);T+=box(.82,1.15,3.45,5.25,-6.4+r,-3.1+r,'supp',bias=-.18)
        T+=box(-1.15,1.15,4.92,5.3,-6.4+r,-3.1+r,'supp',bias=-.18)
        T+=box(-1.15,1.15,3.45,3.9,-6.8+r,-5.8+r,'supp',bias=-.17)
        T+=box(1.15,1.32,3.6,4.15,-4.4+r,-3.7+r,'barrel',bias=-.2)
        T+=quad([(-.82,3.45,-4.6+r),(.82,3.45,-4.6+r),(.82,4.92,-4.6+r),(-.82,4.92,-4.6+r)],'glass',bias=-.19)
        T+=box(-.35,.35,3.0,3.45,-1.3+r,-.5+r,'dark',bias=-.2)
    T+=box(-.28,.28,3.0,3.7,-17.6+r,-16.6+r,'dark',bias=-.2)
    for k in range(4):z=-4.2+k*.9+r;T+=quad([(-1.33,.5,z+.4),(-1.33,2.6,z+.4),(-1.33,2.6,z),(-1.33,.5,z)],'dark',bias=-.3)
    T+=quad([(-1.33,1.2,-13.5+r),(-1.33,2.5,-13.5+r),(-1.33,2.5,-12.2+r),(-1.33,1.2,-12.2+r)],'dark',bias=-.3)
    # fenêtre d'éjection ouverte quand la culasse est en arrière (on voit le canon/la chambre par-dessus)
    if r>1.2:T+=box(-.6,.6,2.25,2.95,-10.2,-10.2+min(r,4.0),'brass' if r>3 else 'barrel',bias=-.25)
    # carcasse, arrêtoir, pontet
    T+=box(-1.45,-1.2,-.9,-.2,-11,-6.5,'metal',bias=-.15)
    T+=box(-1.2,1.2,-1.7,0,-17,0,'poly')
    T+=box(-.55,.55,-4.4,-3.8,-11,-5,'poly');T+=box(-.55,.55,-4.4,-1.7,-11,-10.3,'poly')
    # poignée + puits de chargeur
    T+=box(-1.45,1.45,-12,-1.7,-5.2,.2,'poly',gl)
    if mo>.3:T+=quad([(-1.0,-12.02,-4.7),(1.0,-12.02,-4.7),(1.0,-12.02,-.3),(-1.0,-12.02,-.3)],'dark',bias=-.35,local=gl)
    # chargeur (descend le long de l'axe de la poignée)
    if st.get('magOn',True):
        Lm=(lambda p:rz(gl(p),md*.08,(0,-12,-2.5))) if md else gl;co=(md*.15,-md,0)
        M=[];M+=box(-.95,.95,-12.0-mo,-2.2-mo,-4.6,-.5,'mag',Lm,bias=.05 if mo<.3 else -.05)
        M+=box(-1.3,1.3,-12.7-mo,-12.0-mo,-5.3,.1,'mag',Lm,bias=-.05)
        if mo>2:M+=box(-.45,.45,-2.2-mo,-1.6-mo,-4.0,-1.4,'brass',Lm,bias=-.08)
        T+=CAMO(M,co)
    # main droite
    T+=box(-.7,2.0,-10.2,-2.4,-1.0,1.0,'skin',gl,bias=-.1)
    T+=box(1.45,2.0,-10.2,-2.4,-6.0,1.0,'skin',gl,bias=-.12)
    for k in range(3):T+=box(-1.85,2.25,-4.55-k*1.95,-3.05-k*1.95,-6.7,-4.4,'skin',gl,bias=-.25)
    T+=box(-1.6,2.1,-10.6,-9.2,-6.4,-4.6,'skin',gl,bias=-.25)
    T+=box(1.15,1.95,-2.9,-1.9,-9.4,-4.4,'skin',bias=-.25)
    T+=box(-2.05,-1.25,-1.3,.15,-8.6,-1.2,'skin',bias=-.25)
    T+=box(-1.7,2.0,-11.6,-8.5,-.5,3.0,'skin',gl)
    T+=box(-2.6,3.0,-15,-10.2,-1.2,9,'cuff',lambda p:rx(gl(p),-.2+wb,(0,-9.5,1.5)))
    T+=box(-3.1,3.5,-18,-10.6,7,13,'sleeve',lambda p:rx(gl(p),-.35+wb,(0,-9.5,1.5)))
    # main gauche
    lh=st.get('lh')
    if lh:
        kind,t=lh  # t : 0 loin -> 1 en place
        if kind=='mag':   # tient le chargeur neuf par en dessous
            off=(1-t)*16;m2=st.get('mag2',0)
            L=gl;Tl=[]
            Tl+=box(-.95,.95,-12.0-m2,-2.2-m2,-4.6,-.5,'mag',L,bias=-.06);Tl+=box(-1.3,1.3,-12.7-m2,-12.0-m2,-5.3,.1,'mag',L,bias=-.07)
            Tl+=box(-.45,.45,-2.2-m2,-1.6-m2,-4.0,-1.4,'brass',L,bias=-.09)
            Tl+=box(-2.3,2.3,-15.4-m2,-12.6-m2,-6.4,1.4,'skin',L,bias=-.3)
            Tl+=box(-2.5,-1.4,-14.5-m2,-8.5-m2,-5.2,-1.0,'skin',L,bias=-.32)
            Tl+=beam((0,-15-m2,-2.5),(-3,-24-m2,6),1.5,1.3,'skin',L,bias=-.28)
            Tl+=beam((-2.4,-22.5-m2,4.5),(-5,-30-m2,12),2.3,2.1,'cuff',L,bias=-.22)
            T+=CAMO(Tl,(-off*.25,-off,0))
        else:              # saisit l'arrière de la culasse et la tire
            off=(1-t)*10
            L=lambda p,off=off:(p[0]-off,p[1]+off*.25,p[2]+off*.3)
            T+=box(-1.55,1.55,2.95,4.0,-5.0+r,-1.6+r,'skin',L,bias=-.35)
            T+=box(-1.9,-1.35,.6,3.1,-4.8+r,-1.9+r,'skin',L,bias=-.36)
            T+=beam((-1.6,2.3,-3.0+r),(-4.4,-1.2,-.9+r),.75,.7,'skin',L,bias=-.3)
            T+=beam((-4.0,-.8,-1.1+r),(-10,-10,3.5+r),1.7,1.6,'sleeve',L,bias=-.26)
    # douille éjectée
    for (cx,cy,cz,a) in st.get('casings',[]):
        T+=box(-.35,.35,-.35,.35,-.9,.9,'brass',lambda p,cx=cx,cy=cy,cz=cz,a=a:ry(rx(p,a),a*.7) and tuple(v+o for v,o in zip(ry(rx(p,a),a*.7),(cx,cy,cz))),bias=-.5)
    return T

ATT=dict(supp=True,holo=True)
BASE=dict(yaw=.4,pitch=-.04,roll=.16,x=8.6,y=-5.9,z=-18)
def to_cam(p,ps):
    c=BASE;p=ry(p,c['yaw']+ps.get('yaw',0));p=rx(p,c['pitch']+ps.get('pitch',0));p=rz(p,c['roll']+ps.get('roll',0))
    return (p[0]+c['x']+ps.get('x',0),p[1]+c['y']+ps.get('y',0),p[2]+c['z']+ps.get('z',0))
def proj(p):return (W/2+F*p[0]/-p[2],H/2-F*p[1]/-p[2])

GL={}
def render(st):
    ps=st.get('pose',{});GL.clear()
    im=Image.new('RGBA',(W,H),(0,0,0,0));dr=ImageDraw.Draw(im);polys=[]
    for it in model(st):
        pts,mat,bias=it[:3];co=it[3] if len(it)>3 else (0,0,0)
        c=[tuple(a+b for a,b in zip(to_cam(p,ps),co)) for p in pts]
        if any(q[2]>-1.5 for q in c):continue
        a,b,d=c[0],c[1],c[3]
        u=(b[0]-a[0],b[1]-a[1],b[2]-a[2]);v=(d[0]-a[0],d[1]-a[1],d[2]-a[2])
        n=(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]);nl=math.sqrt(sum(x*x for x in n)) or 1;n=tuple(x/nl for x in n)
        cen=tuple(sum(q[i] for q in c)/len(c) for i in range(3))
        if n[0]*cen[0]+n[1]*cen[1]+n[2]*cen[2]>=0:
            if (mat=='dark' and bias<=-.3) or mat=='glass':n=tuple(-x for x in n)
            else:continue
        lam=max(0,sum(n[i]*LIGHT[i] for i in range(3)));lv=min(5,int(1+lam*4.6))
        if mat=='glass':GL['face']=abs(sum(n[i]*cen[i] for i in range(3)))/math.sqrt(sum(x*x for x in cen))
        polys.append((math.sqrt(sum(x*x for x in cen))+bias,[proj(q) for q in c],hexc(RAMPS[mat][lv]),mat,hexc(RAMPS[mat][max(0,lv-2)])))
    polys.sort(key=lambda t:-t[0])
    for _,pp,col,mat,ed in polys:
        if mat=='glass':
            lay=Image.new('RGBA',(W,H),(0,0,0,0));ld=ImageDraw.Draw(lay);ld.polygon(pp,fill=(70,190,180,80))
            xs=[p[0] for p in pp];ys=[p[1] for p in pp];ld.line([(min(xs)+1,min(ys)+2),(min(xs)+3,min(ys))],fill=(255,255,255,120))
            im=Image.alpha_composite(im,lay);dr=ImageDraw.Draw(im);GL['pp']=pp;continue
        dr.polygon(pp,fill=col+(255,),outline=None if mat=='dark' else ed+(255,))
    r=st.get('slide',0)
    for p in(((0,3.5,-16.55+r),) if ATT.get('holo') else ((-.68,3.5,-.35+r),(.68,3.5,-.35+r),(0,3.5,-16.55+r))):
        x,y=proj(to_cam(p,ps));x,y=int(round(x)),int(round(y))
        if 0<=x<W and 0<=y<H and im.getpixel((x,y))[3]:im.putpixel((x,y),(240,240,240,255))
    px=im.load();out=im.copy();po=out.load();K=hexc('0d0f14')+(255,)
    for y in range(H):
        for x in range(W):
            if px[x,y][3]==0:
                for dx,dy in((1,0),(-1,0),(0,1),(0,-1)):
                    xx,yy=x+dx,y+dy
                    if 0<=xx<W and 0<=yy<H and px[xx,yy][3]:po[x,y]=K;break
    if ATT.get('holo') and GL.get('pp') and GL.get('face',0)>.55 and not (st.get('lh') and st['lh'][0]=='slide'):
        cx,cy=proj(to_cam((0,4.18,-4.6+r),ps));d3=ImageDraw.Draw(out)
        d3.ellipse((cx-3.2,cy-3.2,cx+3.2,cy+3.2),outline=(255,60,70,255));d3.point((round(cx),round(cy)),fill=(255,200,200,255))
        for q in((1,0),(-1,0),(0,1),(0,-1)):d3.point((round(cx)+q[0],round(cy)+q[1]),fill=(255,70,80,200))
    fl=st.get('flash',0)
    if fl and ATT.get('supp'):fl*=.32
    if fl:
        mx,my=proj(to_cam((0,1.6,-30 if ATT.get('supp') else -18.8),ps));d2=ImageDraw.Draw(out)
        for rad,col in((8*fl,'#ff5a2a'),(5.5*fl,'#ffb030'),(3.4*fl,'#fff3a0'),(1.6*fl,'#ffffff')):
            pts=[]
            for k in range(16):
                a=k*math.pi/8+.2;rr=rad*(1.0 if k%2==0 else .42)*(1.45 if k%4==0 else 1)
                pts.append((mx+math.cos(a)*rr,my+math.sin(a)*rr*.8))
            d2.polygon(pts,fill=hexc(col)+(255,))
    sm=st.get('smoke',0)
    if sm:
        mx,my=proj(to_cam((0,2.4,-30 if ATT.get('supp') else -18.8),ps));d2=ImageDraw.Draw(out)
        for k,(ox,oy,rr) in enumerate(((0,-2,2.2),(-2,-5,2.8),(-1,-9,3.2))):
            if k<sm:d2.ellipse((mx+ox-rr,my+oy-rr,mx+ox+rr,my+oy+rr),fill=(190,195,205,int(150-40*k)))
    return out

def lerp(a,b,t):return {k:a.get(k,0)+(b.get(k,0)-a.get(k,0))*t for k in set(a)|set(b)}
def ease(t):return t*t*(3-2*t)
# --- tir : la culasse part en arrière (canon et douille visibles), l'arme se relève, puis tout revient
KICK=dict(pitch=.13,z=1.4,y=.5,roll=.03)
FIRE=[dict(),
      dict(slide=2.2,flash=1,pose=KICK,casings=[(1.5,3.0,-9,0.3)]),
      dict(slide=4.2,flash=.5,pose=lerp({},KICK,.9),casings=[(2.6,5.0,-8.7,1.0)],smoke=1),
      dict(slide=4.2,pose=lerp({},KICK,.65),casings=[(3.8,6.4,-8.2,1.9)],smoke=2),
      dict(slide=2.0,pose=lerp({},KICK,.35),casings=[(5.0,6.9,-7.4,2.8)],smoke=3),
      dict(slide=.5,pose=lerp({},KICK,.1),casings=[(6.0,6.2,-6.4,3.7)],smoke=3),
      dict()]
# --- rechargement : on bascule l'arme, le chargeur tombe, la main gauche en amène un neuf, puis on arme la culasse
RP=dict(yaw=1.0,pitch=.15,roll=.12,y=11,z=-17,x=-3.5)
RACK=dict(pitch=.12,roll=.05,yaw=-.06,y=1.4,z=.6,x=-.8)
def rp(t,**k):d=dict(pose=lerp({},RP,ease(t)),wrist=.5*ease(t));d.update(k);return d
REL=[rp(.35),rp(.7),rp(1),rp(1,mag=3),rp(1,mag=3,magDrop=5),rp(1,mag=3,magDrop=16),
     rp(1,magOn=False,lh=('mag',.15),mag2=3),rp(1,magOn=False,lh=('mag',.6),mag2=3),rp(1,magOn=False,lh=('mag',1),mag2=2.5),
     dict(rp(1,lh=('mag',1),mag2=0),pose=dict(RP,pitch=RP['pitch']+.07,y=RP['y']+.3)),
     dict(pose=lerp(RP,RACK,.5),wrist=.25,lh=('mag',.35),mag2=0),
     dict(pose=RACK,lh=('slide',.5)),dict(pose=RACK,lh=('slide',1)),dict(pose=RACK,lh=('slide',1),slide=3.4),
     dict(pose=dict(RACK,z=RACK['z']+.5,pitch=RACK['pitch']+.04),lh=('slide',.55),slide=0),dict(pose=lerp({},RACK,.45)),dict()]
RELOAD=[dict()]+REL

d='/home/user/Eldoria-/sans-nom-gta/sprites/';SUF='-silencieux-holo'
import sys
def sheet(frames,name):
    ims=[render(f) for f in frames];sh=Image.new('RGBA',(W*len(ims),H),(0,0,0,0))
    for i,im in enumerate(ims):sh.paste(im,(W*i,0))
    sh.save(d+name);return ims
fi=sheet(FIRE,'pistolet-fps-tir'+SUF+'.png');ri=sheet(RELOAD,'pistolet-fps-recharge'+SUF+'.png')
fi[0].save(d+'pistolet-fps'+SUF+'.png')
# aperçus animés sur une capture du jeu
bg=Image.open('fpsbg.png').convert('RGBA')
def gif(ims,durs,name):
    fr=[]
    for im in ims:
        c=bg.copy();c.alpha_composite(im.resize((768,576),Image.NEAREST));fr.append(c.convert('RGB').resize((576,432),Image.NEAREST))
    fr[0].save(d+name,save_all=True,append_images=fr[1:],duration=durs,loop=0)
gif(fi+[fi[0]]*5,[60,45,45,60,60,70]+[300]*6,'pistolet-fps-tir'+SUF+'.gif')
gif(ri,[250]+[90]*(len(ri)-2)+[500],'pistolet-fps-recharge'+SUF+'.gif')
# planche de contrôle
S=2;cols=6;allf=fi+ri;rows=(len(allf)+cols-1)//cols
pv=Image.new('RGBA',(cols*W*S,rows*H*S),hexc('3a4152'))
for i,im in enumerate(allf):pv.alpha_composite(im.resize((W*S,H*S),Image.NEAREST),((i%cols)*W*S,(i//cols)*H*S))
pv.save('anim_check.png');print(len(fi),len(ri))
