"""
Body-by-body check of the CadQuery rebuild against volumes measured in SolidCraft.

The reference numbers in cad/solidcraft/<version>_measured.json were measured by SolidCraft's own
kernel (`measure`, summary mode) after replaying the design's timeline. Bodies are
paired by bounding-box position, so naming differences between the two tools do not matter.

    python cad/verify_geometry.py          # writes cad/verification.json, exit code 1 on failure
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

sys.path.insert(0, str(Path(__file__).parent))
import build_model as bm  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TOL_REL = 1e-6      # acceptance: relative volume error per body
TOL_BBOX = 1e-3     # mm, bounding-box corners


def tight_volume(shape) -> float:
    """Volume with a tight integration tolerance (OCC's default Volume() is too loose
    on curved faces; eps = 1e-7 keeps cylinder volumes to ~1e-10 relative)."""
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape.wrapped, props, 1e-7, False)
    return props.Mass()


def bbox(shape):
    b = shape.BoundingBox()
    return [b.xmin, b.ymin, b.zmin], [b.xmax, b.ymax, b.zmax]


def key(lo, hi):
    return tuple(round(v, 1) for v in (*lo, *hi))


def verify(version: str = "v1") -> dict:
    ref = json.loads((ROOT / "cad" / "solidcraft" / f"{version}_measured.json").read_text())
    groups = bm.build(bm.load_params(bm.params_path(version)), version=version)
    ref_by_key = {key(v["bbox"]["min"], v["bbox"]["max"]): (n, v) for n, v in ref.items()}
    rows, worst, unmatched = [], 0.0, []
    for grp, items in groups.items():
        for name, shp in items:
            lo, hi = bbox(shp)
            # OCC bounding boxes carry a small gap; tighten them with an optimal box
            from OCP.Bnd import Bnd_Box
            from OCP.BRepBndLib import BRepBndLib
            bb = Bnd_Box(); BRepBndLib.AddOptimal_s(shp.wrapped, bb, False, False)
            x0, y0, z0, x1, y1, z1 = bb.Get()
            lo, hi = [x0, y0, z0], [x1, y1, z1]
            k = key(lo, hi)
            if k not in ref_by_key:
                unmatched.append(name); continue
            rname, r = ref_by_key.pop(k)
            v = tight_volume(shp)
            rel = abs(v - r["volume_mm3"]) / r["volume_mm3"]
            dbb = max(abs(a - b) for a, b in zip(lo + hi, r["bbox"]["min"] + r["bbox"]["max"]))
            worst = max(worst, rel)
            rows.append({"group": grp, "cadquery": name, "solidcraft": rname, "V_cadquery_mm3": v,
                         "V_solidcraft_mm3": r["volume_mm3"], "rel_err": rel, "bbox_err_mm": dbb})
    total_cq = sum(r["V_cadquery_mm3"] for r in rows)
    total_sc = sum(v["volume_mm3"] for v in ref.values())
    out = {
        "version": version,
        "bodies_solidcraft": len(ref), "bodies_matched": len(rows),
        "unmatched_cadquery": unmatched, "unmatched_solidcraft": [n for n, _ in ref_by_key.values()],
        "worst_rel_volume_err": worst, "worst_bbox_err_mm": max(r["bbox_err_mm"] for r in rows),
        "total_volume_cadquery_mm3": total_cq, "total_volume_solidcraft_mm3": total_sc,
        "total_rel_err": abs(total_cq - total_sc) / total_sc,
        "tolerance_rel": TOL_REL,
        "pass": (not unmatched and not ref_by_key and worst < TOL_REL),
        "bodies": rows,
    }
    return out


if __name__ == "__main__":
    report = {}
    ok = True
    for ver in sys.argv[1:] or ["v1", "v2"]:
        if not (ROOT / "cad" / "solidcraft" / f"{ver}_measured.json").exists():
            print(f"{ver}: no SolidCraft measurement file, skipped"); continue
        r = verify(ver)
        report[ver] = r
        ok &= r["pass"]
        print(f"{ver}: {r['bodies_matched']}/{r['bodies_solidcraft']} bodies matched, "
              f"worst rel volume error {r['worst_rel_volume_err']:.2e}, worst bbox error {r['worst_bbox_err_mm']:.2e} mm, "
              f"{'PASS' if r['pass'] else 'FAIL'}")
    (ROOT / "cad" / "verification.json").write_text(json.dumps(report, indent=1))
    sys.exit(0 if ok else 1)
