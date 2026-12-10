"""vis_check.py - visual-integrity QA gate for the Blender Shorts pipeline (anim_work/bshort.py, bshort203.py). LLM-free.
python studio_work/system/vis_check.py <video_dir> [--scene] [--frames] [--step N] [--pose-step N] [--script bshortX.py]
  no layer flag = both layers. Writes <dir>/vis_report.json {pass, errors:[{class,severity,frame,object,detail}], ...}; exit 1 = an "error" found.
  --scene  : builds the scene headless (bshort probe mode, nothing rendered/saved) under research/.blender.lock, then measures world/head-local
             geometry: face layout, facial hair, hair/hat vs face, clipping, floating/sunken, scale, facing, pose pops/neck/T-pose,
             expression flicker + visemes vs narration loudness, missing textures, flat decals, camera inside geometry / subject cut off / occluded.
             Facts -> <dir>/vis_scene.json (feeds the frame layer's face crops).
  --frames : pure python on video.mp4: pink/missing-texture pixels, flat frames, subject-off-frame (edge mass at the borders),
             vis_sheet.jpg (sampled frames, red border = error frame), vis_faces_<Name>.jpg face-crop sheets for a vision grader (GRADE_PROMPT).
Inside Blender (called by the CLI): blender -b anim_work/r6_work.blend --python vis_check.py -- scene <dir> <out.json> <script> <step> <pose_step>
"""
import json, math, os, subprocess, sys, time

R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
AW = os.path.join(R, 'anim_work')
BLENDER = os.environ.get('BLENDER', r'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe')
LOCK = os.path.join(R, 'research', '.blender.lock')
RF = 60
SKIP = ('dome', 'sky', 'cloud', 'star', 'sun', 'moon', 'rain', 'snow', 'dust', 'flood', 'ember', 'orb', 'spark', 'tag', 'ring6', 'phone6', 'particle', 'confetti', 'fog', 'mist', 'glow', 'beam', 'ray')
PARTS = ['Head', 'Torso', 'Left Arm', 'Right Arm', 'Left Leg', 'Right Leg']
LOW = ('sit', 'sleep', 'lie', 'snore', 'bed', 'kneel', 'crouch', 'fall', 'lay', 'dead', 'faint', 'crawl', 'hide', 'duck', 'squat')  # anims allowed off-ground / inside furniture
AIR = ('jump', 'fly', 'float', 'hover', 'fall', 'leap', 'swim', 'hang', 'climb', 'launch', 'bounce', 'hop', 'throw', 'carry', 'held', 'lift')
TALK = ('talk', 'yell', 'shout', 'whisper', 'argue', 'explain', 'point', 'phone', 'cheer', 'scold', 'plead', 'call')
HATW = ('hat', 'cap', 'bean', 'helm', 'crown', 'tiara', 'bonnet', 'hood', 'visor', 'bow', 'band')
SOFT = ('bank', 'bush', 'snow', 'hay', 'pile', 'water', 'pool', 'cushion', 'blanket', 'pillow', 'sofa', 'couch', 'bed', 'grass', 'leaf', 'foam', 'sand', 'mud', 'puddle', 'hedge')   # meant to be sunk into
FHW = ('_h2fh', '_hbeard', '_hmous', '_amus', 'beard', 'mous', 'stache')
# catalog default for modelled faces (bshort face3d / look_face2): head-local v = z - 4.5, u = viewer's right
CAT = dict(eye_v=0.07, mouth_v=-0.2, tol_eye=0.12, tol_mouth=0.15)
GRADE_PROMPT = """You are a strict visual QA grader for stylised Roblox-style 3D characters. Each tile is one face crop (label = character, frame).
For EVERY tile answer one JSON object; reply with a JSON list only:
{"tile": "<label>", "ok": true|false, "faults": [..], "note": "<=12 words"}
faults, use only these codes:
 feature_order   brows not above eyes, eyes not above nose/mouth, mouth above eyes
 mustache_low    mustache/beard top on or below the mouth (it must sit between nose and mouth, mouth visible under it)
 feature_off     an eye/brow/mouth floats off the head, sticks out of the face, or sits on the side of the head
 mouth_overflow  mouth wider than the face or crossing the jaw/chin edge
 double_face     two expressions/mouths/eye pairs drawn at once
 no_face         blank head (no eyes or no mouth) while the head faces the camera
 hair_over_eyes  hair, hat or brim covers the eyes
 clipping        hair/hat/hand/prop passes through the face or head
 texture         pink/magenta, checkerboard, missing or flat-grey texture on the face
 cut_off         face cut by the crop/frame edge so it can't be judged (not a fault of the video if it is the crop)
Judge only what you see; ok=true when faults is empty. Do not grade style or beauty."""


