"""Run inside Blender 4.5 in a dedicated scene with v3 imported as geometry_0."""
import bpy, bmesh
import numpy as np
from mathutils import Quaternion

root = "F:/tcm-body-work/"
src = bpy.data.objects["geometry_0"]
src.hide_set(True)
src.hide_render = True
bpy.ops.object.select_all(action='DESELECT')
for name in ("Body Study", "Web Body"):
    old = bpy.data.objects.get(name)
    if old and old.get("tcm_v4"):
        bpy.data.objects.remove(old, do_unlink=True)
o = src.copy()
o["tcm_v4"] = True
o.data = src.data.copy()
o.name = "Body Study"
bpy.context.collection.objects.link(o)
o.hide_set(False)
o.hide_render = False
o.select_set(True)
bpy.context.view_layer.objects.active = o
bm = bmesh.new()
bm.from_mesh(o.data)
# Excise old hands and bridge each cuff to the matching forearm.
bmesh.ops.delete(bm, geom=[v for v in bm.verts if abs(v.co.x)>234 and v.co.z<918], context='VERTS')
palm = np.load(root+"palm.npz")
for sign in (1,-1):
    verts = [bm.verts.new((sign*x,-z,y)) if y<911 else None for x,y,z in palm["points"]]
    for tri in palm["faces"]:
        vs = [verts[i] for i in tri]
        if all(vs):
            bm.faces.new(vs)
    edges = [e for e in bm.edges if e.is_boundary and e.verts[0].co.x*sign>230]
    bmesh.ops.bridge_loops(bm, edges=edges)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
assert all(e.is_manifold for e in bm.edges)
for _ in range(6):
    bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if abs(v.co.x)>230 and 899<v.co.z<932],
                          factor=.62,use_axis_x=True,use_axis_y=True,use_axis_z=True)
for cutoff in (1510,1540):
    edges=[e for e in bm.edges if all(v.co.z>cutoff and (cutoff==1510 or v.co.y<24 and v.co.z<1690) for v in e.verts)]
    bmesh.ops.subdivide_edges(bm,edges=edges,cuts=1,use_grid_fill=True)
for _ in range(4):
    bmesh.ops.smooth_vert(bm,verts=[v for v in bm.verts if v.co.z>1520 or abs(v.co.x)>242 and v.co.z<910],
                          factor=.54,use_axis_x=True,use_axis_y=True,use_axis_z=True)
bm.to_mesh(o.data)
bm.free()
m=o.data
coords=np.empty(len(m.vertices)*3,dtype=np.float32)
m.vertices.foreach_get("co",coords)
X,Y,h=coords.reshape(-1,3).copy().T
x,z=abs(X),-Y
def g(a,w):
    return np.exp(-(a/w)**2)
def ramp(a):
    return np.clip(a,0,1)
def spot(cx,cy,w,d):
    return g(x-cx,w)*g(h-cy,d)
# Orbital planes, eyelid folds, cheeks and brow.
t=(x-31)/17
lid=h-1647-3*t*t-1.2*t
mask=g(t*t,1)
face= -4*spot(31,1650,24,15)+4.6*spot(31,1649,15,8)+3*spot(29,1666,24,8)
face+=mask*(1.3*g(lid-3,3)-1.4*g(lid,1.5)+.65*g(lid+2.5,2)-.72*g(lid-7,2))
face+=3*spot(43,1628,24,19)-1.8*spot(49,1600,19,19)
# Nasal bridge, wings, nostril recesses, philtrum, Cupid's bow and chin.
face+=4*spot(0,1637,10,22)+3*spot(0,1619,9,8)+5*spot(11,1614,6,5)
face-=3.7*spot(8,1611,3.6,2.3)+2*spot(0,1607,9,3)
lip=h-1593-.006*x*x+.8*g(x-6,4)
face+=g(x*x,420)*(3*g(lip-3.2,3)+3*g(lip+3,3.5)-1.6*g(lip,1.5))
face+=1.3*spot(4,1601,2,5)-2*spot(20,1595,4,3)-2.3*spot(0,1584,15,3.5)+4*spot(0,1575,18,10)
depth=z+2.3*spot(0,1595,26,19)*ramp(z/50)+face*.62*ramp((z-40)/24)
ear=np.hypot((h-1636)/23,(z+3)/11)
width=x+(2*g(ear-.87,.18)-5*g(ear,.63)+2*g(z+6,3)*g(h-1638,14))*ramp((x-73)/7)
width-=3*spot(58,1592,24,30)+2*spot(71,1665,15,24)
# Taper neck, lift trapezius, contour clavicles and shoulder caps.
width-=4*spot(52,1522,27,42)+6*spot(191,1390,53,119)+4*spot(127,1150,44,90)
depth+=ramp(z/30)*(2.7*g(x-19-.42*(h-1480),7)*g(h-1510,42)+2*g(h-1430-.2*x,7)*g(x-70,62))
depth+=12*g(h-1650,165)+7*g(h-1090,115)-7*g(h-955,75)*g(x,165)
depth-=ramp(-z/40)*3*spot(69,1365,38,72)
# Femoral taper, patella and tibial crest.
width-=np.tanh((x-86)/34)*(4*g(h-770,116)+2*g(h-328,72))*ramp((200-x)/30)
depth+=ramp((z+20)/36)*(4*spot(84,501,24,28)+2.6*spot(82,320,10,102))
# Palm hollow, thumb pad, hypothenar and extensor tendons.
u=x-305-.24*(890-h)
v=z-23-.06*(890-h)
depth+=g(h-855,32)*ramp(v/9)*(4*g(u-22,11)+2.5*g(u+24,10)-4*g(u,16))
depth-=g(h-863,31)*ramp(-v/9)*sum(1.4*g(u-a*(910-h)/70,3) for a in (-30,-11,9,29))
height=np.interp(h,[-1,0,500,860,1080,1480,1547,1800],[-1,0,516,895,1103,1491,1547,1800])
height-=44*ramp((1310-height)/345)*ramp((x-169)/30)
coords.reshape(-1,3)[:]=np.stack([np.sign(X)*width,-depth,height],axis=1)
m.vertices.foreach_set("co",coords)
m.polygons.foreach_set("use_smooth",np.ones(len(m.polygons),bool))
m.update()
web=o.copy()
web.data=m.copy()
web.name="Web Body"
bpy.context.collection.objects.link(web)
o.hide_set(True)
o.hide_render=True
o.select_set(False)
web.select_set(True)
bpy.context.view_layer.objects.active=web
mod=web.modifiers.new("Surface budget","DECIMATE")
mod.ratio=min(1,128000/len(m.polygons))
bpy.ops.object.modifier_apply(modifier=mod.name)
for a in bpy.context.screen.areas:
    if a.type=='VIEW_3D':
        s=a.spaces.active
        s.clip_start=1.0
        s.clip_end=30000
        s.overlay.show_overlays=False
        s.region_3d.view_distance=2850
        s.region_3d.view_location=(0,0,885)
        s.region_3d.view_rotation=Quaternion((1,0,0),1.570796)
        s.region_3d.view_perspective='ORTHO'
print(len(m.polygons),len(web.data.polygons))
bpy.ops.export_scene.gltf(filepath=root+"body-v4.glb",use_selection=True,export_materials='NONE',export_texcoords=False)
bpy.ops.wm.save_as_mainfile(filepath=root+"Body.blend")



