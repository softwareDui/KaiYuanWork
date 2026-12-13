"""Generate the prediction mannequin from cross sections (millimetres, +X = left).
Offline only. Requires numpy, scipy, scikit-image, trimesh and fast-simplification.
"""
from pathlib import Path

import numpy as np
import trimesh
from scipy.interpolate import PchipInterpolator
from skimage.measure import marching_cubes

OUTPUT = Path(__file__).resolve().parents[1] / "front-end-template-1-master/public/anatomy/body.glb"
STEP = 3
# Each row gives height, lateral centre, depth centre, half-width, half-depth.
TRUNK = [
    (850,0,0,5,6), (872,0,0,75,64), (930,0,-4,146,103),
    (974,0,-6,155,109), (1030,0,-4,146,102), (1110,0,0,122,92),
    (1150,0,0,123,94), (1240,0,-3,142,105), (1320,0,-6,158,113),
    (1390,0,-10,161,106), (1440,0,-12,155,90), (1472,0,-13,127,69),
    (1492,0,-12,92,59), (1515,0,-10,65,53), (1555,0,-5,51,49),
    (1610,0,0,46,45), (1630,0,0,6,6),
]
HEAD = [
    (1578,0,55,9,10), (1586,0,46,29,35), (1608,0,25,52,58),
    (1644,0,9,67,82), (1685,0,1,74,92), (1727,0,-3,76,92),
    (1760,0,-6,67,79), (1785,0,-8,47,55), (1798,0,-8,20,24),
    (1801,0,-8,1,1),
]
LEG = [
    (26,88,-29,19,29), (79,88,-35,32,37), (136,88,-39,29,34),
    (203,89,-40,35,43), (320,92,-39,54,65), (365,92,-36,55,65),
    (435,87,-20,46,51), (482,84,-7,49,54), (505,84,-3,50,58),
    (548,85,-5,49,54), (623,87,-5,60,68), (735,89,-7,71,86),
    (841,87,-9,78,96), (905,80,-17,78,98), (958,77,-15,63,80),
    (1000,70,-11,15,15),
]
ARM = [
    (887,305,22,20,16), (943,292,17,26,22), (1008,276,9,33,30),
    (1095,253,0,43,42), (1150,239,-8,36,37), (1180,230,-10,36,40),
    (1265,211,-7,42,49), (1342,191,-9,43,50), (1403,171,-13,48,63),
    (1444,161,-14,45,54), (1471,148,-16,23,24), (1477,144,-17,2,2),
]
PALM = [(818,325,28,22,13), (840,321,26,41,17), (875,312,24,38,20),
        (901,305,22,30,20), (934,295,19,20,16), (948,291,18,3,3)]


