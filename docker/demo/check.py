"""Compare the results of run_demo.sh with Table II and print the verdict.

Usage: check.py <sequence> <scans used> <scans in the sequence>
"""

import pathlib
import re
import sys

# Table II of the paper, row "Ours (depth 10), RC": t_err %, r_err deg/100 m.
PAPER_RC = {
    "00": (1.46, 0.68),
    "01": (3.38, 1.00),
    "02": (1.86, 0.72),
    "03": (1.60, 1.10),
    "04": (1.63, 0.92),
    "05": (1.20, 0.61),
    "06": (0.88, 0.42),
    "07": (0.72, 0.55),
    "08": (1.44, 0.61),
    "09": (1.51, 0.66),
    "10": (1.38, 0.84),
}
MARGIN = 1.25


def main():
    """Print PASS when the ray-casting row is within 25 % of the paper."""
    sequence, used, total = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    result = pathlib.Path(f"results/{sequence}_rc.eval")
    if not result.exists():
        print("[demo] RESULT: NONE (variant rc was not run)")
        return
    match = re.search(r"t_err (\S+) % r_err (\S+)", result.read_text())
    t_err, r_err = float(match.group(1)), float(match.group(2))
    if used < total or sequence not in PAPER_RC:
        print(
            f"[demo] RESULT: NONE ({used} of {total} scans, no paper value; "
            f"t_err {t_err} r_err {r_err})"
        )
        return
    t_ref, r_ref = PAPER_RC[sequence]
    passed = t_err <= MARGIN * t_ref and r_err <= MARGIN * r_ref
    print(
        f"[demo] RESULT: {'PASS' if passed else 'FAIL'} sequence {sequence} "
        f"t_err {t_err:.2f} % (paper {t_ref}) "
        f"r_err {r_err:.2f} deg/100m (paper {r_ref})"
    )
    if not passed:
        sys.exit(1)


if __name__ == "__main__":
    main()
