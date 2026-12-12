"""Off-body pure bending benchmark with Open CASCADE STEP and CalculiX C3D8."""

import argparse
from dataclasses import asdict, dataclass, replace
import json
from math import isclose, isfinite, log2
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import OCP
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Reader, STEPControl_Writer
from OCP.TopAbs import TopAbs_SOLID


def require(test, message):
    if not test:
        raise ValueError(message)


@dataclass(frozen=True)
class Beam:
    length_mm: float = 120.0
    width_mm: float = 12.0
    depth_mm: float = 6.0
    modulus_mpa: float = 10000.0
    moment_nmm: float = 30.0

    def __post_init__(self):
        require(all(isfinite(x) and x > 0 for x in asdict(self).values()),
                "Expected positive finite parameters")

    @property
    def inertia_mm4(self):
        return self.width_mm * self.depth_mm**3 / 12

    @property
    def tip_mm(self):
        return -self.moment_nmm * self.length_mm**2 / (2 * self.modulus_mpa * self.inertia_mm4)


def step_roundtrip(folder, beam):
    """Only the generated rectangular prism is supported by this mesher."""
    path = str(folder / "beam.step")
    dims = beam.length_mm, beam.width_mm, beam.depth_mm
    writer = STEPControl_Writer()
    shape = BRepPrimAPI_MakeBox(*dims).Shape()
    require(writer.Transfer(shape, STEPControl_AsIs) == IFSelect_RetDone, "STEP transfer")
    require(writer.Write(path) == IFSelect_RetDone, "STEP export")
    reader = STEPControl_Reader()
    require(reader.ReadFile(path) == IFSelect_RetDone and reader.TransferRoots() == 1,
            "Expected a single STEP root")
    imported = reader.OneShape()
    require(imported.ShapeType() == TopAbs_SOLID and BRepCheck_Analyzer(imported).IsValid(),
            "Invalid STEP solid")
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(imported, box, False, False)
    limits = box.Get()
    require(all(isclose(x, y, abs_tol=1e-8) for x, y in zip(limits, (0, 0, 0) + dims)),
            "STEP dimensions changed")
    length, width, depth = limits[3:]
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(imported, props)
    require(isclose(props.Mass(), length * width * depth, rel_tol=1e-9), "Volume mismatch")
    # Unit density. Combining the centroidal tensor components isolates integral z^2 dV.
    tensor = props.MatrixOfInertia()
    ix, iy, iz = [tensor.Value(i, i) for i in (1, 2, 3)]
    inertia = (ix + iy - iz) / (2 * length)
    require(isclose(inertia, beam.inertia_mm4, rel_tol=1e-8),
            "Cross-section inertia mismatch")
    return replace(beam, length_mm=length, width_mm=width, depth_mm=depth), inertia


