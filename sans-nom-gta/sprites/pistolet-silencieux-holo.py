# version de profil : pistolet 9 mm + silencieux + viseur holographique
exec(open(__import__('os').path.join(__import__('os').path.dirname(__file__),'pistolet.py')).read().split("a,b=frame(False),frame(True)")[0].replace("W,H=40,24","W,H=58,30"))
OY=5
def frame2(flash):
    base=frame(False)
    im=Image.new('RGBA',(W,H),(0,0,0,0));im.alpha_composite(base,(0,OY))
    px=[[im.getpixel((x,y)) if im.getpixel((x,y))[3] else None for x in range(W)] for y in range(H)]
    def s(x,y,c):
        if 0<=x<W and 0<=y<H:px[y][x]=c
    def rect(x0,y0,x1,y1,c):
        for y in range(y0,y1+1):
            for x in range(x0,x1+1):s(x,y,c)
    S0,S1,S2,S3,S4=hexc('17191d'),hexc('212429'),hexc('2d3138'),hexc('41464f'),hexc('5e646f')
    # filetage + silencieux (tube) au bout du canon
    rect(29,OY+6,29,OY+8,M)
    rect(30,OY+3,48,OY+11,S2)
    for x in range(30,49):s(x,OY+3,S3);s(x,OY+4,S4);s(x,OY+5,S3);s(x,OY+10,S1);s(x,OY+11,S0)
    for x0 in(30,31,46,47):
        for y in range(OY+3,OY+12):s(x0,y,S1 if y>OY+5 else S2)
    rect(49,OY+5,49,OY+9,S1);s(49,OY+7,K)
    # viseur holographique sur la culasse
    hx0,hx1=12,21;y0=OY+4
    rect(hx0,y0-1,hx1,y0-1,S1)                       # semelle
    rect(hx0+1,y0-6,hx0+1,y0-2,S2);rect(hx1-1,y0-6,hx1-1,y0-2,S2)
    rect(hx0+1,y0-7,hx1-1,y0-7,S3);rect(hx0+2,y0-8,hx1-2,y0-8,S2)   # capot
    rect(hx1-1,y0-5,hx1,y0-2,S2);rect(hx1,y0-3,hx1,y0-2,S1)       # avant plus épais
    G1,G2_=hexc('3c9a94'),hexc('7fd8cf')
    for y in range(y0-6,y0-1):
        for x in range(hx0+2,hx1-1):s(x,y,G1)                         # vitre teintée
    for k in range(4):s(hx0+2+k,y0-3-k,G2_)                           # reflet en diagonale
    s(hx0+2,y0-2,G2_)
    s(hx1-3,y0-4,hexc('ff3a48'))                       # point rouge vu de biais
    s(hx1,y0-4,L)                                     # bouton sur le côté
    if flash:   # petite bouffée de gaz à la sortie du silencieux
        for (x,y,c) in[(50,OY+7,hexc('fff3a0')),(51,OY+7,hexc('ffb030')),(50,OY+6,hexc('c8ccd4')),(51,OY+5,hexc('aeb3bc')),(52,OY+6,hexc('c8ccd4')),(51,OY+8,hexc('aeb3bc')),(53,OY+7,hexc('c8ccd4'))]:s(x,y,c)
    out=[row[:] for row in px]
    for y in range(H):
        for x in range(W):
            if px[y][x] is None:
                for dx,dy in((1,0),(-1,0),(0,1),(0,-1)):
                    xx,yy=x+dx,y+dy
                    if 0<=xx<W and 0<=yy<H and px[yy][xx] is not None and not(flash and xx>=50):out[y][x]=K;break
    o=Image.new('RGBA',(W,H),(0,0,0,0))
    for y in range(H):
        for x in range(W):
            if out[y][x]:o.putpixel((x,y),out[y][x])
    return o
a,b=frame2(False),frame2(True)
d='/home/user/Eldoria-/sans-nom-gta/sprites/'
a.save(d+'pistolet-silencieux-holo.png');sh=Image.new('RGBA',(W*2,H),(0,0,0,0));sh.paste(a,(0,0));sh.paste(b,(W,0));sh.save(d+'pistolet-silencieux-holo-planche.png')
S=10;pv=Image.new('RGBA',(W*2*S+S*6,H*S+S*4),hexc('3a4152'))
for i,im in enumerate((a,b)):pv.alpha_composite(im.resize((W*S,H*S),Image.NEAREST),(S*2+i*(W*S+S*2),S*2))
pv.save(d+'pistolet-silencieux-holo-apercu.png')
