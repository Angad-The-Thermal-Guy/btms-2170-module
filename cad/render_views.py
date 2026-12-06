"""
Headless renders, GIFs and GLB files for the README and the GitHub Pages viewer, from the verified
CadQuery rebuild of Geometry V1 and V2 (white background, feature edges).

    python cad/render_views.py           # docs/images/*.png|gif, docs/model*.glb  (~2 min)
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
import pyvista as pv
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
import build_model as bm  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
IMG = ROOT / "docs" / "images"
IMG.mkdir(parents=True, exist_ok=True)
FRAMES = ROOT / "build_frames"
pv.OFF_SCREEN = True
W, H = 1600, 1000
EDGE = "#2b2b2b"


# ------------------------------------------------------------------ meshing helpers
def tess(shape, tol=0.05, ang=0.25) -> pv.PolyData:
    v, t = shape.tessellate(tol, ang)
    pts = np.array([[p.x, p.y, p.z] for p in v])
    faces = np.hstack([[3, *tri] for tri in t]).astype(np.int64)
    return pv.PolyData(pts, faces).clean()


def body_meshes(groups):
    return {grp: [(n, tess(s)) for n, s in items] for grp, items in groups.items()}


def merged(bodies, offsets=None, hide=(), only=None):
    out = {}
    for grp, items in bodies.items():
        if grp in hide or (only and grp not in only):
            continue
        ms = []
        for name, m in items:
            m = m.copy()
            if offsets:
                m.translate(offsets(grp, name), inplace=True)
            ms.append(m)
        out[grp] = pv.merge(ms)
    return out


def clipped(bodies, normal, origin, hide=(), invert=True, box=None):
    """Clip every body with a plane and cap it (closed surfaces), so sections look solid."""
    out = {}
    for grp, items in bodies.items():
        if grp in hide:
            continue
        ms = []
        for _, m in items:
            if box is not None:
                b = m.bounds
                if b[1] < box[0] or b[0] > box[1] or b[3] < box[2] or b[2] > box[3] or b[5] < box[4] or b[4] > box[5]:
                    continue
            try:
                c = m.clip_closed_surface(normal=normal, origin=origin) if not invert else \
                    m.clip_closed_surface(normal=tuple(-np.array(normal)), origin=origin)
            except Exception:
                continue
            if c.n_points:
                ms.append(c)
        if ms:
            out[grp] = pv.merge(ms)
    return out


# ------------------------------------------------------------------ plotting helpers
def plotter(size=(W, H)):
    p = pv.Plotter(off_screen=True, window_size=size, lighting="three lights")
    p.set_background("white")
    p.enable_anti_aliasing("ssaa")
    return p


def add(p, meshes, opacity=None, edges=True, highlight=None):
    for grp, m in meshes.items():
        r, g, b, _ = bm.COLOURS[grp]
        col = (r, g, b)
        p.add_mesh(m, color=col, smooth_shading=False, specular=0.2, specular_power=15,
                   opacity=(opacity or {}).get(grp, 1.0))
        if edges:
            fe = m.extract_feature_edges(feature_angle=35, boundary_edges=False, non_manifold_edges=False, manifold_edges=False)
            if fe.n_points:
                p.add_mesh(fe, color=EDGE, line_width=1)
    if highlight is not None:
        p.add_mesh(highlight, color="#ec4647", smooth_shading=False)


def camera(p, az=-55, el=28, zoom=1.0, focal=None, parallel=False):
    a, e = np.radians(az), np.radians(el)
    d = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])
    p.camera_position = [tuple(d * 1000), (0, 0, 0), (0, 0, 1)]
    p.reset_camera()
    if focal is not None:
        fp = np.array(p.camera.focal_point); sh = np.array(focal) - fp
        p.camera.focal_point = tuple(fp + sh); p.camera.position = tuple(np.array(p.camera.position) + sh)
    p.camera.parallel_projection = parallel
    p.camera.zoom(zoom)
    p.reset_camera_clipping_range()


def ortho(p, normal, up, focal, scale):
    """Orthographic close-up looking along -normal at `focal`; `scale` = half-height in mm."""
    focal = np.array(focal, float)
    p.camera.position = tuple(focal + 500 * np.array(normal, float))
    p.camera.focal_point = tuple(focal)
    p.camera.up = tuple(up)
    p.camera.parallel_projection = True
    p.camera.parallel_scale = scale
    p.reset_camera_clipping_range()


def label(p, text, pos="upper_left", size=14):
    p.add_text(text, position=pos, font_size=size, color="#191919")


def save(p, name):
    p.render()
    p.screenshot(str(IMG / name))
    p.close()
    print("wrote", name)


def explode(grp, name):
    return {"base": (0, 0, -95), "busbars": (0, 0, -60 if "BOTTOM" in name else 60),
            "holders": (0, 0, -35 if "BOTTOM" in name else 35),
            "headers": (0, -70 if name.endswith("IN") else 70, 0),
            "ports": (0, -70 if name.endswith("IN") else 70, 0),
            "potting": (0, 0, 0), "endplates": (-60 if name.endswith("A") else 60, 0, 0)}.get(grp, (0, 0, 0))


def gif(frames_glob_dir: Path, out: Path, fps=12, width=720):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(frames_glob_dir / "f%03d.png"),
                    "-vf", f"scale={width}:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128[p];[b][p]paletteuse=dither=bayer",
                    "-loop", "0", str(out)], check=True)
    print("wrote", out.name, round(out.stat().st_size / 1e6, 2), "MB")


def turntable(meshes, out_name, n=48, zoom=1.55, opacity=None):
    d = FRAMES / out_name; d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("*.png"):
        f.unlink()
    p = pv.Plotter(off_screen=True, window_size=(960, 600), lighting="three lights")
    p.set_background("white"); add(p, meshes, opacity=opacity)
    p.show(auto_close=False)
    camera(p, az=-55, el=26, zoom=zoom)
    base_pos = np.array(p.camera.position); fp = np.array(p.camera.focal_point)
    for i, a in enumerate(np.linspace(0, 2 * np.pi, n, endpoint=False)):
        v = base_pos - fp
        R = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
        p.camera.position = tuple(fp + R @ v); p.camera.focal_point = tuple(fp); p.camera.up = (0, 0, 1)
        p.render(); p.screenshot(str(d / f"f{i:03d}.png"))
    p.close()
    gif(d, IMG / out_name)


def exploded_gif(bodies, out_name, n=36, hide=()):
    d = FRAMES / out_name; d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("*.png"):
        f.unlink()
    p = pv.Plotter(off_screen=True, window_size=(960, 600), lighting="three lights")
    p.set_background("white")
    actors = {}
    meshes = merged(bodies, hide=hide)
    for grp, m in meshes.items():
        r, g, b, _ = bm.COLOURS[grp]
        actors[grp] = p.add_mesh(m.copy(), color=(r, g, b), smooth_shading=False)
    p.show(auto_close=False)
    camera(p, az=-50, el=24, zoom=1.2)
    ts = np.r_[np.linspace(0, 1, n // 2), np.ones(6), np.linspace(1, 0, n // 2)]
    for i, t in enumerate(ts):
        s = 0.5 - 0.5 * np.cos(np.pi * t)
        ex = merged(bodies, offsets=lambda g_, nme: tuple(s * np.array(explode(g_, nme))), hide=hide)
        for grp, m in ex.items():
            actors[grp].mapper.SetInputData(m)
        p.render(); p.screenshot(str(d / f"f{i:03d}.png"))
    p.close()
    gif(d, IMG / out_name, fps=14)


def export_glb(meshes: dict, path: Path):
    scene = trimesh.Scene()
    for grp, m in meshes.items():
        tri = m.triangulate()
        faces = tri.faces.reshape(-1, 4)[:, 1:]
        tm = trimesh.Trimesh(vertices=np.asarray(tri.points) / 1000.0, faces=faces, process=False)   # metres
        r, g, b, _ = bm.COLOURS[grp]
        tm.visual = trimesh.visual.ColorVisuals(tm, face_colors=np.tile([int(r * 255), int(g * 255), int(b * 255), 255], (len(faces), 1)))
        tm.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0]))           # z-up -> y-up
        scene.add_geometry(tm, node_name=grp)
    scene.export(str(path))
    print("wrote", path.name, round(path.stat().st_size / 1e6, 2), "MB")


# ------------------------------------------------------------------ main
def main():
    v1g = bm.build(bm.load_params(bm.params_path("v1")), "v1")
    v2g = bm.build(bm.load_params(bm.params_path("v2")), "v2")
    B1, B2 = body_meshes(v1g), body_meshes(v2g)
    M1, M2 = merged(B1), merged(B2)

    # ---- V1 gallery (names kept from the first release of the repo) ----
    p = plotter(); add(p, merged(B1, hide=("endplates", "busbars"))); camera(p, -58, 30, 1.45); save(p, "01_iso.png")
    p = plotter(); add(p, merged(B1, hide=("endplates", "busbars", "holders")))
    p.camera_position = [(74, 247.5, 1000), (74, 247.5, 0), (1, 0, 0)]; p.reset_camera(); p.camera.zoom(1.3); save(p, "02_top.png")
    p = plotter(); add(p, M1); camera(p, 125, 25, 1.6); save(p, "03_iso_closed.png")
    p = plotter(); add(p, merged(B1, offsets=explode)); camera(p, -50, 24, 1.45); save(p, "04_exploded.png")

    # 05: true section through the whole V1 module at mid-length (x-z plane), orthographic
    sec = clipped(B1, (0, 1, 0), (0, 250.0, 0), hide=("endplates", "busbars", "base"))
    p = plotter((1600, 800)); add(p, sec); ortho(p, (0, 1, 0), (0, 0, 1), (74, 250, 35), 48)
    save(p, "05_section_mid.png")

    # ---- V2 gallery ----
    p = plotter(); add(p, merged(B2, hide=("endplates", "busbars")), opacity={"potting": 0.35}); camera(p, -58, 30, 1.45)
    save(p, "v2_01_iso.png")
    p = plotter(); add(p, merged(B2, offsets=explode, hide=("potting",))); camera(p, -50, 24, 1.4); save(p, "v2_04_exploded.png")

    # close-ups per design decision (orthographic sections)
    box = (55, 100, 225, 275, -5, 80)
    for tag, B in (("v1", B1), ("v2", B2)):
        sec = clipped(B, (0, 1, 0), (0, 250.0, 0), hide=("endplates", "busbars", "base"), box=box)
        p = plotter((1000, 1000)); add(p, sec)
        xr = bm.ribbon_x(bm.load_params(bm.params_path(tag))["geometry"])[1]
        ortho(p, (0, 1, 0), (0, 0, 1), (xr, 250, 35), 33)
        save(p, f"closeup_ribbon_section_{tag}.png")
    zc = {"v1": 35.0, "v2": 37.78}
    for tag, B in (("v1", B1), ("v2", B2)):
        g = bm.load_params(bm.params_path(tag))["geometry"]
        xr = bm.ribbon_x(g)[1]
        sec = clipped(B, (0, 0, 1), (0, 0, zc[tag]), hide=("endplates", "busbars", "base", "holders"),
                      box=(xr - 30, xr + 30, 190, 260, -5, 80))
        p = plotter((1000, 1000)); add(p, sec)
        ortho(p, (0, 0, 1), (0, 1, 0), (xr, 231, zc[tag]), 13)
        save(p, f"closeup_contact_{tag}.png")
    # header-to-ribbon junction and port (V2)
    g2 = bm.load_params(bm.params_path("v2"))["geometry"]
    sec = clipped(B2, (0, 0, 1), (0, 0, 37.78), hide=("busbars", "base", "holders"), box=(-25, 60, -45, 15, -5, 80))
    p = plotter((1200, 900)); add(p, sec); ortho(p, (0, 0, 1), (0, 1, 0), (15, -15, 37.78), 30)
    save(p, "closeup_header_port_v2.png")
    # outer rows highlighted (V1)
    outer = [m for n, m in B1["cells"] if (n.startswith("CELL_A_b0") or n.startswith("CELL_B_b3"))]
    p = plotter((1600, 700)); add(p, merged(B1, hide=("endplates", "busbars", "holders")), opacity={"cells": 0.25},
                                  highlight=pv.merge(outer))
    ortho(p, (0, 0, 1), (-1, 0, 0), (74, 247.5, 35), 122)
    save(p, "closeup_outer_rows_v1.png")

    # ---- GIFs ----
    turntable(merged(B2, hide=("endplates", "busbars")), "turntable_v2.gif", opacity={"potting": 0.35})
    turntable(merged(B1, hide=("endplates", "busbars")), "turntable.gif")
    exploded_gif(B2, "exploded_v2.gif", hide=("potting",))

    # ---- GLB for the Pages viewer (z-up -> y-up, metres) ----
    export_glb(merged(B1, hide=("endplates", "busbars")), ROOT / "docs" / "model.glb")
    export_glb(merged(B1, offsets=explode), ROOT / "docs" / "model_exploded.glb")
    export_glb(merged(B2, hide=("endplates", "potting", "busbars")), ROOT / "docs" / "model_v2.glb")
    export_glb(merged(B2, offsets=explode, hide=("potting",)), ROOT / "docs" / "model_v2_exploded.glb")


if __name__ == "__main__":
    main()
