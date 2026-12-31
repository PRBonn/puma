"""KITTI odometry metric (segments of 100 to 800 m, one start every 10 scans).

Usage: eval_kitti.py <ground_truth.txt> <estimate.txt> [name]
Prints the translation error in % and the rotation error in deg/100 m, the
units of Table II of the paper.
"""

import sys

import numpy as np

LENGTHS = (100, 200, 300, 400, 500, 600, 700, 800)
STEP = 10


def load(path):
    """Read a KITTI pose file as an (N, 4, 4) array."""
    rows = np.loadtxt(path, ndmin=2).reshape(-1, 3, 4)
    poses = np.tile(np.eye(4), (len(rows), 1, 1))
    poses[:, :3, :] = rows
    return poses


def sequence_errors(truth, estimate):
    """Return (t_err %, r_err deg/100 m, number of segments)."""
    steps = np.linalg.norm(np.diff(truth[:, :3, 3], axis=0), axis=1)
    dist = np.concatenate(([0.0], np.cumsum(steps)))
    t_errs, r_errs = [], []
    for first in range(0, len(truth), STEP):
        for length in LENGTHS:
            beyond = np.nonzero(dist > dist[first] + length)[0]
            if not len(beyond):
                continue
            last = beyond[0]
            delta_gt = np.linalg.inv(truth[first]) @ truth[last]
            delta = np.linalg.inv(estimate[first]) @ estimate[last]
            error = np.linalg.inv(delta) @ delta_gt
            cosine = np.clip(0.5 * (np.trace(error[:3, :3]) - 1.0), -1, 1)
            t_errs.append(np.linalg.norm(error[:3, 3]) / length)
            r_errs.append(np.arccos(cosine) / length)
    if not t_errs:
        return float("nan"), float("nan"), 0
    return (
        100 * np.mean(t_errs),
        100 * np.degrees(np.mean(r_errs)),
        len(t_errs),
    )


def main():
    """Evaluate one trajectory."""
    truth, estimate = load(sys.argv[1]), load(sys.argv[2])
    name = sys.argv[3] if len(sys.argv) > 3 else sys.argv[2]
    count = min(len(truth), len(estimate))
    t_err, r_err, segments = sequence_errors(truth[:count], estimate[:count])
    print(
        f"[eval] {name}: poses {len(estimate)}/{len(truth)} "
        f"t_err {t_err:.3f} % r_err {r_err:.3f} deg/100m "
        f"({segments} segments)"
    )


if __name__ == "__main__":
    main()