# =====================================================================================================================
# SCENE LAYER (runs inside Blender)
# =====================================================================================================================
def scene_main(vd, out, script, step, pstep):
    import bpy, numpy as np
    from mathutils import Vector, Matrix, Quaternion
    from mathutils.bvhtree import BVHTree
    from bpy_extras.object_utils import world_to_camera_view
    T0 = time.time()
    E = []

    def err(cls, sev, f, obj, detail): E.append(dict(cls=cls, sev=sev, frame=int(f), obj=obj, detail=detail))

    # ---- build the scene with the real renderer in probe mode (exits before rendering) ----
    sys.argv = [sys.argv[0], '--', vd, 'probe', '72x128', '1', '0', '-1']
    g = {'__file__': script, '__name__': '__main__'}
    try:
        exec(compile(open(script, encoding='utf-8').read(), script, 'exec'), g)
    except SystemExit:
        pass
    print('VIS built', round(time.time() - T0, 1), flush=True)
    if os.environ.get('VIS_INJECT'):   # test hook: python statements run on the built scene (fault injection on a COPY dir only)
        exec(open(os.environ['VIS_INJECT'], encoding='utf-8').read(), dict(g, bpy=bpy, Vector=Vector, Matrix=Matrix))
    sc = bpy.context.scene; cam = sc.camera
    PLAN = g['PLAN']; SH = g['SH']; NF = g['NF']
    names = list(g['CH'].keys()) if 'CH' in g else list(PLAN.get('people', []))
    LOOKS = g.get('LOOKS', {})
    shot_of = np.zeros(NF + 1, 'i4')
    for i, s in enumerate(SH): shot_of[s['a']:s['b']] = i
    cuts = sorted({s['a'] for s in SH})

    def tree(o): return [o] + [c for ch in o.children for c in tree(ch)]
    owner = {}
    CHS = {}
    for n in names:
        rt = bpy.data.objects.get(n)
        if rt is None: continue
        parts = {p: bpy.data.objects.get(n + '_' + p) for p in PARTS}
        if not all(parts.values()): continue
        CHS[n] = dict(root=rt, parts=parts)
        for o in tree(rt): owner[o.name] = n
    camtree = {o.name for o in tree(cam)}

    # ---- animation curve access (Blender 4.4+ layered actions and legacy) ----
    def fcurves(idb):
        ad = getattr(idb, 'animation_data', None)
        if not ad or not ad.action: return []
        act = ad.action
        try: return list(act.fcurves)
        except Exception: pass
        out_, slot = [], getattr(ad, 'action_slot', None)
        for ly in act.layers:
            for st in ly.strips:
                for cb in st.channelbags:
                    if slot is None or cb.slot == slot: out_ += list(cb.fcurves)
        return out_

    HFC = {}
    def hid(o, f):
        """render-hidden at frame f, from the keyed curve (attribute flush on frame_set is not relied on)"""
        if o.name not in HFC: HFC[o.name] = next((c for c in fcurves(o) if c.data_path == 'hide_render'), None)
        fc = HFC[o.name]
        return fc.evaluate(f) > 0.5 if fc else o.hide_render
    RQI = {p: (g['REST'][p].to_quaternion().inverted() if 'REST' in g else Quaternion()) for p in PARTS}   # rig parts' rest frames are not world-aligned
    AXES = {p: [RQI[p] @ Vector(a) for a in (((0, 0, -1),) if ('Arm' in p or 'Leg' in p) else ((0, 1, 0), (0, 0, 1)))] for p in PARTS}

    def series(idb, path, idx, default):
        fc = next((c for c in fcurves(idb) if c.data_path == path and c.array_index == idx), None)
        if fc is None: return np.full(NF, float(default))
        return np.array([fc.evaluate(f) for f in range(NF)])

    # ---- per-frame on-screen + face states (exact, every frame) ----
    onscr, faces, fstate = {}, {}, {}
    for n, C in CHS.items():
        onscr[n] = series(C['root'], 'location', 2, C['root'].location.z) > -500
        head = C['parts']['Head']
        F = {o.name[len(n) + 6:]: o for o in tree(head) if o.name.startswith(n + '_face_') and o.type == 'MESH'}
        faces[n] = F
        vis = {k: series(o, 'hide_render', 0, o.hide_render) < 0.5 for k, o in F.items()}
        fstate[n] = [tuple(sorted(k for k, v in vis.items() if v[f])) if onscr[n][f] else None for f in range(NF)]

    def runs(seq):
        out_, s0 = [], 0
        for f in range(1, len(seq) + 1):
            if f == len(seq) or seq[f] != seq[s0]:
                out_.append([s0, f - 1, seq[s0]]); s0 = f
        return out_
    face_runs = {n: [[a, b, '|'.join(v) if v is not None else None] for a, b, v in runs(fstate[n])] for n in CHS}

    def first_vis(n, fz):
        for f, st in enumerate(fstate[n]):
            if st and fz in st: return f
        return -1

    # ---- geometry helpers ----
    def verts_np(o, M):
        me = o.data; n_ = len(me.vertices)
        co = np.empty(n_ * 3, 'f4'); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3).astype('f8')
        Mn = np.array(M)
        return co @ Mn[:3, :3].T + Mn[:3, 3]

    def islands(o, M):
        """mesh islands in the frame M maps to: [dict(u0,u1,v0,v1,y0,y1,uc,vc,mats)] with u = -x, v = z - 4.5"""
        me = o.data; P = verts_np(o, M); n_ = len(P)
        if n_ == 0: return []
        par = list(range(n_))
        def fd(x):
            while par[x] != x: par[x] = par[par[x]]; x = par[x]
            return x
        ed = np.empty(len(me.edges) * 2, 'i4'); me.edges.foreach_get('vertices', ed)
        for a, b in ed.reshape(-1, 2).tolist():
            ra, rb = fd(a), fd(b)
            if ra != rb: par[ra] = rb
        lab = np.array([fd(i) for i in range(n_)])
        mi = np.empty(len(me.polygons), 'i4'); me.polygons.foreach_get('material_index', mi)
        ls = np.empty(len(me.polygons), 'i4'); me.polygons.foreach_get('loop_start', ls)
        lv = np.empty(len(me.loops), 'i4'); me.loops.foreach_get('vertex_index', lv)
        mats = {}
        for m_, l_ in zip(mi.tolist(), ls.tolist()):
            sl = o.material_slots[m_] if m_ < len(o.material_slots) else None
            mats.setdefault(lab[lv[l_]], set()).add(sl.material.name if sl and sl.material else '')
        out_ = []
        for L in np.unique(lab):
            q = P[lab == L]; u = -q[:, 0]; v = q[:, 2] - 4.5; mid = np.abs(u) < 0.12
            out_.append(dict(u0=u.min(), u1=u.max(), v0=v.min(), v1=v.max(), y0=q[:, 1].min(), y1=q[:, 1].max(), uc=(u.min() + u.max()) / 2,
                             vc=(v.min() + v.max()) / 2, vtop_c=v[mid].max() if mid.any() else -9.0, mats=mats.get(L, set()), n=len(q), src=o.name))
        return out_

    DEC = {}
    def decal_prims(o):
        """flat image face: alpha components of the texture -> rest-frame boxes (plane UV (0,0)-(1,1) = local (-1,-1)-(1,1))"""
        im = None
        for sl in o.material_slots:
            if sl.material and sl.material.node_tree:
                im = next((nd.image for nd in sl.material.node_tree.nodes if nd.type == 'TEX_IMAGE' and nd.image), None)
                if im: break
        if im is None or im.size[0] == 0: return []
        if im.name not in DEC:
            w, h = im.size; px = np.empty(w * h * 4, 'f4'); im.pixels.foreach_get(px); px = px.reshape(h, w, 4)[::4, ::4]
            m = px[..., 3] > 0.5; H, W = m.shape; lab = -np.ones((H, W), 'i4'); comps = []
            for y0 in range(H):
                for x0 in range(W):
                    if not m[y0, x0] or lab[y0, x0] >= 0: continue
                    st = [(y0, x0)]; lab[y0, x0] = len(comps); pts = []
                    while st:
                        y, x = st.pop(); pts.append((y, x))
                        for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                            if 0 <= yy < H and 0 <= xx < W and m[yy, xx] and lab[yy, xx] < 0: lab[yy, xx] = len(comps); st.append((yy, xx))
                    if len(pts) >= 4: comps.append(pts)
                    else: comps.append(None)
            out_ = []
            for pts in comps:
                if not pts: continue
                a = np.array(pts); c = px[a[:, 0], a[:, 1], :3]
                tags = set()
                if (c.min(1) > 0.85).mean() > 0.05: tags.add('f3white')
                if ((c[:, 0] > 0.55) & (c[:, 1] < 0.35)).mean() > 0.3: tags.add('f3mouth')
                if not tags: tags.add('f3dark')
                out_.append((a[:, 1].min() / W, (a[:, 1].max() + 1) / W, a[:, 0].min() / H, (a[:, 0].max() + 1) / H, tags))
            DEC[im.name] = out_
        B = o.matrix_basis; res = []
        for s0, s1, t0, t1, tags in DEC[im.name]:
            cs = [B @ Vector((2 * s - 1, 2 * t - 1, 0)) for s in (s0, s1) for t in (t0, t1)]
            u = [-c.x for c in cs]; v = [c.z - 4.5 for c in cs]; y = [c.y for c in cs]
            res.append(dict(u0=min(u), u1=max(u), v0=min(v), v1=max(v), y0=min(y), y1=max(y), uc=(min(u) + max(u)) / 2, vc=(min(v) + max(v)) / 2,
                            mats=tags, n=1, src=o.name))
        return res

    EXCL = ('f3blush', 'f3tear', 'f3bag', 'f2vein', 'f2gloom')
    EYEM = ('f3hl', 'f3white', 'f2heart', 'f2pool', 'f3lid')
    def box_of(ps):
        return dict(u0=min(p['u0'] for p in ps), u1=max(p['u1'] for p in ps), v0=min(p['v0'] for p in ps), v1=max(p['v1'] for p in ps),
                    y0=min(p['y0'] for p in ps), y1=max(p['y1'] for p in ps), mats=set().union(*[p['mats'] for p in ps]))
    def classify(prims):
        """-> dict(mouth, eyes[2], brows[2]) boxes; classification by material + horizontal position only (never by height)"""
        use = [p for p in prims if not any(m.startswith(EXCL) for m in p['mats'])]
        mouth = [p for p in use if abs(p['uc']) < 0.07]
        grow = bool(mouth)
        while grow:   # stroke end caps / mouth corners: off-centre pieces touching the mouth belong to it
            mb = box_of(mouth); add = [p for p in use if p not in mouth and max(p['u1'] - p['u0'], p['v1'] - p['v0']) < 0.08 and not any(m.startswith(EYEM) for m in p['mats']) and p['u0'] <= mb['u1'] + 0.004 and mb['u0'] <= p['u1'] + 0.004 and p['v0'] <= mb['v1'] + 0.004 and mb['v0'] <= p['v1'] + 0.004]
            mouth += add; grow = bool(add)
        res = dict(mouth=box_of(mouth) if mouth else None, eyes=[], brows=[])
        for sg in (-1, 1):
            S = [p for p in use if p not in mouth and (p['uc'] > 0) == (sg > 0)]
            cl = []   # merge overlapping boxes
            for p in S:
                hit = [c for c in cl if p['u0'] <= c['u1'] + 0.004 and c['u0'] <= p['u1'] + 0.004 and p['v0'] <= c['v1'] + 0.004 and c['v0'] <= p['v1'] + 0.004]
                nb = box_of([p] + hit)
                cl = [c for c in cl if c not in hit] + [nb]
            if not cl: continue
            eyec = [c for c in cl if any(m.startswith(EYEM) for m in c['mats'])]
            # ponytail: dark-only eyes (happy/closed/blink decals) fall back to the lowest cluster = eye; a brow pushed below such an eye is missed
            eye = max(eyec, key=lambda c: (c['u1'] - c['u0']) * (c['v1'] - c['v0'])) if eyec else min(cl, key=lambda c: c['v0'])
            res['eyes'].append(eye)
            rest = [c for c in cl if c is not eye and (c['u1'] - c['u0']) >= 1.4 * (c['v1'] - c['v0'])]
            if rest: res['brows'].append(max(rest, key=lambda c: c['u1'] - c['u0']))
        return res

    def headframe(n):
        head = CHS[n]['parts']['Head']
        ch0 = next((c for c in head.children if c.name.startswith(n + '_face_')), None) or (head.children[0] if head.children else None)
        pinv = ch0.matrix_parent_inverse if ch0 else Matrix()
        return head.matrix_world @ pinv   # rest frame -> world

    # ---- STATIC per character: face layout, facial hair, hair/hat vs face, flat decals, scale ----
    sc.frame_set(0)
    decal_chars = []
    for n, C in CHS.items():
        head = C['parts']['Head']; HF = headframe(n); HFi = HF.inverted()
        hv = verts_np(head, HFi @ head.matrix_world); hu = -hv[:, 0]; hvv = hv[:, 2] - 4.5
        HB = dict(u0=hu.min(), u1=hu.max(), v0=hvv.min(), v1=hvv.max(), front=hv[:, 1].max())
        desc = [o for o in tree(head) if o.type == 'MESH' and o is not head]
        fh = [o for o in desc if any(w in o.name[len(n):].lower() for w in FHW)]
        hats = [o for o in desc if o not in fh and not o.name.startswith(n + '_face_') and any(w in o.name[len(n):].lower() for w in HATW)]
        hair = [o for o in desc if o not in fh and o not in hats and o.name[len(n):].startswith('_h')]
        fhp = []
        for o in fh: fhp += islands(o, HFi @ o.matrix_world)
        mus = [p for p in fhp if (p['u1'] - p['u0']) < 0.75 and abs(p['uc']) < 0.45 and p['vc'] > -0.45]   # moustache clumps / boxes
        brd = [p for p in fhp if p not in mus and (p['u1'] - p['u0']) >= 0.75]                             # beard surfaces / blocks
        hairv = [verts_np(o, HFi @ o.matrix_world) for o in hair]
        hairv = np.concatenate(hairv) if hairv else np.zeros((0, 3))
        is_decal = False
        for fz, fo in faces[n].items():
            f1 = first_vis(n, fz)
            if f1 < 0: continue   # expression never on screen
            flat = len(fo.data.vertices) <= 4
            is_decal |= flat
            prims = decal_prims(fo) if flat else islands(fo, HFi @ fo.matrix_world)
            if not prims: err('texture', 'error', f1, fo.name, 'face object has no geometry/texture (blank face)'); continue
            L = classify(prims); M_ = L['mouth']; eyes = L['eyes']; brows = L['brows']; tag = '%s %s' % (n, fz)
            if M_ is None or len(eyes) < 2:
                if fz.split('~')[0] not in ('sleep',): err('face_layout', 'warn', f1, fo.name, '%s: feature missing (mouth %s, eyes %d)' % (tag, M_ is not None, len(eyes)))
            ev = sum(e['v0'] + e['v1'] for e in eyes) / (2 * len(eyes)) if eyes else None
            e0 = min(e['v0'] for e in eyes) if eyes else None
            for b in brows:
                if ev is not None and (b['v0'] + b['v1']) / 2 <= ev: err('face_layout', 'error', f1, fo.name, '%s: brow centre %.3f not above eye centre %.3f' % (tag, (b['v0'] + b['v1']) / 2, ev))
            if M_ is not None and ev is not None:
                mc = (M_['v0'] + M_['v1']) / 2
                if mc >= ev: err('face_layout', 'error', f1, fo.name, '%s: mouth centre %.3f at/above eye centre %.3f' % (tag, mc, ev))
                elif M_['v1'] > e0 + 0.03: err('face_layout', 'warn', f1, fo.name, '%s: mouth top %.3f overlaps eye bottom %.3f' % (tag, M_['v1'], e0))
                if M_['v0'] < HB['v0'] - 0.02: err('face_layout', 'error', f1, fo.name, '%s: mouth bottom %.3f below chin %.3f' % (tag, M_['v0'], HB['v0']))
                if M_['u1'] - M_['u0'] > 0.92 * (HB['u1'] - HB['u0']): err('face_layout', 'error', f1, fo.name, '%s: mouth wider (%.2f) than the face (%.2f)' % (tag, M_['u1'] - M_['u0'], HB['u1'] - HB['u0']))
                if not flat and (abs(ev - CAT['eye_v']) > CAT['tol_eye'] or abs(mc - CAT['mouth_v']) > CAT['tol_mouth']):
                    err('face_layout', 'error', f1, fo.name, '%s: features displaced from catalog (eye v %.2f want %.2f, mouth v %.2f want %.2f)' % (tag, ev, CAT['eye_v'], mc, CAT['mouth_v']))
                for p in mus:   # moustache must sit between the eyes and the mouth: centre above the mouth centre, not on the mouth
                    pc = p['vc']
                    if pc <= mc: err('face_layout', 'error', f1, p['src'], '%s: mustache centre %.3f at/below mouth centre %.3f (mouth %.3f..%.3f)' % (tag, pc, mc, M_['v0'], M_['v1']))
                    elif pc < M_['v1'] - 0.02: err('face_layout', 'warn', f1, p['src'], '%s: mustache centre %.3f sits on the mouth (top %.3f)' % (tag, pc, M_['v1']))
                    if p['v1'] > e0 + 0.02: err('face_layout', 'error', f1, p['src'], '%s: mustache top %.3f reaches the eyes (%.3f)' % (tag, p['v1'], e0))
                for p in brd:
                    cen = abs(p['uc']) < 0.3 and p['y1'] > HB['front']
                    if cen and p['vtop_c'] > mc and p['y1'] > M_['y1'] + 0.01:
                        err('face_layout', 'error', f1, p['src'], '%s: beard top %.3f (centre) covers the mouth centre %.3f' % (tag, p['vtop_c'], mc))
            for p in prims:   # every feature stays on the head's front face
                if any(m.startswith(EXCL) for m in p['mats']): continue
                if p['u0'] < HB['u0'] - 0.03 or p['u1'] > HB['u1'] + 0.03 or p['v0'] < HB['v0'] - 0.03 or p['v1'] > HB['v1'] + 0.03:
                    err('face_layout', 'error', f1, fo.name, '%s: feature box u %.2f..%.2f v %.2f..%.2f leaves the head (u %.2f..%.2f v %.2f..%.2f)' % (tag, p['u0'], p['u1'], p['v0'], p['v1'], HB['u0'], HB['u1'], HB['v0'], HB['v1'])); break
                if p['y0'] > HB['front'] + 0.06 or p['y1'] < HB['front'] - 0.06:
                    err('face_layout', 'error', f1, fo.name, '%s: feature depth y %.2f..%.2f off the face plane %.2f (floating/sunk)' % (tag, p['y0'], p['y1'], HB['front'])); break
            for e in eyes:   # hair / hat in front of an eye
                if len(hairv):
                    k = ((-hairv[:, 0] > e['u0']) & (-hairv[:, 0] < e['u1']) & (hairv[:, 2] - 4.5 > e['v0'] + 0.02) & (hairv[:, 2] - 4.5 < e['v1'] - 0.02) & (hairv[:, 1] > e['y1'] - 0.01)).sum()
                    if k >= 3: err('clip', 'error', f1, n, '%s: hair over an eye (%d hair verts in front of it)' % (tag, k)); break
            for o in hats:
                hp = verts_np(o, HFi @ o.matrix_world); hpv = hp[:, 2] - 4.5
                if eyes and hpv.min() < min(e['v1'] for e in eyes) - 0.02 and hp[:, 1].max() > HB['front'] and (np.abs(hp[:, 0]) < 0.35).any():
                    err('clip', 'warn', f1, o.name, '%s: hat/brim bottom %.2f below eye top %.2f' % (tag, hpv.min(), min(e['v1'] for e in eyes)))
            if fz.split('~')[0] != fz: continue
        if hats:   # lowest hat piece (bands/feathers sit on the hat, not the head)
            lo_, o = min((verts_np(o, HFi @ o.matrix_world)[:, 2].min() - 4.5, o.name) for o in hats)
            if lo_ > HB['v1'] + 0.15: err('float', 'warn', -1, o, '%s: hat floats %.2f above the head' % (n, lo_ - HB['v1']))
        if is_decal: decal_chars.append(n)
        # scale vs catalog (LOOKS scale x cast "s")
        cat = float(LOOKS.get(n, {}).get('scale', 1.0)) if isinstance(LOOKS.get(n), dict) else 1.0
        sx = series(C['root'], 'scale', 2, C['root'].scale.z)
        for i, s in enumerate(SH):
            for c in s.get('cast', []):
                if c.get('c') != n: continue
                eff = float(sx[min(s['a'], NF - 1)])
                if not 0.45 <= eff <= 1.7: err('scale', 'error', s['a'], n, 'shot %s: effective scale %.2f outside 0.45-1.7 (catalog %.2f)' % (s.get('id', i), eff, cat))
                elif not 0.7 <= eff / max(cat, 1e-3) <= 1.4: err('scale', 'warn', s['a'], n, 'shot %s: scale %.2f vs catalog %.2f' % (s.get('id', i), eff, cat))
    if decal_chars: err('texture', 'warn', 0, ','.join(decal_chars), 'flat face decals (not modelled faces) on %d characters' % len(decal_chars))
    print('VIS static', round(time.time() - T0, 1), len(E), flush=True)

    # ---- missing textures ----
    for im in bpy.data.images:
        if im.source != 'FILE' or im.users == 0 or im.packed_file: continue
        p = bpy.path.abspath(im.filepath)
        if not os.path.exists(p) or im.size[0] == 0: err('texture', 'error', -1, im.name, 'missing image renders pink: %s' % p)

    # ---- env objects (everything that is not a character, the camera rig or particles) ----
    dg = bpy.context.evaluated_depsgraph_get()
    def is_anim(o):
        while o is not None:
            if o.animation_data and o.animation_data.action: return True
            o = o.parent
        return False
    def wbb(o):
        cs = np.array([o.matrix_world @ Vector(c) for c in o.bound_box]); return np.r_[cs.min(0), cs.max(0)]
    ENV = [o for o in bpy.data.objects if o.type == 'MESH' and o.name not in owner and o.name not in camtree and not o.name.lower().startswith(SKIP)
           and len(o.data.vertices) >= 4]
    ENVA = [o for o in ENV if is_anim(o)]
    ENVBB = np.array([wbb(o) for o in ENV]) if ENV else np.zeros((0, 6))
    ENVI = {o.name: k for k, o in enumerate(ENV)}
    BVH = {}
    ENVS = {o.name for o in ENV} - {o.name for o in ENVA}   # static meshes: world-space tree built once
    def inside(o, p):
        """depth (world units) of point p inside closed mesh o, else 0. World-space tree: a local tree on a non-uniformly
        scaled box measures depth along the wrong face (a 0.08 u thin wall read 1.5 u deep)."""
        lp = o.matrix_world.inverted_safe() @ p; bb = o.bound_box
        if not all(min(v[i] for v in bb) + 1e-3 < lp[i] < max(v[i] for v in bb) - 1e-3 for i in range(3)): return 0.0
        key = o.name if o.name in ENVS else (o.name, sc.frame_current)
        if key not in BVH:
            try:
                me = o.data; W = verts_np(o, o.matrix_world)
                BVH[key] = BVHTree.FromPolygons(W.tolist(), [tuple(pl.vertices) for pl in me.polygons]) if len(me.polygons) else None
            except Exception: BVH[key] = None
        t = BVH[key]
        if t is None: return 0.0
        loc, nor, idx, d = t.find_nearest(p)
        if loc is None or (p - loc).dot(nor) * (1 if o.matrix_world.determinant() > 0 else -1) >= 0: return 0.0
        return (p - loc).length
    def samples(o, k=0.85):
        bb = [Vector(c) for c in o.bound_box]; c0 = sum(bb, Vector()) / 8
        lo = Vector([min(v[i] for v in bb) for i in range(3)]); hi = Vector([max(v[i] for v in bb) for i in range(3)])
        pts = bb + [Vector((lo.x, c0.y, c0.z)), Vector((hi.x, c0.y, c0.z)), Vector((c0.x, lo.y, c0.z)), Vector((c0.x, hi.y, c0.z)),
                    Vector((c0.x, c0.y, lo.z)), Vector((c0.x, c0.y, hi.z)), c0]
        return [o.matrix_world @ (c0 + (p - c0) * k) for p in pts]

    def occluder(tn, cp, f):
        """first render-visible object between the camera and character tn's head centre (None = clear)"""
        hd = CHS[tn]['parts']['Head']; tgt = hd.matrix_world @ (sum((Vector(c) for c in hd.bound_box), Vector()) / 8)
        dv = tgt - cp; left = dv.length; dv.normalize(); org = cp.copy()
        for _ in range(30):
            hit, hl, nr, ix, ob, mw = sc.ray_cast(dg, org, dv, distance=left)
            if not hit: return None
            ob = getattr(ob, 'original', ob)
            if hid(ob, f) or owner.get(ob.name) == tn or ob.name in camtree or ob.name.lower().startswith(SKIP) or (hl - tgt).length < 0.4:
                st_ = (hl - org).length + 0.02; org = hl + dv * 0.02; left -= st_
                if left <= 0: return None
                continue
            return ob.name
        return None

    def anim_of(n, i):
        c = next((c for c in SH[i].get('cast', []) if c.get('c') == n), {})
        return str(c.get('a', 'idle')).lower(), c
    def cam_at(i):
        at = SH[i].get('cam', {}).get('at')
        return at if isinstance(at, str) else None

    # ---- frame loop: pose every pstep frames, heavy checks every step frames + around cuts ----
    heavy = set(range(0, NF, step))
    for s in SH: heavy |= {s['a'], min(s['a'] + 2, s['b'] - 1), max(s['a'], s['b'] - 2)}
    heavy = {f for f in heavy if 0 <= f < NF}
    frames = sorted(heavy | set(range(0, NF, pstep)))
    prev = {}
    heads = {}
    for f in frames:
        sc.frame_set(f); i = int(shot_of[f]); s = SH[i]
        vis = [n for n in CHS if onscr[n][f] and not hid(CHS[n]["parts"]["Torso"], f)]
        # pose: pops / teleports / neck / T-pose
        for n in vis:
            C = CHS[n]; a_, c_ = anim_of(n, i)
            q = {p: C['parts'][p].matrix_basis.to_quaternion() for p in PARTS}
            loc = C['root'].matrix_world.translation.copy()
            pv = prev.get(n)
            if pv and pv[0] >= f - 2 * pstep and shot_of[pv[0]] == i and f not in cuts:
                df = f - pv[0]
                for p in PARTS:   # visible change only: a blocky limb's twist about its own long axis can't be seen
                    ang = max(math.degrees((pv[1][p] @ a).angle(q[p] @ a)) for a in AXES[p])
                    if ang > min(150, 25 * df + 35): err('pose', 'error', f, '%s.%s' % (n, p), 'pop/flip: %.0f deg in %d frames (anim %s)' % (ang, df, a_))
                jump = (loc - pv[2]).length
                if jump > 0.9 * df + 1.0: err('pose', 'error', f, n, 'teleport: root moved %.1f u in %d frames' % (jump, df))
            prev[n] = (f, q, loc)
            tq, hq = q['Torso'], q['Head']
            neck = max(math.degrees((tq @ a).angle(hq @ b)) for a, b in zip(AXES['Torso'], AXES['Head']))
            if neck > 80: err('pose', 'error', f, n + '.Head', 'neck twist %.0f deg vs torso (limit 80, anim %s)' % (neck, a_))
            ups = []
            for p in ('Left Arm', 'Right Arm'):
                d = (tq @ RQI["Torso"]).inverted() @ (q[p] @ AXES[p][0])
                ups.append(abs(d.x) > 0.85 and abs(d.z) < 0.35)
            if all(ups) and not any(w in a_ for w in LOW + AIR): err('pose', 'warn', f, n, 'T-pose: both arms straight out sideways (anim %s)' % a_)
        if f not in heavy: continue
        for k in [k for k in BVH if isinstance(k, tuple)]: del BVH[k]
        # camera inside geometry
        cp = cam.matrix_world.translation.copy()
        if len(ENVBB):
            m = np.all((ENVBB[:, :3] <= cp) & (ENVBB[:, 3:] >= cp), 1)
            for k in np.nonzero(m)[0]:
                o = ENV[k]
                if hid(o, f): continue
                d = inside(o, cp)
                if d > 0.02: err('camera', 'error', f, o.name, 'camera inside geometry (%.2f deep)' % d); break
        for n in vis:   # camera inside a character
            for p, o in CHS[n]['parts'].items():
                if inside(o, cp) > 0.02: err('camera', 'error', f, '%s.%s' % (n, p), 'camera inside character')
        # characters in view
        inview = {}
        for n in vis:
            C = CHS[n]; hd = C['parts']['Head']
            pr = [world_to_camera_view(sc, cam, hd.matrix_world @ Vector(c)) for c in hd.bound_box]
            fr = 0.0
            if all(p.z > 0 for p in pr):
                x0, x1 = min(p.x for p in pr), max(p.x for p in pr); y0, y1 = min(p.y for p in pr), max(p.y for p in pr)
                ar = max(1e-9, (x1 - x0) * (y1 - y0)); fr = max(0, min(1, x1) - max(0, x0)) * max(0, min(1, y1) - max(0, y0)) / ar
                if fr > 0.9 and y1 - y0 > 0.05:   # face crop candidate: facing the camera (< 60 deg) and nothing in front of it
                    fw = headframe(n).to_3x3() @ Vector((0, 1, 0)); hc = hd.matrix_world @ (sum((Vector(c) for c in hd.bound_box), Vector()) / 8)
                    if fw.length > 1e-6 and math.degrees(fw.angle(cp - hc)) < 60 and not occluder(n, cp, f):
                        heads.setdefault(n, []).append([f, round(x0, 4), round(y0, 4), round(x1, 4), round(y1, 4)])
            tp = [world_to_camera_view(sc, cam, C['parts']['Torso'].matrix_world @ Vector(c)) for c in C['parts']['Torso'].bound_box]
            tin = sum(1 for p in tp if p.z > 0 and 0 <= p.x <= 1 and 0 <= p.y <= 1) / 8
            if fr > 0 or tin > 0: inview[n] = (fr, tin)
        at = cam_at(i)
        if at and '.' in at:
            tn, part = at.split('.', 1)
            if tn in CHS and onscr[tn][f]:
                fr, tin = inview.get(tn, (0.0, 0.0))
                if part == 'head' and fr < 0.6: err('camera', 'error', f, tn, 'shot %s: subject head cut off (%.0f%% of head in frame)' % (s.get('id', i), 100 * fr))
                elif part != 'head' and fr == 0 and tin < 0.3: err('camera', 'error', f, tn, 'shot %s: subject out of frame (head 0%%, torso %.0f%%)' % (s.get('id', i), 100 * tin))
                elif part != 'head' and fr < 0.5: err('camera', 'warn', f, tn, 'shot %s: subject head %.0f%% in frame' % (s.get('id', i), 100 * fr))
                oc = occluder(tn, cp, f)   # occlusion: ray camera -> subject head centre
                if oc:
                    who = owner.get(oc)
                    err('camera', 'warn' if who else 'error', f, oc, 'shot %s: subject %s occluded by %s' % (s.get('id', i), tn, 'character ' + who if who else oc))
            elif tn in CHS and not onscr[tn][f]:
                err('camera', 'error', f, tn, 'shot %s: camera target %s is not in the scene' % (s.get('id', i), tn))
        if s.get('cast') and not inview and not (at is None and isinstance(s.get('cam', {}).get('at'), list)):
            err('camera', 'warn', f, s.get('id', str(i)), 'no character in view (nothing in focus)')
        # per character in view: ground, clipping, facing
        for n in inview:
            C = CHS[n]; a_, c_ = anim_of(n, i); low = any(w in a_ for w in LOW); air = any(w in a_ for w in AIR) or c_.get('z', 0) < 0
            P = C['parts']; bbs = {p: wbb(o) for p, o in P.items()}
            allbb = np.r_[np.min([b[:3] for b in bbs.values()], 0), np.max([b[3:] for b in bbs.values()], 0)]
            foot = min(bbs['Left Leg'][2], bbs['Right Leg'][2])
            # ground under the character
            if not low:
                xy = P['Torso'].matrix_world.translation; org = Vector((xy.x, xy.y, foot + 1.0)); dn = Vector((0, 0, -1)); gz, gob, skp = None, None, []
                for _ in range(100):   # own clothes/limbs can take many hits before the floor
                    hit, hl, nr, ix, ob, mw = sc.ray_cast(dg, org, dn, distance=60)
                    if not hit: break
                    ob = getattr(ob, 'original', ob)
                    if hid(ob, f) or ob.name in owner or ob.name in camtree or ob.name.lower().startswith(SKIP):
                        org = hl + dn * 0.01
                        if ob.name not in owner: skp.append(ob.name)
                        continue
                    gz, gob = hl.z, ob.name; break
                zp = float(c_.get('z', 0) or 0) * float(C['root'].matrix_world.to_scale().z or 1)   # plan-raised cast (stage, float, balloon)
                if gz is None:
                    if not air and zp < 0.3: err('float', 'warn', f, n, 'no ground below the character (anim %s, ray passed %s)' % (a_, ','.join(skp[:3]) or 'nothing'))
                elif foot - gz > 0.3 and not air and not (zp > 0.3 and foot - gz <= 1.25 * zp + 0.6):
                    err('float', 'error' if foot - gz > 0.8 else 'warn', f, n, 'feet %.2f above %s (anim %s)' % (foot - gz, gob, a_))
                elif gz - foot > 0.3 and not any(w in gob.lower() for w in SOFT): err('float', 'error' if gz - foot > 0.6 else 'warn', f, n, 'feet sunk %.2f into %s (anim %s)' % (gz - foot, gob, a_))
            # clipping vs other characters' body parts and own torso/head (arms)
            for p, o in P.items():
                pts = samples(o)
                tg = [(m, CHS[m]['parts'][q2]) for m in inview if m != n for q2 in PARTS]
                if 'Arm' in p: tg += [(n, P['Torso']), (n, P['Head'])]
                for m, t in tg:
                    tb = wbb(t)
                    if np.any(bbs[p][:3] > tb[3:]) or np.any(bbs[p][3:] < tb[:3]): continue
                    d = max(inside(t, q_) for q_ in pts)
                    if d > (0.25 if m == n else 0.15): err('clip', 'error' if d > 0.35 else 'warn', f, '%s.%s' % (n, p), 'inside %s.%s by %.2f' % (m, t.name[len(m) + 1:], d)); break
            # clipping vs env (limbs through walls/props, head through ceilings); furniture-pose anims skipped
            if not low and len(ENVBB):
                for o in ENVA:
                    ENVBB[ENVI[o.name]] = wbb(o)
                m = np.all((ENVBB[:, :3] <= allbb[3:]) & (ENVBB[:, 3:] >= allbb[:3]), 1)
                for k in np.nonzero(m)[0]:
                    o = ENV[k]
                    if hid(o, f) or any(w in o.name.lower() for w in SOFT): continue
                    top = ENVBB[k][5]
                    for p, po in P.items():
                        if 'Leg' in p and top <= foot + 0.5: continue   # the floor: covered by the sunken check
                        pb = bbs[p]
                        if np.any(pb[:3] > ENVBB[k][3:]) or np.any(pb[3:] < ENVBB[k][:3]): continue
                        d = max(inside(o, q_) for q_ in samples(po))
                        if d > 0.15: err('clip', 'error' if d > 0.4 else 'warn', f, '%s.%s' % (n, p), 'inside %s by %.2f (anim %s)' % (o.name, d, a_)); break
            # facing: speaker vs addressee, back to camera
            HF = headframe(n); fwd = (HF.to_3x3() @ Vector((0, 1, 0))); fwd.z = 0
            if fwd.length < 1e-6: continue
            fwd.normalize(); hp = P['Head'].matrix_world.translation
            st = fstate[n][f] or ()
            speaking = any(w in a_ for w in TALK) or any(x.endswith('~o') for x in st)
            others = [m for m in inview if m != n]
            if speaking and others:
                m = min(others, key=lambda m: (CHS[m]['parts']['Head'].matrix_world.translation - hp).length)
                dv = CHS[m]['parts']['Head'].matrix_world.translation - hp; dv.z = 0
                if dv.length > 0.5 and math.degrees(fwd.angle(dv.normalized())) > 110:
                    err('facing', 'warn', f, n, 'speaking (%s) with the back to %s (%.0f deg)' % (a_, m, math.degrees(fwd.angle(dv.normalized()))))
            if at and at.split('.')[0] == n:
                dv = cp - hp; dv.z = 0
                if dv.length > 0.3:
                    ang = math.degrees(fwd.angle(dv.normalized()))
                    if ang > 120: err('facing', 'error' if (at.endswith('.head') or speaking) else 'warn', f, n, 'back to camera in a shot aimed at %s (%.0f deg)' % (at, ang))
        # props below the floor (in view)
        if len(ENVBB) and f in cuts:
            for k in np.nonzero(ENVBB[:, 5] < -0.4)[0]:
                o = ENV[k]
                if hid(o, f) or ENVBB[k][5] < -500: continue
                c = world_to_camera_view(sc, cam, Vector(((ENVBB[k][0] + ENVBB[k][3]) / 2, (ENVBB[k][1] + ENVBB[k][4]) / 2, ENVBB[k][5])))
                if c.z > 0 and 0 < c.x < 1 and 0 < c.y < 1 and (c.z < 40): err('float', 'warn', f, o.name, 'object entirely below the floor (top z %.2f) in view' % ENVBB[k][5])
    print('VIS frames', len(frames), 'heavy', len(heavy), round(time.time() - T0, 1), flush=True)
    facts = dict(dir=os.path.basename(vd), script=os.path.basename(script), NF=NF, fps=RF, cuts=cuts, mouthflap=PLAN.get('mouthflap', []),
                 shots=[dict(id=s.get('id', str(i)), a=s['a'], b=s['b'], at=cam_at(i), cast=[c.get('c') for c in s.get('cast', [])]) for i, s in enumerate(SH)],
                 face_runs=face_runs, heads=heads, errors=E, secs=round(time.time() - T0, 1))
    json.dump(facts, open(out, 'w', encoding='utf8'))
    print('VIS done', len(E), 'raw findings', round(time.time() - T0, 1), flush=True)


