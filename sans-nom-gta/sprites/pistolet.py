from PIL import Image
W,H=40,24
def hexc(h,a=255):h=h.lstrip('#');return (int(h[0:2],16),int(h[2:4],16),int(h[4:6],16),a)
K=hexc('0d0f14');D=hexc('2a2e38');M=hexc('4a505e');L=hexc('7a8294');Hh=hexc('b8c0d0');F=hexc('353a46')
G=hexc('262a33');G2=hexc('343946');GE=hexc('4a505e');MB=hexc('1a1c22');W_=hexc('ffffff')
def frame(flash):
    px=[[None]*W for _ in range(H)]
    def s(x,y,c):
        if 0<=x<W and 0<=y<H:px[y][x]=c
    def rect(x0,y0,x1,y1,c):
        for y in range(y0,y1+1):
            for x in range(x0,x1+1):s(x,y,c)
    # culasse
    rect(5,4,28,9,M)
    for x in range(5,29):s(x,4,Hh);s(x,5,L);s(x,8,D);s(x,9,D)
    for x in range(7,12,2):
        for y in range(5,9):s(x,y,D)          # stries de prise
    rect(15,5,19,6,D);s(16,5,K);s(17,5,K);s(18,5,K)  # fenêtre d'éjection
    for y in range(4,10):s(28,y,D)
    s(28,7,K)                                 # canon
    s(6,3,D);s(7,3,D);s(26,3,D)               # hausse et guidon
    s(4,5,D);s(4,6,D)                         # chien
    # carcasse et rail
    rect(9,10,27,11,F)
    for x in range(9,28):s(x,10,D)
    for x in range(20,27,2):s(x,11,G2)        # rail
    rect(13,10,16,10,L)                       # arrêtoir de culasse
    rect(5,10,8,11,F);s(5,10,D)               # queue de castor
    # pontet
    for x in range(13,21):s(x,15,F)
    for y in range(12,16):s(20,y,F)
    for y in range(12,15):s(13,y,F)
    s(15,12,L);s(15,13,L);s(16,14,L)          # détente
    s(12,12,L)                                # bouton de chargeur
    # poignée inclinée
    for y in range(12,22):
        sh=(y-12)//3
        x0,x1=6-sh,12-sh
        for x in range(x0,x1+1):s(x,y,G2 if (x+y)%2==0 and x0<x<x1 else G)
        s(x0,y,GE)
    rect(2,21,9,22,MB)                        # semelle du chargeur
    for x in range(2,10):s(x,21,L)
    for x in range(14,20):s(x,15,L if x<19 else F)  # reflet sur le pontet
    if flash:
        Y=hexc('fff3a0');O=hexc('ffb030');R=hexc('ff5a2a');Wt=hexc('ffffff')
        for (x,y,c) in [(29,7,Wt),(30,7,Wt),(31,7,Y),(32,7,Y),(33,7,O),(34,7,O),(35,7,R),(36,7,R),
                        (30,6,Y),(31,6,Y),(32,5,O),(33,4,R),(30,8,Y),(31,8,Y),(32,9,O),(33,10,R),
                        (31,5,O),(31,9,O),(29,6,Y),(29,8,Y),(32,6,O),(32,8,O),(34,6,R),(34,8,R)]:s(x,y,c)
    # contour automatique
    out=[row[:] for row in px]
    for y in range(H):
        for x in range(W):
            if px[y][x] is None:
                for dx,dy in((1,0),(-1,0),(0,1),(0,-1)):
                    xx,yy=x+dx,y+dy
                    if 0<=xx<W and 0<=yy<H and px[yy][xx] is not None and px[yy][xx][0:3]!=(255,90,42) and not (flash and xx>=29):
                        out[y][x]=K;break
    im=Image.new('RGBA',(W,H),(0,0,0,0))
    for y in range(H):
        for x in range(W):
            if out[y][x]:im.putpixel((x,y),out[y][x])
    return im
a,b=frame(False),frame(True)
sheet=Image.new('RGBA',(W*2,H),(0,0,0,0));sheet.paste(a,(0,0));sheet.paste(b,(W,0))
d='/home/user/Eldoria-/sans-nom-gta/sprites/'
a.save(d+'pistolet.png');sheet.save(d+'pistolet-planche.png')
S=12;pv=Image.new('RGBA',(W*2*S+3*S*2,H*S+4*S),hexc('3a4152'))
for i,im in enumerate((a,b)):pv.alpha_composite(im.resize((W*S,H*S),Image.NEAREST),(S*2+i*(W*S+S*2),S*2))
pv.save(d+'pistolet-apercu.png')
print(pv.size)
