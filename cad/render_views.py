"""
Headless renders + GLB export for the README gallery.

    python cad/render_views.py     # writes docs/images/*.png, docs/images/turntable.gif, docs/model*.glb
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
import pyvista as pv
import cadquery as cq
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
import build_model as bm  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
IMG = ROOT / "docs" / "images"
IMG.mkdir(parents=True, exist_ok=True)
pv.OFF_SCREEN = True
W, H = 1600, 1000


def tess(shape: cq.Shape, tol=0.08, ang=0.3) -> pv.PolyData:
    v, t = shape.tessellate(tol, ang)
    pts = np.array([[p.x, p.y, p.z] for p in v])
    faces = np.hstack([[3, *tri] for tri in t]).astype(np.int64)
    return pv.PolyData(pts, faces)


def group_meshes(groups, offsets=None):
    out = {}
    for grp, items in groups.items():
        meshes = []
        for name, shp in items:
            m = tess(shp)
            if offsets:
                m.translate(offsets(grp, name), inplace=True)
            meshes.append(m)
        out[grp] = pv.merge(meshes) if meshes else None
    return out


def plotter():
    p = pv.Plotter(off_screen=True, window_size=(W, H), lighting="three lights")
    p.set_background("#f4f5f7", top="#ffffff")
    p.enable_anti_aliasing("ssaa")
    return p


def add(p, meshes, hide=(), opacity=None):
    for grp, m in meshes.items():
        if m is None or grp in hide:
            continue
        r, g, b, _ = bm.COLOURS[grp]
        p.add_mesh(m, color=(r, g, b), smooth_shading=False, specular=0.25, specular_power=20,
                   opacity=(opacity or {}).get(grp, 1.0), show_edges=False)


def iso_camera(p, az=-55, el=28, zoom=1.0, focal=None):
    """Orbit camera: azimuth/elevation in degrees, then fit the scene and zoom."""
    a, e = np.radians(az), np.radians(el)
    direction = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])
    p.camera_position = [tuple(direction * 1000), (0, 0, 0), (0, 0, 1)]
    p.reset_camera()
    if focal is not None:
        fp = np.array(p.camera.focal_point); shift = np.array(focal) - fp
        p.camera.focal_point = tuple(fp + shift); p.camera.position = tuple(np.array(p.camera.position) + shift)
    p.camera.zoom(zoom)
    p.reset_camera_clipping_range()


def save(p, name):
    p.render()
    p.screenshot(str(IMG / name))
    p.close()
    print("wrote", name)


def explode_offset(grp, name):
    return {
        "base": (0, 0, -95), "busbars": (0, 0, -60 if "BOTTOM" in name else 60),
        "holders": (0, 0, -35 if "BOTTOM" in name else 35),
        "headers": (0, -70 if name.endswith("IN") else 70, 0),
        "endplates": (-60 if name.endswith("A") else 60, 0, 0),
    }.get(grp, (0, 0, 0))


def section_groups(groups, plane="y", at=247.5, keep="below"):
    """Boolean-cut every body with a half-space so the section is capped (solid look)."""
    big = 2000
    if plane == "y":
        c = (0, at - big / 2 if keep == "below" else at + big / 2, 0)
    else:
        c = (at - big / 2 if keep == "below" else at + big / 2, 0, 0)
    half = cq.Workplane("XY").box(big, big, big).translate(c).val()
    out = {}
    for grp, items in groups.items():
        cut = []
        for name, shp in items:
            try:
                s = shp.intersect(half)
                if s.Volume() > 1e-6:
                    cut.append((name, s))
            except Exception:
                pass
        out[grp] = cut
    return out


def export_glb(meshes: dict, path: Path):
    scene = trimesh.Scene()
    for grp, m in meshes.items():
        if m is None:
            continue
        tri = m.triangulate()
        faces = tri.faces.reshape(-1, 4)[:, 1:]
        tm = trimesh.Trimesh(vertices=np.asarray(tri.points) / 1000.0, faces=faces, process=False)  # metres
        r, g, b, a = bm.COLOURS[grp]
        tm.visual = trimesh.visual.ColorVisuals(tm, face_colors=np.tile([int(r*255), int(g*255), int(b*255), 255], (len(faces), 1)))
        # glTF is Y-up: rotate Z-up model
        tm.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0]))
        scene.add_geometry(tm, node_name=grp)
    scene.export(str(path))
    print("wrote", path.name, round(path.stat().st_size / 1e6, 2), "MB")


def main():
    groups = bm.build()
    meshes = group_meshes(groups)

    # 1 hero isometric (end plates hidden, as in the SolidCraft file's saved view)
    p = plotter(); add(p, meshes, hide=("endplates", "busbars")); iso_camera(p, az=-58, el=30, zoom=1.45); save(p, "01_iso.png")

    # 2 top view, top holder and busbars removed -> cell array + ribbons
    p = plotter(); add(p, meshes, hide=("endplates", "busbars", "holders"))
    p.camera_position = [(74, 247.5, 1000), (74, 247.5, 0), (1, 0, 0)]; p.reset_camera(); p.camera.zoom(1.3); save(p, "02_top.png")

    # 3 rear iso with everything shown, including end plates
    p = plotter(); add(p, meshes); iso_camera(p, az=125, el=25, zoom=1.6); save(p, "03_iso_closed.png")

    # 4 exploded
    ex = group_meshes(groups, explode_offset)
    p = plotter(); add(p, ex); iso_camera(p, az=-50, el=24, zoom=1.45); save(p, "04_exploded.png")

    # 5 section through the module at mid-length (XZ plane)
    sec = group_meshes(section_groups(groups, "y", 247.5, "below"))
    p = plotter(); add(p, sec, hide=("endplates", "busbars"))
    iso_camera(p, az=78, el=12, zoom=1.0, focal=(74, 247.5, 33))
    p.camera.position = (74 + 95, 247.5 + 300, 33 + 70); p.camera.focal_point = (74, 247.5, 33)
    p.camera.view_angle = 30; p.reset_camera_clipping_range(); save(p, "05_section_mid.png")



    # 7 turntable GIF
    frames = ROOT / "build_frames"; frames.mkdir(exist_ok=True)
    p = pv.Plotter(off_screen=True, window_size=(900, 560), lighting="three lights")
    p.set_background("#f4f5f7", top="#ffffff"); add(p, meshes, hide=("endplates", "busbars"))
    for i, az in enumerate(np.linspace(0, 360, 48, endpoint=False)):
        iso_camera(p, az=-55 + az, el=26, zoom=1.55)
        p.render()
        p.screenshot(str(frames / f"f{i:03d}.png"))
    p.close()
    gif = IMG / "turntable.gif"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "12", "-i", str(frames / "f%03d.png"),
                    "-vf", "scale=720:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer",
                    "-loop", "0", str(gif)], check=True)
    print("wrote turntable.gif", round(gif.stat().st_size / 1e6, 2), "MB")

    # GLB for the GitHub Pages 3D viewer
    export_glb({k: v for k, v in meshes.items() if k != "endplates"}, ROOT / "docs" / "model.glb")
    export_glb({k: v for k, v in ex.items()}, ROOT / "docs" / "model_exploded.glb")


if __name__ == "__main__":
    main()
