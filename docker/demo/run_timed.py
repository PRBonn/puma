"""Run one of the upstream apps unchanged and record the time of each step.

Usage: run_timed.py <times.csv> <upstream script> [script options...]

The functions that the script imports from the puma package are wrapped with a
timer before the script starts. One CSV row is written per call, at once, so
an interrupted run keeps its data.
"""

import functools
import os
import runpy
import sys
import time

import puma.mesh
import puma.preprocessing
import puma.registration
from puma.registration import scan2mesh


def timed(function, name, out):
    """Return function wrapped with a timer that appends a CSV row."""

    @functools.wraps(function)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        result = function(*args, **kwargs)
        elapsed = time.perf_counter() - start
        out.write(f"{name},{elapsed:.6f},{os.getloadavg()[0]:.2f}\n")
        out.flush()
        return result

    return wrapper


def main():
    """Install the timers and run the upstream script."""
    csv_path, script = sys.argv[1], sys.argv[2]
    with open(csv_path, "w", encoding="utf-8") as out:
        out.write("step,seconds,load1\n")
        # "inner_icp" rows: with "strategy: raycasting" the frame-to-mesh step
        # failed or jumped and upstream used frame-to-frame ICP instead; with
        # "strategy: sample" it is the normal registration.
        scan2mesh.run_icp = timed(puma.registration.run_icp, "inner_icp", out)
        for module, attribute, name in (
            (puma.preprocessing, "preprocess", "preprocess"),
            (puma.registration, "register_scan_to_mesh", "register"),
            (puma.registration, "run_icp", "icp"),
            (puma.mesh, "create_mesh_from_map", "poisson"),
        ):
            setattr(
                module, attribute, timed(getattr(module, attribute), name, out)
            )
        sys.argv = sys.argv[2:]
        runpy.run_path(script, run_name="__main__")


if __name__ == "__main__":
    main()