def build():
    # Sample one half. Mirror the field before meshing to keep the midline seamless.
    x, y, z = np.ogrid[0:406:STEP, -12:1820:STEP, -165:222:STEP]
    x, y, z = (a.astype(np.float32) for a in (x, y, z))
    field = np.full((x.size, y.size, z.size), 500, dtype=np.float32)

    def blend(mask, distance, width):
        old = field[:, mask, :]
        overlap = np.maximum(width - np.abs(old - distance), 0)
        field[:, mask, :] = np.minimum(old, distance) - overlap**2 / (4 * width)

    def loft(rows, width):
        table = np.array(rows)
        mask = (y.ravel() >= table[0, 0]) & (y.ravel() <= table[-1, 0])
        curve = PchipInterpolator(table[:, 0], table[:, 1:], axis=0)
        cx, cz, rx, rz = curve(y[:, mask, :]).astype(np.float32).transpose(3, 0, 1, 2)
        radius = np.hypot((x - cx) / rx, (z - cz) / rz)
        blend(mask, (radius - 1) * np.minimum(rx, rz), width)

    def oval(cx, cy, cz, rx, ry, rz, width):
        mask = np.abs(y.ravel() - cy) < ry + width
        distance = np.sqrt(((x-cx)/rx)**2 + ((y[:,mask,:]-cy)/ry)**2 + ((z-cz)/rz)**2)
        blend(mask, (distance - 1) * min(rx, ry, rz), width)

    loft(TRUNK, 1)
    loft(HEAD, 16)
    loft(LEG, 31)
    loft(ARM, 26)
    # Reflect finger centre lines about the palm axis before meshing.
    def finger(rows, width):
        loft([(height, 2*(305 + (887-height)*.26)-cx, cz, rx, rz)
              for height, cx, cz, rx, rz in rows], width)

    loft(PALM, 9)
    # Ears, nose bridge, tip, kneecap, heel, instep and forefoot.
    oval(75, 1668, -3, 10, 29, 15, 6)
    oval(0, 1668, 86, 9, 30, 12, 9)
    oval(0, 1651, 95, 10, 10, 10, 7)
    oval(84, 501, 39, 28, 35, 13, 11)
    oval(88, 40, -49, 35, 41, 48, 14)
    oval(88, 37, 22, 38, 35, 98, 15)
    oval(92, 25, 93, 49, 26, 64, 11)
    for i in range(5):
        oval(58 + i*18, 18, 151 - i**1.6*3, 12-i, 16-i, 31-i*2, 5)
    # Relaxed, slightly splayed fingers with curved tips.
    for i, length in enumerate((79, 88, 82, 65)):
        base = 295 + 19*i
        tip = base + 16 + 5*i
        radius = 9.5 - i*.55
        finger([(834-length,tip,35,2,2), (842-length,tip,32,radius-1,radius-1),
              (837-length*.52,(base+tip)/2,24,radius,radius),
              (840,base,26,radius+1,11), (859,base-4,26,5,6)], 5)
    finger([(806,268,51,3,3),(815,268,50,10,10),(851,278,39,13,14),
          (881,293,29,15,15),(891,298,30,7,8)], 7)

    # Sculpt contours in local fields. Positive offsets recess the surface.
    def sculpt(cx, cy, cz, rx, ry, rz, depth):
        mask = np.abs(y.ravel()-cy) < 3*ry
        weight = ((x-cx)/rx)**2 + ((y[:,mask,:]-cy)/ry)**2 + ((z-cz)/rz)**2
        field[:,mask,:] += depth*np.exp(-weight)

    sculpt(31,1681,88,25,15,25,4)
    sculpt(32,1698,85,26,10,24,-2)
    sculpt(0,1629,86,24,8,21,-2)
    sculpt(0,1621,86,17,5,16,-2)
    sculpt(0,1366,103,11,85,30,4)
    sculpt(70,1356,97,62,46,35,-7)
    sculpt(0,1080,94,8,10,17,5)
    sculpt(0,1260,-110,17,190,50,6)
    sculpt(69,942,-101,54,74,33,-9)
    # Curved collarbone ridges sweep outwards from the base of the neck.
    for i in range(8):
        sculpt(18 + 15*i, 1430 + 3*i, 78 - 3*i, 19, 7, 23, -2.4)
    sculpt(0, 1450, 76, 15, 17, 20, 4)
    sculpt(73, 1342, 91, 55, 35, 36, -4)
    sculpt(74, 1390, -102, 42, 55, 27, -5)
    sculpt(93, 362, -91, 35, 69, 32, -4)
    sculpt(84, 498, -55, 33, 14, 20, 5)
    sculpt(32, 1681, 82, 16, 6, 28, -2)
    sculpt(42, 1653, 72, 20, 14, 19, -3)
    field = np.maximum(field, -y)
    whole = np.concatenate((field[:0:-1],field))
    vertices, faces, _, _ = marching_cubes(whole, 0, spacing=(STEP,)*3, allow_degenerate=False)
    vertices -= [(x.size-1)*STEP,12,165]
    # Compress only the neck transition. Keep facial proportions intact.
    vertices[:, 1] -= np.clip((vertices[:, 1]-1480)/100, 0, 1)*33
    mesh = trimesh.Trimesh(vertices, faces)
    mesh.fix_normals()
    mesh = mesh.simplify_quadric_decimation(face_count=90000)
    trimesh.smoothing.filter_taubin(mesh, iterations=6)
    if not mesh.is_volume or mesh.body_count != 1:
        raise ValueError(f"Invalid manifold: {mesh.body_count} components, volume={mesh.is_volume}")
    OUTPUT.write_bytes(trimesh.exchange.gltf.export_glb(mesh, include_normals=True))
    print(OUTPUT, mesh.bounds, len(mesh.faces))


if __name__ == "__main__":
    build()
