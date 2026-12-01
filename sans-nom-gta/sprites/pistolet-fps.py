import math
from PIL import Image, ImageDraw
W,H=192,144         # basse résolution = vraie taille du sprite
F=144.0             # focale
def hexc(h):h=h.lstrip('#');return (int(h[0:2],16),int(h[2:4],16),int(h[4:6],16))
RAMPS={ # du plus sombre au plus clair
 'metal':['#1c1f27','#2e323d','#454b59','#646c7e','#9aa3b6','#d0d6e2'],
 'poly': ['#15171c','#1f2228','#2b2f37','#3a3f4a','#4f5562','#6a7180'],
 'skin': ['#5e3a24','#8d5a3b','#b57a52','#d39b74','#e9bf9a','#f6dcc4'],
 'sleeve':['#121219','#1b1b26','#262636','#33334a','#44445e','#5a5a78'],
 'dark': ['#08090c','#0d0f14','#14161c','#1a1d24','#22262e','#2a2e38'],
 'cuff': ['#1a1a24','#24243a','#30304a','#3e3e5c','#50506e','#666688'],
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
    return [( [c[i] for i in f],mat,bias) for f in FACES]
def quad(pts,mat,bias=0):return [(pts,mat,bias)]
recoil=0
def model(fire):
    r=-0.9 if fire else 0   # culasse qui recule au tir
    T=[]
    # culasse (canon vers -z)
    T+=box(-1.3,1.3,0,3.0,-18+r,0+r,'metal')
    # mire arrière en deux montants, guidon
    T+=box(-1.0,-.32,3.0,3.6,-1.4+r,-.5+r,'dark',bias=-.2);T+=box(.32,1.0,3.0,3.6,-1.4+r,-.5+r,'dark',bias=-.2)
    T+=box(-.28,.28,3.0,3.7,-17.6+r,-16.6+r,'dark',bias=-.2)
    # fenêtre d'éjection (côté droit) et stries
    T+=quad([(1.33,1.6,-12+r),(1.33,2.8,-12+r),(1.33,2.8,-6.5+r),(1.33,1.6,-6.5+r)],'dark',bias=-.3)
    for k in range(4):z=-4.2+k*.9+r;T+=quad([(1.33,.5,z),(1.33,2.6,z),(1.33,2.6,z+.4),(1.33,.5,z+.4)],'dark',bias=-.3)
    for k in range(4):z=-4.2+k*.9+r;T+=quad([(-1.33,.5,z+.4),(-1.33,2.6,z+.4),(-1.33,2.6,z),(-1.33,.5,z)],'dark',bias=-.3)
    T+=quad([(-1.33,1.2,-13.5+r),(-1.33,2.5,-13.5+r),(-1.33,2.5,-12.2+r),(-1.33,1.2,-12.2+r)],'dark',bias=-.3)
    T+=box(-1.45,-1.2,-.9,-.2,-11,-6.5,'metal',bias=-.15)
    # carcasse, rail
    T+=box(-1.2,1.2,-1.7,0,-17,0,'poly')
    # pontet
    T+=box(-.55,.55,-4.4,-3.8,-11,-5,'poly');T+=box(-.55,.55,-4.4,-1.7,-11,-10.3,'poly')
    # poignée inclinée
    gl=lambda p:rx(p,-.33,(0,0,-2.5))
    T+=box(-1.45,1.45,-12,-1.7,-5.2,.2,'poly',gl)
    # main : paume et doigts autour de la poignée
    T+=box(-.7,2.0,-10.2,-2.4,-1.0,1.0,'skin',gl,bias=-.1)
    T+=box(1.45,2.0,-10.2,-2.4,-6.0,1.0,'skin',gl,bias=-.12)
    for k in range(3):T+=box(-1.85,2.25,-4.55-k*1.95,-3.05-k*1.95,-6.7,-4.4,'skin',gl,bias=-.25)
    T+=box(-1.6,2.1,-10.6,-9.2,-6.4,-4.6,'skin',gl,bias=-.25)
    # index sur la détente
    T+=box(1.15,1.95,-2.9,-1.9,-9.4,-4.4,'skin',bias=-.25)
    # pouce le long du côté gauche
    T+=box(-2.05,-1.25,-1.3,.15,-8.6,-1.2,'skin',bias=-.25)
    # poignet et manche du sweat
    T+=box(-1.7,2.0,-11.6,-8.5,-.5,3.0,'skin',gl)
    T+=box(-2.6,3.0,-15,-10.2,-1.2,9,'cuff',lambda p:rx(gl(p),-.2,(0,-11,2)))
    T+=box(-3.1,3.5,-18,-10.6,7,13,'sleeve',lambda p:rx(gl(p),-.35,(0,-11,2)))
    return T
CAMP=dict(yaw=.4,pitch=-.04,roll=.16,x=8.6,y=-5.9,z=-18)
def to_cam(p):
    c=CAMP;p=ry(p,c['yaw']);p=rx(p,c['pitch']);p=rz(p,c['roll'])
    return (p[0]+c['x'],p[1]+c['y'],p[2]+c['z'])
def proj(p):return (W/2+F*p[0]/-p[2],H/2-F*p[1]/-p[2])
def render(fire):
    im=Image.new('RGBA',(W,H),(0,0,0,0));dr=ImageDraw.Draw(im)
    polys=[]
    for pts,mat,bias in model(fire):
        c=[to_cam(p) for p in pts]
        if any(q[2]>-1.5 for q in c):continue
        a,b,d=c[0],c[1],c[3]
        u=(b[0]-a[0],b[1]-a[1],b[2]-a[2]);v=(d[0]-a[0],d[1]-a[1],d[2]-a[2])
        n=(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]);nl=math.sqrt(sum(x*x for x in n)) or 1;n=tuple(x/nl for x in n)
        cen=tuple(sum(q[i] for q in c)/4 for i in range(3))
        if n[0]*cen[0]+n[1]*cen[1]+n[2]*cen[2]>=0:
            if mat=='dark' and len(pts)==4 and bias<=-.3:n=tuple(-x for x in n)  # décors plats : toujours visibles
            else:continue
        lam=max(0,sum(n[i]*LIGHT[i] for i in range(3)));lv=min(5,int(1+lam*4.6))
        depth=math.sqrt(sum(x*x for x in cen))+bias
        polys.append((depth,[proj(q) for q in c],hexc(RAMPS[mat][lv]),mat,hexc(RAMPS[mat][max(0,lv-2)])))
    polys.sort(key=lambda t:-t[0])
    for _,pp,col,mat,ed in polys:dr.polygon(pp,fill=col+(255,),outline=None if mat=='dark' else ed+(255,))
    # points blancs des organes de visée
    def dot(p,col=(240,240,240)):
        x,y=proj(to_cam(p));x,y=int(round(x)),int(round(y))
        if 0<=x<W and 0<=y<H:im.putpixel((x,y),col+(255,))
    r=-0.9 if fire else 0
    dot((-.68,3.5,-.35+r));dot((.68,3.5,-.35+r));dot((0,3.5,-16.55+r))
    # contour
    px=im.load();out=im.copy();po=out.load();K=hexc('0d0f14')+(255,)
    for y in range(H):
        for x in range(W):
            if px[x,y][3]==0:
                for dx,dy in((1,0),(-1,0),(0,1),(0,-1)):
                    xx,yy=x+dx,y+dy
                    if 0<=xx<W and 0<=yy<H and px[xx,yy][3]:po[x,y]=K;break
    if fire:
        mx,my=proj(to_cam((0,1.5,-18.6)));mx,my=int(mx),int(my);d2=ImageDraw.Draw(out)
        for rad,col in((7,'#ff5a2a'),(5,'#ffb030'),(3,'#fff3a0'),(1.5,'#ffffff')):
            pts=[]
            for k in range(16):
                a=k*math.pi/8;rr=rad*(1.0 if k%2==0 else .45)*(1.35 if k%4==0 else 1)
                pts.append((mx+math.cos(a)*rr,my+math.sin(a)*rr*.8))
            d2.polygon(pts,fill=hexc(col)+(255,))
    return out
import sys
if len(sys.argv)>1:
    exec(open(sys.argv[1]).read());sys.exit()
a,b=render(False),render(True)
d='/home/user/Eldoria-/sans-nom-gta/sprites/'
a.save(d+'pistolet-fps.png');sh=Image.new('RGBA',(W*2,H),(0,0,0,0));sh.paste(a,(0,0));sh.paste(b,(W,0));sh.save(d+'pistolet-fps-planche.png')
S=5;bg=Image.new('RGBA',(W*S*2+S*6,H*S+S*4),hexc('3a4152'))
for i,im in enumerate((a,b)):bg.alpha_composite(im.resize((W*S,H*S),Image.NEAREST),(S*2+i*(W*S+S*2),S*2))
bg.save(d+'pistolet-fps-apercu.png')