def deck(beam, n, reverse=False):
    """One element across the width and two through the depth. Zero Poisson ratio."""
    length, width, depth = beam.length_mm, beam.width_mm, beam.depth_mm
    require(type(n) is int and n > 0, "Invalid mesh count")
    lines = ["*NODE"]
    for i in range(n + 1):
        for j in range(6):
            x = length * i / n
            y = width * (j % 2)
            z = depth * (j // 2) / 2
            lines.append(f"{6*i+j+1},{x:.12g},{y:.12g},{z:.12g}")
    lines.append("*ELEMENT,TYPE=C3D8,ELSET=BAR")
    for i in range(n):
        for layer in range(2):
            start = 6*i + 2*layer + 1
            nodes = [start + k for k in (0, 6, 7, 1, 2, 8, 9, 3)]
            lines.append(",".join(map(str, [2*i+layer+1] + nodes)))
    lines += [
        "*NSET,NSET=ROOT,GENERATE", "1,6,1",
        "*NSET,NSET=TIP,GENERATE", f"{6*n+1},{6*n+6},1",
        "*MATERIAL,NAME=TEST", "*ELASTIC", f"{beam.modulus_mpa:.12g},0.",
        "*SOLID SECTION,ELSET=BAR,MATERIAL=TEST", "*BOUNDARY", "ROOT,1,3",
        "*STEP", "*STATIC", "*CLOAD",
    ]
    # Consistent nodal forces for a linear end traction. The two middle nodes cancel.
    force = beam.moment_nmm / (2 * depth) * (-1 if reverse else 1)
    for j in (1, 2, 5, 6):
        fx = force if j > 3 else -force
        lines.append(f"{6*n+j},1,{fx:.12g}")
    lines += ["*NODE PRINT,NSET=TIP", "U", "*NODE PRINT,NSET=ROOT", "RF", "*END STEP"]
    return "\n".join(lines) + "\n"


def parse_nodes(data, title, first):
    rows = data.split(title)
    require(len(rows) == 2, f"Missing or duplicate {title}")
    values = {}
    for line in rows[1].partition("\n")[2].lstrip().splitlines():
        if not line.strip():
            break
        node, *fields = line.split()
        xyz = tuple(float(f) for f in fields)
        require(len(xyz) == 3 and all(map(isfinite, xyz)), "Invalid solver vector")
        require(int(node) not in values, "Duplicate node")
        values[int(node)] = xyz
    require(set(values) == set(range(first, first + 6)), "Unexpected node set")
    return values


def solve(folder, beam, n, reverse=False):
    job = f"mesh{n}" + ("_reversed" if reverse else "")
    (folder / f"{job}.inp").write_text(deck(beam, n, reverse))
    run = subprocess.run(
        [os.environ.get("CCX", "ccx"), job], cwd=folder, check=True, timeout=60,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        env=dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", UCX_VFS_ENABLE="n")
    )
    (folder / f"{job}.txt").write_text(run.stdout)
    require("Job finished" in run.stdout and "*ERROR" not in run.stdout, "Incomplete solve")
    version = re.search(r"CalculiX Version ([\d.]+)", run.stdout)
    require(version, "Missing CalculiX identification")
    data = (folder / f"{job}.dat").read_text()
    tip = parse_nodes(data, "displacements (vx,vy,vz) for set TIP", 6*n + 1)
    reactions = parse_nodes(data, "forces (fx,fy,fz) for set ROOT", 1)
    uz = [u[2] for u in tip.values()]
    require(max(uz) < 0, "Tip displacement has wrong sign")
    require(max(uz) - min(uz) < 1e-5 * abs(beam.tip_mm), "End plane distortion")
    balance = [sum(f[a] for f in reactions.values()) for a in range(3)]
    require(max(map(abs, balance)) < 1e-5 * beam.moment_nmm / beam.depth_mm, "Force imbalance")
    torque = sum(((j-1)//2 - 1) * beam.depth_mm/2 * f[0] for j, f in reactions.items())
    require(isclose(torque, -beam.moment_nmm, rel_tol=1e-5), "Moment imbalance")
    value = sum(uz) / len(uz)
    return version.group(1), value, torque


def benchmark(folder, design):
    geometry, inertia = step_roundtrip(folder, design)
    rejection = "Tip displacement has wrong sign"
    try:
        solve(folder, geometry, 10, reverse=True)
    except ValueError as error:
        if str(error) != rejection:
            raise
    else:
        raise RuntimeError("The reversed end moment passed")
    rows = []
    for n in (10, 20, 40, 80, 160, 320):
        version, tip, torque = solve(folder, geometry, n)
        err = abs(tip / design.tip_mm - 1)
        rows.append(dict(axial_cells=n, elements=2*n, tip_mm=round(tip, 10),
                         reaction_nmm=round(torque, 8), relative_error=round(err, 9)))
    errors = [r["relative_error"] for r in rows]
    require(all(a > b > 0 for a, b in zip(errors, errors[1:])), "Expected falling errors")
    order = log2(errors[-2] / errors[-1])
    require(errors[-1] < 0.003 and 1.95 < order < 2.05, "Refinement check failed")
    return dict(scope="Synthetic linear elastic benchmark only", ocp=OCP.__version__,
                calculix=version, input=asdict(design), poisson_ratio=0, element="C3D8",
                step_inertia_mm4=round(inertia, 8), exact_tip_mm=design.tip_mm,
                reversed_load_rejected=rejection, final_order=round(order, 5), meshes=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--length-mm", type=float, default=Beam.length_mm)
    parser.add_argument("--width-mm", type=float, default=Beam.width_mm)
    parser.add_argument("--depth-mm", type=float, default=Beam.depth_mm)
    parser.add_argument("--out", type=Path, help="Keep STEP, decks and logs in a new directory")
    parser.add_argument("--report", type=Path, help="Write the JSON summary to this path")
    args = parser.parse_args()
    design = Beam(args.length_mm, args.width_mm, args.depth_mm)
    with TemporaryDirectory() as tmp:
        if args.out:
            args.out.mkdir(parents=True, exist_ok=False)
        record = benchmark(args.out or Path(tmp), design)
    data = json.dumps(record, indent=2, allow_nan=False) + "\n"
    if args.report:
        args.report.write_text(data)
    print(data, end="")


if __name__ == "__main__":
    main()