# =====================================================================================================================
# OUTER LAYER (plain python): face-run analysis, frame heuristics, sheets, report
# =====================================================================================================================
def ff_raw(args, w, h):
    import numpy as np
    p = subprocess.run(['ffmpeg', '-v', 'error'] + args + ['-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True)
    a = np.frombuffer(p.stdout, 'u1')
    return a[:len(a) // (w * h * 3) * w * h * 3].reshape(-1, h, w, 3)


def audio_db(vd):
    """narration loudness per 60 fps frame (dBFS)"""
    import numpy as np
    p = subprocess.run(['ffmpeg', '-v', 'error', '-i', os.path.join(vd, 'narration.mp3'), '-ac', '1', '-ar', '6000', '-f', 's16le', '-'], capture_output=True)
    a = np.frombuffer(p.stdout, '<i2').astype('f4') / 32768
    k = 100   # 6000 / 60
    n = len(a) // k
    rms = np.sqrt((a[:n * k].reshape(n, k) ** 2).mean(1) + 1e-12)
    return 20 * np.log10(rms)


def face_run_checks(facts, vd):
    """expression flicker, missing/double face, mouth open in silence, mouth shut during loud speech"""
    import numpy as np
    E = []
    cuts = set(facts['cuts']); NF = facts['NF']
    db = audio_db(vd)
    if len(db) < NF: db = np.r_[db, np.full(NF - len(db), -90.0)]
    ref = np.percentile(db[db > -80], 95) if (db > -80).any() else -20
    sil = db < ref - 30; loud = db > ref - 12
    shot_of = {}
    for k, s in enumerate(facts['shots']):
        for f in range(s['a'], s['b']): shot_of[f] = k
    for n, rs in facts['face_runs'].items():
        base = lambda v: None if v is None else '|'.join(sorted({x.split('~')[0] for x in v.split('|')})) if v else ''
        st = [None] * NF
        talk = np.zeros(NF, bool)
        for a, b, v in rs:
            for f in range(a, b + 1):
                st[f] = base(v)
                talk[f] = bool(v) and any(x.endswith('~o') for x in v.split('|'))
        # missing / double face while on screen
        bad = [(f, v) for f, v in enumerate(st) if v is not None and (v == '' or '|' in v)]
        for k_, grp in _groups([f for f, _ in bad]):
            v = dict(bad)[k_]
            E.append(dict(cls='expression', sev='error', frame=k_, obj=n, detail=('no face shown' if v == '' else 'two expressions at once: ' + v) + ' (%d frames)' % len(grp)))
        # flicker: an expression that lives < 3 frames inside one shot
        r2 = []
        for f, v in enumerate(st):
            if r2 and r2[-1][2] == v and f == r2[-1][1] + 1: r2[-1][1] = f
            else: r2.append([f, f, v])
        for k in range(1, len(r2) - 1):
            a, b, v = r2[k]
            if v and r2[k - 1][2] and r2[k + 1][2] and b - a + 1 < 3 and a not in cuts and (b + 1) not in cuts and shot_of.get(a) == shot_of.get(b + 1):
                E.append(dict(cls='expression', sev='error', frame=a, obj=n, detail='expression %s shown only %d frame(s) between %s and %s' % (v, b - a + 1, r2[k - 1][2], r2[k + 1][2])))
        if not talk.any(): continue
        # mouth open (talk twin) while the narration is silent >= 8 frames
        ms = talk & np.convolve(sil.astype(int), np.ones(5, int), 'same') >= 5
        for f0, grp in _groups(list(np.nonzero(ms)[0])):
            if len(grp) >= 8: E.append(dict(cls='viseme', sev='error', frame=int(f0), obj=n, detail='mouth open in silence for %d frames' % len(grp)))
        # mouth shut through >= 0.75 s of loud speech while this character is the camera subject
        on = np.array([v is not None for v in st])
        subj = np.zeros(NF, bool)
        for s in facts['shots']:
            if s['at'] and s['at'].split('.')[0] == n: subj[s['a']:s['b']] = True
        sh_ = on & subj & loud
        for f0, grp in _groups(list(np.nonzero(sh_)[0])):
            if len(grp) >= 45 and not talk[grp[0]:grp[-1] + 1].any():
                E.append(dict(cls='viseme', sev='warn', frame=int(f0), obj=n, detail='mouth closed through %.1f s of loud narration while on camera' % (len(grp) / RF)))
    return E


def _groups(fs, gap=1):
    out, cur = [], []
    for f in fs:
        if cur and f - cur[-1] > gap: out.append((cur[0], cur)); cur = []
        cur.append(f)
    if cur: out.append((cur[0], cur))
    return out


def pink_frac(x):
    """share of Blender missing-texture magenta pixels: r == b, g ~ 0 at any shading level (a pink sweater keeps g >= 0.3 min(r, b))"""
    import numpy as np
    r, g_, b = x[..., 0].astype('i2'), x[..., 1].astype('i2'), x[..., 2].astype('i2')
    mn = np.minimum(r, b)
    return ((mn > 90) & (g_ < 0.22 * mn) & (np.abs(r - b) < 0.15 * mn + 8)).mean()


def selftest():
    import numpy as np
    im = np.zeros((10, 10, 3), 'u1'); im[:5] = (255, 0, 255); im[5:] = (200, 60, 170)
    assert abs(pink_frac(im) - 0.5) < 1e-9, pink_frac(im)
    assert [g[0] for g in _groups([1, 2, 3, 7, 8])] == [1, 7]
    m = merge([dict(cls='pose', sev='error', frame=f, obj='A', detail='pop: %d deg' % (90 + f)) for f in (10, 12, 400)])
    assert len(m) == 2 and m[0]['detail'].endswith('[x2, frames 10-12]'), m
    print('selftest ok')


def frame_layer(vd, facts):
    import numpy as np
    from PIL import Image, ImageDraw
    E = []
    mp4 = os.path.join(vd, 'video.mp4')
    if not os.path.exists(mp4): return [dict(cls='frame', sev='warn', frame=-1, obj='video.mp4', detail='no video.mp4: frame layer skipped')]
    dur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', mp4]))
    W, H, fps = 144, 256, 2
    fr = ff_raw(['-i', mp4, '-vf', 'fps=%d,scale=%d:%d' % (fps, W, H)], W, H)
    bad = set()
    for k, im in enumerate(fr):
        t = k / fps; f = int(round(t * RF)); x = im.astype('i2')
        pink = pink_frac(x)
        if pink > 0.004: E.append(dict(cls='texture', sev='error', frame=f, obj='frame', detail='magenta/missing-texture pixels %.1f%% at %.1f s' % (100 * pink, t))); bad.add(k)
        lum = x.mean(2)
        if lum.std() < 5: E.append(dict(cls='frame', sev='error', frame=f, obj='frame', detail='flat frame (luma std %.1f) at %.1f s' % (lum.std(), t))); bad.add(k)
        gy, gx = np.abs(np.diff(lum, axis=0))[:, :-1], np.abs(np.diff(lum, axis=1))[:-1, :]
        e = gx + gy; e[e < 12] = 0; tot = e.sum() + 1e-6
        cy, cx = e.shape[0], e.shape[1]
        centre = e[int(cy * 0.15):int(cy * 0.85), int(cx * 0.15):int(cx * 0.85)].sum() / tot
        if tot > 2000 and centre < 0.3: E.append(dict(cls='frame', sev='warn', frame=f, obj='frame', detail='detail hugs the borders (centre %.0f%% of edges) at %.1f s: subject off frame?' % (100 * centre, t)))
    # contact sheet: every ~1.5 s, red border = a frame flagged by either layer
    errf = {e['frame'] for e in (facts or {}).get('errors', []) if e.get('sev') == 'error'}
    pick = list(range(0, len(fr), max(1, int(len(fr) / 30))))
    cols = 6; rows = (len(pick) + cols - 1) // cols
    sh = Image.new('RGB', (cols * W, rows * H), (20, 20, 20)); dr = ImageDraw.Draw(sh)
    for j, k in enumerate(pick):
        x0, y0 = (j % cols) * W, (j // cols) * H; sh.paste(Image.fromarray(fr[k]), (x0, y0))
        f = int(k / fps * RF)
        if k in bad or any(abs(f - e_) < RF / fps for e_ in errf): dr.rectangle([x0, y0, x0 + W - 1, y0 + H - 1], outline=(255, 0, 0), width=3)
        dr.text((x0 + 3, y0 + 3), '%.1fs' % (k / fps), fill=(255, 255, 0))
    sh.save(os.path.join(vd, 'vis_sheet.jpg'), quality=80)
    # face crops per character (scene-layer screen boxes, y up from the bottom)
    if facts and facts.get('heads'):
        VW, VH = 540, 960
        for n, hs in facts['heads'].items():
            hs = sorted(hs, key=lambda h: -(h[3] - h[1]) * (h[4] - h[2]))
            chosen = []
            for h in hs:   # biggest faces, >= 1 s apart
                if all(abs(h[0] - c[0]) >= RF for c in chosen): chosen.append(h)
                if len(chosen) == 8: break
            tiles = []
            for f, x0, y0, x1, y1 in sorted(chosen):
                t = min(dur - 0.05, f / RF)
                im = ff_raw(['-ss', '%.3f' % t, '-i', mp4, '-frames:v', '1', '-vf', 'scale=%d:%d' % (VW, VH)], VW, VH)
                if not len(im): continue
                cx, cy = (x0 + x1) / 2 * VW, (1 - (y0 + y1) / 2) * VH; s = max((x1 - x0) * VW, (y1 - y0) * VH) * 0.8
                box = (int(cx - s), int(cy - s), int(cx + s), int(cy + s))
                tl = Image.fromarray(im[0]).crop(box).resize((200, 200)); ImageDraw.Draw(tl).text((4, 4), '%s f%d' % (n, f), fill=(255, 255, 0))
                tiles.append(tl)
            if tiles:
                out = Image.new('RGB', (200 * len(tiles), 200)); [out.paste(t, (200 * k, 0)) for k, t in enumerate(tiles)]
                out.save(os.path.join(vd, 'vis_faces_%s.jpg' % n), quality=85)
    return E


def merge(errs):
    """collapse repeats of the same class+object+kind of detail into one entry with a frame span"""
    import re
    out, key = [], {}
    for e in sorted(errs, key=lambda e: (e['cls'], e['obj'], e['frame'])):
        k = (e['cls'], e['obj'], e['sev'], re.sub(r'[-\d.]+', '#', e['detail']))
        m = key.get(k)
        if m and e['frame'] - m['last'] <= 3 * RF:
            m['last'] = e['frame']; m['n'] += 1; continue
        m = dict(e, last=e['frame'], n=1); key[k] = m; out.append(m)
    res = []
    for m in out:
        d = m['detail'] + ('' if m['n'] == 1 else ' [x%d, frames %d-%d]' % (m['n'], m['frame'], m['last']))
        res.append({'class': m['cls'], 'severity': m['sev'], 'frame': m['frame'], 'object': m['obj'], 'detail': d})
    return sorted(res, key=lambda e: (e['severity'] != 'error', e['class'], e['frame']))


def pick_script(vd):
    import re
    for lg in ('full.log', 'prev.log', 'full2.log', 'bplan.log'):
        p = os.path.join(vd, lg)
        if os.path.exists(p):
            m = re.search(r'anim_work[\\/](bshort\w*\.py)', open(p, encoding='utf8', errors='ignore').read(200000))
            if m: return os.path.join(AW, m.group(1))
    return os.path.join(AW, 'bshort.py')


def run_scene(vd, script, step, pstep, wait_s=3600):
    out = os.path.join(vd, 'vis_scene.json')
    log = os.path.join(vd, 'vis_scene.log')
    t0 = time.time()
    while True:   # one Blender job at a time across agents
        try: os.mkdir(LOCK); break
        except FileExistsError:
            if time.time() - t0 > wait_s: raise SystemExit('blender lock busy > %d s: %s' % (wait_s, LOCK))
            time.sleep(20)
    try:
        cmd = [BLENDER, '-b', os.path.join(AW, 'r6_work.blend'), '--python', os.path.abspath(__file__), '--', 'scene', vd, out, script, str(step), str(pstep)]
        with open(log, 'w', encoding='utf8', errors='ignore') as fh:
            rc = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, timeout=2400).returncode
    finally:
        os.rmdir(LOCK)
    if not os.path.exists(out) or os.path.getmtime(out) < t0:
        tail = open(log, encoding='utf8', errors='ignore').read()[-3000:]
        raise SystemExit('scene layer failed rc=%s, log %s:\n%s' % (rc, log, tail))
    os.remove(log)
    return json.load(open(out, encoding='utf8'))


def main(argv):
    if argv[:1] == ['--selftest']: selftest(); return 0
    if not argv or argv[0].startswith('-'): sys.exit(__doc__)
    vd = argv[0] if os.path.isabs(argv[0]) else os.path.join(R, argv[0])
    vd = os.path.abspath(vd)
    opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
    do_s, do_f = '--scene' in argv, '--frames' in argv
    if not do_s and not do_f: do_s = do_f = True
    t0 = time.time(); facts = None; errs = []
    if do_s:
        script = opt('--script', None) or pick_script(vd)
        if not os.path.isabs(script): script = os.path.join(AW, script)
        facts = run_scene(vd, script, int(opt('--step', 12)), int(opt('--pose-step', 2)))
        errs += facts['errors'] + face_run_checks(facts, vd)
    elif os.path.exists(os.path.join(vd, 'vis_scene.json')):   # frames-only run reuses the last scene facts (if not older than video.mp4)
        p = os.path.join(vd, 'vis_scene.json'); mp4 = os.path.join(vd, 'video.mp4')
        if not os.path.exists(mp4) or os.path.getmtime(p) >= os.path.getmtime(mp4) - 3600:
            facts = json.load(open(p, encoding='utf8'))
            errs += facts['errors'] + face_run_checks(facts, vd)
    if do_f: errs += frame_layer(vd, facts)
    E = merge(errs)
    from collections import Counter
    rep = {'pass': not any(e['severity'] == 'error' for e in E), 'dir': os.path.basename(vd), 'layers': [x for x, y in (('scene', do_s), ('frames', do_f)) if y],
           'counts': dict(Counter('%s:%s' % (e['class'], e['severity']) for e in E)), 'secs': round(time.time() - t0, 1),
           'sheets': [p for p in os.listdir(vd) if p.startswith(('vis_sheet', 'vis_faces_'))], 'grade_prompt': 'vis_check.GRADE_PROMPT', 'errors': E}
    json.dump(rep, open(os.path.join(vd, 'vis_report.json'), 'w', encoding='utf8'), indent=1)
    print(json.dumps({k: rep[k] for k in ('dir', 'pass', 'counts', 'secs')}))
    return 0 if rep['pass'] else 1


if __name__ == '__main__':
    if 'bpy' in sys.modules or '--' in sys.argv and sys.argv[sys.argv.index('--') + 1:][:1] == ['scene']:
        a = sys.argv[sys.argv.index('--') + 1:]
        scene_main(os.path.abspath(a[1]), a[2], a[3], int(a[4]), int(a[5]))
    else:
        sys.exit(main(sys.argv[1:]))
