# Modélisation des carrosseries dans Blender (bpy), une par type de caisse du jeu.
# Repère Blender : x = largeur, y = longueur (avant = +y), z = hauteur.
# Export : JSON compact (positions int16, indices uint16, par matériau), repère du jeu (x, z, y).
import bpy, bmesh, json, math, base64, struct, sys
from mathutils import Vector

BODY = json.load(open(sys.argv[-2]))
OUT = sys.argv[-1]
MATS = ['paint', 'roof', 'glass', 'dark']

def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def mats_for(obj):
    for n in MATS:
        m = bpy.data.materials.get(n) or bpy.data.materials.new(n)
        obj.data.materials.append(m)

def lerp(a, b, t): return a + (b - a) * t

def interp(pts, x):
    pts = sorted(pts)
    if x <= pts[0][0]: return pts[0][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x <= x1: return lerp(y0, y1, (x - x0) / max(1e-6, x1 - x0))
    return pts[-1][1]

def axles(B):
    L = B['L']; t = B.get('tall')
    return (L / 2 - L * (.15 if t else .19), -L / 2 + L * (.15 if t else .2))

def body_shell(B, bm):
    """caisse : sections transversales le long de la voiture"""
    L, W, ride, belt = B['L'], B['W'], B['ride'], B['belt']
    r0, f0 = -L / 2, L / 2
    nose, tail = B['nose'], B['tail']
    top_pts = [(r0, tail), (r0 + min(.34, L * .08), lerp(tail, belt, .78)), (r0 + .5, belt), (f0 - .62, belt), (f0 - .2, lerp(nose, belt, .45)), (f0, nose)]
    if B.get('bed'):
        zb = r0 + L * B['bed']
        top_pts = [(r0, belt - .07), (zb, belt - .07), (zb + .1, belt), (f0 - .62, belt), (f0 - .2, lerp(nose, belt, .45)), (f0, nose)]
    bot_pts = [(r0, ride + .12), (r0 + .22, ride), (f0 - .24, ride), (f0, ride + .16)]
    ys = [r0, r0 + .06, r0 + .2, r0 + .42, r0 + .75] + [lerp(r0 + 1, f0 - 1, t / 6) for t in range(7)] + [f0 - .75, f0 - .45, f0 - .22, f0 - .08, f0]
    tall = B.get('tall')
    loops = []
    for y in ys:
        e = min(y - r0, f0 - y)
        taper = 1 - .07 * max(0, 1 - e / .5) ** 2          # coins arrondis vus de dessus
        w = W / 2 * taper
        top = interp(top_pts, y); bot = interp(bot_pts, y)
        # ailes bombées au-dessus des roues quand la roue dépasse la ligne de caisse
        wr = B['wr'] * B.get('wh', 1); need = 2 * wr + .08; st = top
        for za in axles(B):
            f = max(0, 1 - abs(y - za) / (wr + .32)); f = f * f * (3 - 2 * f)
            st = max(st, lerp(top, max(top, need), f))
        h = top - bot
        sec = [(0, bot), (w * .9, bot), (w * .985, bot + h * .12), (w, bot + h * .42), (w * .975, st - h * .12 - .02), (w * .86, st), (w * .5, top + (st - top) * .25), (0, top + (.0 if (tall or B.get('bed')) else .025))]
        full = sec + [(-x, z) for (x, z) in reversed(sec[1:-1])]
        loops.append([bm.verts.new((x, y, z)) for (x, z) in full])
    n = len(loops[0])
    for a, b in zip(loops, loops[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(list(reversed(loops[0])))
    bm.faces.new(loops[-1])

def cabin(B, bm, mat_paint, mat_roof, mat_glass):
    L, W, belt, roof = B['L'], B['W'], B['belt'], B['roof']
    r0 = -L / 2
    c = [r0 + f * L for f in B['cab']]
    tall = B.get('tall')
    if B.get('open'):
        # pare-brise seul : cadre peint + vitre
        y0, y1 = c[3] - .08, c[2] + .14
        wb = W * .86 / 2
        for (sx, lo, hi) in [(1, 0, 1)]:
            pass
        v = [bm.verts.new(p) for p in [(-wb, y0, belt), (wb, y0, belt), (wb * .94, y1, belt + .44), (-wb * .94, y1, belt + .44)]]
        f = bm.faces.new(v); f.material_index = mat_paint
        r = bmesh.ops.inset_individual(bm, faces=[f], thickness=.05, depth=0)
        f.material_index = mat_glass
        for ff in r['faces']: ff.material_index = mat_paint
        f2 = bm.faces.new(list(reversed([bm.verts.new((p.co.x, p.co.y - .03, p.co.z)) for p in v])))
        f2.material_index = mat_paint
        return
    wb, wt = W * (.9 if tall else .86) / 2, W * (.86 if tall else .72) / 2
    prof = [(c[0], belt - .02), (c[1], roof), (c[2], roof), (c[3], belt - .02)]
    def wz(z): return lerp(wb, wt, (z - belt) / max(.01, roof - belt))
    L_ = [bm.verts.new((-wz(z), y, z)) for (y, z) in prof]
    R_ = [bm.verts.new((wz(z), y, z)) for (y, z) in prof]
    fl = bm.faces.new([L_[0], L_[3], L_[2], L_[1]])      # flanc gauche
    fr = bm.faces.new([R_[0], R_[1], R_[2], R_[3]])      # flanc droit
    ftop = bm.faces.new([L_[1], L_[2], R_[2], R_[1]])    # toit
    ffront = bm.faces.new([L_[2], L_[3], R_[3], R_[2]])  # pare-brise
    frear = bm.faces.new([L_[0], L_[1], R_[1], R_[0]])   # lunette arrière
    bm.faces.new([L_[0], R_[0], R_[3], L_[3]])           # dessous
    for f in (fl, fr, ffront, frear): f.material_index = mat_paint
    ftop.material_index = mat_roof
    # vitres : on creuse un cadre (montants) dans chaque face vitrée
    glass_faces = [] if tall else [ffront, frear, fl, fr]
    if tall:
        def tp(t): return lerp(c[3], c[2], t), lerp(belt - .02, roof, t)
        tb = .84 if B.get('bus') else min(.62, 1.05 / max(.1, roof - belt))
        ya, za = tp(.06); yb, zb = tp(tb)
        v = [bm.verts.new(p) for p in [(-(wz(za) - .1), ya + .014, za), ((wz(za) - .1), ya + .014, za), ((wz(zb) - .1), yb + .014, zb), (-(wz(zb) - .1), yb + .014, zb)]]
        f = bm.faces.new(v); f.material_index = mat_glass
        zr0 = belt + .35; zr1 = min(roof - .3, zr0 + (roof - belt) * .32)
        v = [bm.verts.new(p) for p in [(-(wz(zr0) - .28), c[0] - .014, zr0), (-(wz(zr1) - .28), c[0] - .014, zr1), ((wz(zr1) - .28), c[0] - .014, zr1), ((wz(zr0) - .28), c[0] - .014, zr0)]]
        f = bm.faces.new(v); f.material_index = mat_glass
    for f in glass_faces:
        r = bmesh.ops.inset_individual(bm, faces=[f], thickness=.07 if f in (ffront, frear) else .085, depth=-.012)
        f.material_index = mat_glass
        for ff in r['faces']: ff.material_index = mat_paint
    # montant central (pied milieu) sur les cabines longues
    if not tall and (c[3] - c[0]) > L * .42:
        ym = lerp(c[0], c[3], .5)
        for sx in (-1, 1):
            zb, zt = belt + .04, roof - .05
            pts = [(sx * (wz(zb) + .004), ym - .06, zb), (sx * (wz(zb) + .004), ym + .06, zb), (sx * (wz(zt) + .004), ym + .05, zt), (sx * (wz(zt) + .004), ym - .05, zt)]
            v = [bm.verts.new(p) for p in pts]
            f = bm.faces.new(v if sx > 0 else list(reversed(v))); f.material_index = mat_paint
    # utilitaires : vitres en panneaux sur les flancs
    if tall:
        def panel(sx, ya, yb, za, zb):
            pts = [(sx * (wz(za) + .006), ya, za), (sx * (wz(za) + .006), yb, za), (sx * (wz(zb) + .006), yb, zb), (sx * (wz(zb) + .006), ya, zb)]
            v = [bm.verts.new(p) for p in pts]
            f = bm.faces.new(v if sx > 0 else list(reversed(v))); f.material_index = mat_glass
        zt = roof - .22; za = lerp(belt, roof, .42)
        if B.get('bus'):
            # bus : grandes vitres en série, portes vitrées côté trottoir, bandeau de destination
            zt = roof - .28; za = belt + .22; y = c[0] + .45
            while y + 1.0 < c[3] - .3:
                for sx in (-1, 1): panel(sx, y, min(y + 1.18, c[3] - .3), za, zt)
                y += 1.32
            def door(ya, yb):
                pts = [((wz(B['ride'] + .5) + .016), ya, B['ride'] + .45), ((wz(B['ride'] + .5) + .016), yb, B['ride'] + .45), ((wz(zt) + .016), yb, zt), ((wz(zt) + .016), ya, zt)]
                v = [bm.verts.new(p) for p in pts]; f = bm.faces.new(v); f.material_index = mat_glass
                v = [bm.verts.new((p[0] + .004, p[1], p[2])) for p in [pts[0], (pts[0][0], (ya + yb) / 2 - .03, pts[0][2]), (pts[3][0], (ya + yb) / 2 - .03, pts[3][2]), pts[3]]]
            door(c[3] - 1.15, c[3] - .2); door(-.65, .55)
            yb_, zb_ = lerp(c[3], c[2], .97), lerp(belt - .02, roof, .97); ya_, za_ = lerp(c[3], c[2], .86), lerp(belt - .02, roof, .86)
            v = [bm.verts.new(p) for p in [(-(wz(za_) - .15), ya_ + .02, za_), ((wz(za_) - .15), ya_ + .02, za_), ((wz(zb_) - .15), yb_ + .02, zb_), (-(wz(zb_) - .15), yb_ + .02, zb_)]]
            f = bm.faces.new(v); f.material_index = 3
        else:
          for sx in (-1, 1):
            panel(sx, c[3] - 1.15, c[3] - .28, za, zt)                # vitre conducteur
            if B.get('pax_win'):
                panel(sx, c[0] + .5, c[3] - 1.4, za, zt)

def build(name, B):
    clear()
    me = bpy.data.meshes.new(name); ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    mats_for(ob)
    bm = bmesh.new()
    body_shell(B, bm)
    bm.to_mesh(me); bm.free()
    # biseau léger sur les arêtes de la caisse
    bv = ob.modifiers.new('bev', 'BEVEL'); bv.width = .035; bv.segments = 1; bv.limit_method = 'ANGLE'; bv.angle_limit = math.radians(35)
    bpy.context.view_layer.objects.active = ob; bpy.ops.object.modifier_apply(modifier='bev')
    # passages de roues découpés (cylindres), parois intérieures sombres
    L, W, wr = B['L'], B['W'], B['wr'] * B.get('wh', 1)
    zF = L / 2 - L * (.15 if B.get('tall') else .19); zR = -L / 2 + L * (.15 if B.get('tall') else .2)
    ra = wr + .07; za = min(wr, B['belt'] - .07 - ra)
    for k, (y, sx) in enumerate([(zF, 1), (zF, -1), (zR, 1), (zR, -1)]):
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=ra, depth=.75, location=(sx * (W / 2 - .2), y, za), rotation=(0, math.pi / 2, 0))
        cut = bpy.context.active_object; cut.data.materials.append(bpy.data.materials['dark'])
        bo = ob.modifiers.new('arch%d' % k, 'BOOLEAN'); bo.operation = 'DIFFERENCE'; bo.object = cut; bo.solver = 'EXACT'
        try: bo.material_mode = 'TRANSFER'
        except Exception: pass
        bpy.context.view_layer.objects.active = ob; bpy.ops.object.modifier_apply(modifier=bo.name)
        bpy.data.objects.remove(cut, do_unlink=True)
    # habitacle
    bm = bmesh.new(); bm.from_mesh(me)
    cabin(B, bm, 0, 1, 2)
    bm.to_mesh(me); bm.free()
    # orientation : toutes les faces (hors parois des passages de roues) tournées vers l'extérieur
    bm = bmesh.new(); bm.from_mesh(me)
    zc = (B['ride'] + B['belt']) / 2
    dark = MATS.index('dark')
    for f in bm.faces:
        if f.material_index == dark: continue
        c = f.calc_center_median(); d = Vector((c.x, c.y * .35, c.z - zc))
        if f.normal.dot(d) < 0: f.normal_flip()
    bm.to_mesh(me); bm.free()
    me.validate()
    return ob

def export(ob):
    me = ob.data
    me.calc_loop_triangles()
    groups = {n: ([], []) for n in MATS}
    vmap = {n: {} for n in MATS}
    for tri in me.loop_triangles:
        n = MATS[min(tri.material_index, len(MATS) - 1)]
        P, I = groups[n]
        for vi in reversed(tri.vertices):          # (x,z,y) inverse l'orientation : on retourne le triangle
            co = me.vertices[vi].co
            key = (round(co.x, 4), round(co.y, 4), round(co.z, 4))
            if key not in vmap[n]:
                vmap[n][key] = len(P) // 3
                P += [co.x, co.z, co.y]                      # repère du jeu
            I.append(vmap[n][key])
    out = {}
    for n, (P, I) in groups.items():
        if not I: continue
        q = struct.pack('<%dh' % len(P), *[max(-32767, min(32767, round(v * 4000))) for v in P])
        ix = struct.pack('<%dH' % len(I), *I)
        out[n] = [base64.b64encode(q).decode(), base64.b64encode(ix).decode()]
    return out, len(me.loop_triangles)

res = {}
for name, B in BODY.items():
    ob = build(name, B)
    data, nt = export(ob)
    res[name] = data
    print(name, nt, 'triangles', {k: len(v[1]) for k, v in data.items()})
json.dump(res, open(OUT, 'w'), separators=(',', ':'))
print('ok', len(json.dumps(res)))
