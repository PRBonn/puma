"""Run the PUMA pipeline on Mai City, sequence 01. No registration is needed.

Usage: mai_city.py [number of scans, default 100]

Downloads only the beginning (92 MB) of the authors' archive, which holds the
100 scans of sequence 01 and their ground-truth poses. Then it runs the
upstream puma_pipeline.py with config/puma.yml and compares the last pose with
the ground truth. The limits are ours: the paper has no odometry result for
this data set. According to their readme.txt, these .ply scans are already
preprocessed; the pipeline preprocesses them once more.
"""

import os
import pathlib
import subprocess
import sys
import tarfile
import urllib.request

import numpy as np

from puma.utils import cam2vel, load_poses

URL = "https://www.ipb.uni-bonn.de/html/projects/mai_city/mai_city.tar.gz"
PREFIX = "mai_city/ply/sequences/01/"
APPS = pathlib.Path("/opt/puma/apps")
MAX_T_PERCENT = 2.0
MAX_R_DEG = 2.0


def download(target):
    """Stream the archive and stop after the files of sequence 01."""
    print(f"[mai] reading the first 92 MB of {URL}", flush=True)
    with urllib.request.urlopen(URL, timeout=60) as stream:  # nosec B310
        with tarfile.open(fileobj=stream, mode="r|gz") as archive:
            for member in archive:
                if member.isfile() and member.name.startswith(PREFIX):
                    path = target / member.name[len(PREFIX) :]
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(archive.extractfile(member).read())
                if member.name == PREFIX + "poses.txt":
                    return
    raise RuntimeError("poses.txt of sequence 01 not found in the archive")


def main():
    """Download, run and check."""
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    out = pathlib.Path(os.environ.get("OUT_DIR", "/out"))
    data = out / "mai_city" / "ply"
    sequence = data / "sequences" / "01"
    if not (sequence / "poses.txt").exists():
        download(sequence)
    config = (APPS / "config" / "puma.yml").read_text()
    config = config.replace("n_threads: -1", "n_threads: 1")  # issue #21
    (out / "puma_mai.yml").write_text(config)
    script = APPS / "pipelines" / "slam" / "puma_pipeline.py"
    command = [sys.executable, str(script), "-c", "puma_mai.yml"]
    command += ["-d", str(data), "-s", "01", "-n", str(count)]
    subprocess.run(command, cwd=out, check=True)  # nosec B603

    result = "results/mai_city_01_depth_10_cropped_p2l_raycasting.txt"
    # The pipeline writes camera poses; Mai City has LiDAR poses.
    estimate = cam2vel(np.array(load_poses(str(out / result))))
    truth = np.array(load_poses(str(sequence / "poses.txt")))[:count]
    truth = np.linalg.inv(truth[0]) @ truth
    steps = np.diff(truth[:, :3, 3], axis=0)
    distance = np.linalg.norm(steps, axis=1).sum()
    error = np.linalg.inv(truth[-1]) @ estimate[-1]
    t_err = 100 * np.linalg.norm(error[:3, 3]) / distance
    cosine = np.clip((np.trace(error[:3, :3]) - 1) / 2, -1, 1)
    r_err = np.degrees(np.arccos(cosine))
    checks = (
        (f"poses {len(estimate)} of {count}", len(estimate) == count),
        (
            f"end position error {t_err:.2f} % of {distance:.0f} m "
            f"(limit {MAX_T_PERCENT} %)",
            t_err <= MAX_T_PERCENT,
        ),
        (
            f"end rotation error {r_err:.2f} deg (limit {MAX_R_DEG} deg)",
            r_err <= MAX_R_DEG,
        ),
    )
    for text, passed in checks:
        print(f"[mai] {'PASS' if passed else 'FAIL'} {text}")
    passed = all(ok for _, ok in checks)
    print(f"[mai] RESULT: {'PASS' if passed else 'FAIL'}")
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
