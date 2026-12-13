"""Generate a relaxed left palm in the original millimetre coordinate system."""
import numpy as np
from scipy.interpolate import PchipInterpolator
from skimage.measure import marching_cubes
import trimesh

x,y,z=np.ogrid[245:409:1.35,720:954:1.35,-12:85:1.35]
u=x-305-.24*(890-y)
v=z-23-.06*(890-y)
field=np.full((x.size,y.size,z.size),100.)

def loft(rows,k):
    h,*cols=np.array(rows).T
    a,b,w,d=PchipInterpolator(h,np.array(cols).T)(np.clip(y,h[0],h[-1])).transpose(3,0,1,2)
    dist=(np.hypot((u-a)/w,(v-b)/d)-1)*np.minimum(w,d)
    dist=np.maximum(dist,np.maximum(h[0]-y,y-h[-1]))
    field[:]=np.minimum(field,dist)-np.maximum(k-abs(field-dist),0)**2/(4*k)

loft([(814,1,0,4,3),(824,0,0,32,10),(840,0,0,39,15),(868,0,0,37,17),
      (898,0,0,28,19),(920,0,0,25,21),(940,0,0,24,19)],7)
for i,(base,end,r) in enumerate([(29,746,8.4),(9,737,8.7),(-11,744,8),(-30,761,7)]):
    rows=[]
    for t,w,b in [(0,.12,12),(.035,.68,11),(.09,.9,10),(.24,.85,6),(.31,.98,4),
                  (.47,.94,1),(.58,1.04,0),(.75,.99,-1),(.9,1.1,0),(1,.65,0)]:
        rows.append((end+t*(846-end),base+(5-i*5)*(1-t),b,r*w,r*w*1.12))
    loft(rows,5)
loft([(797,56,25,1,1),(801,56,24,7,7),(810,54,22,9,10),(831,48,17,10,11),
      (852,36,12,13,14),(875,20,9,15,13),(895,12,5,5,5)],10)
verts,faces,*_=marching_cubes(field,0,spacing=(1.35,)*3,allow_degenerate=False)
mesh=trimesh.Trimesh(verts+[245,720,-12],faces).simplify_quadric_decimation(face_count=18500)
mesh.fix_normals()
print(mesh.euler_number,mesh.is_volume)
np.savez('F:/tcm-body-work/palm.npz',points=mesh.vertices,faces=mesh.faces)
