---
venue: ICRA
year: 2021
repo: PRBonn__puma
url: https://github.com/PRBonn/puma
commit: 62a1837
paper: "Poisson Surface Reconstruction for LiDAR Odometry and Mapping"
languages: Python, C++ (pybind11)
ros: none
upstream_docker: "prebuilt image works (ignaciovizzo/puma, 2022, with docker/apps/Dockerfile); docker/builder/Dockerfile broken (pybind11 missing in pip's isolated build, then pyembree does not compile)"
replication_files: "docker/Dockerfile.demo, docker/demo/ (run_demo.sh, run_timed.py, eval_kitti.py, check.py, mai_city.py)"
base_image: "ignaciovizzo/puma (Ubuntu 20.04, Open3D 0.15.2), pinned by digest"
gpu_required: "no"
data: "KITTI odometry sequence 07 complete and 31 scans of 00 (registration needed); Mai City from the authors' site (3.7 GB)"
demo: "the upstream pipeline on the complete KITTI 07 sequence (1101 scans): frame-to-mesh odometry and Poisson mesh map, scored with the official KITTI metric against Table II"
run_command: "docker build -f docker/Dockerfile.demo -t osrr/prbonn__puma:demo . && docker run --rm --cpus=3 --memory=24g -v <kitti>:/data:ro -v <out>:/out osrr/prbonn__puma:demo 07"
result: partial
result_detail: "KITTI 07, 1101 scans: ray-casting odometry 0.80 % / 0.65 deg/100m (paper 0.72 / 0.55, own limit +25 % passed) and better than vertex sampling (1.24 / 0.87); but with the released configs three ICP baselines are better (0.64 to 0.78 %; paper 1.19 to 8.35 %), map 427 MB against 306 MB, ray casting not faster than sampling with the image's Open3D 0.15.2, and Mai City F-score 66 against 96. Mesh vertex counts of Table III equal the authors' exactly"
fixes: "ldconfig for libembree in the prebuilt image; n_threads 1 instead of -1 for the Poisson step (random segmentation fault at scan 338, authors' advice in issue #21); own runner, step timers and KITTI evaluator, since the repository has none"
image_size: 3 GB
build_minutes: 3
work_minutes: 195
date: "2026-12-31"
---

## Summary

PUMA registers each LiDAR scan to a triangle mesh made from the last 30 scans by Poisson surface reconstruction. The
authors' prebuilt image and unchanged apps ran the complete KITTI sequence 07. The main number is reproduced: 0.80 % and
0.65 deg/100 m, against 0.72 and 0.55 in Table II. This is inside the limit of +25 % that was fixed before the first run.

The result is **partial** because other claims did not hold with the released code. The paper's method is not the best row on
sequence 07, the map is larger than in Fig. 4, ray casting is slower than vertex sampling, and Table I was not reached. For the
first three there is a likely or tested explanation (below); for Table I there is none. Only one of the 11 sequences was run.

## Repository

- `apps/pipelines/slam/puma_pipeline.py`: the method. `apps/pipelines/odometry`: ICP baselines of Table II.
  `apps/pipelines/mapping`: maps from ground-truth poses. `apps/config`: parameters.
- `strategy: raycasting` in `puma.yml` is the row "Ours, RC"; `strategy: sample` is "Ours, NN".
- No evaluation code. In issue #14 an author posts the notebooks behind Tables I and III (`evaluation.zip`).
- One branch (`main`), 22 issues; all closed except #22, in which a user reports overlapping walls and artefacts on Mai City.

## Steps

1. Read the paper (Tables I to III and Fig. 4 as page images), the code and the issues. Wrote the limits A to G before any
   run; they were not changed.
2. Upstream Docker. `docker/apps/Dockerfile` builds on the prebuilt image `ignaciovizzo/puma` (2022-04-04) and works; it was
   built directly, because the Makefile calls `docker-compose` (v1), which our computer does not have.
   `docker/builder/Dockerfile` fails: `ModuleNotFoundError: No module named 'pybind11'` (issue #20). With
   `--no-build-isolation` this step passes, and then `pyembree-0.1.6` stops with `Error compiling Cython file` (repaired later, see the last section).
3. The prebuilt image alone cannot import pyembree (`libembree.so.2: cannot open shared object file`). `ldconfig` repairs it.
   In the apps image `apt-get install` runs `ldconfig`, so upstream's own route is not affected. `docker/Dockerfile.demo` is
   the prebuilt image plus `ldconfig` plus the scripts.
4. Evaluator: `eval_kitti.py` agrees with the unmodified functions of the official KITTI devkit to 0.001 on 4 trajectories
   of other methods and on all trajectories below.
5. Ground truth: the `poses.txt` beside our copy of the 07 scans was **not** KITTI's ground truth (mean difference
   0.48 m, maximum 1.08 m). KITTI's `07.txt` was used instead.
6. 40 scans alone on the computer: 4.1 s Poisson, 0.84 s registration, 0.07 s preprocessing per scan (load average 3 to 6).
7. First full run with `n_threads: -1`: `Segmentation fault` in the Poisson step at scan 338, after 308 good
   reconstructions. The same local map then worked 12 times with three threads and 5 times with one, so the crash is random. An
   author advises one thread for the same error (issue #21). The full runs of RC and NN therefore use `n_threads: 1`; the
   vertex count of that test map is the same with one and three threads (394117).
8. All rows of Table II that the repository can run, on the complete sequence. Up to two containers ran together.
9. Extra ICP runs, map size, Table III and Mai City; see below.

## Result

```
[eval] 07 rc: poses 1101/1101 t_err 0.803 % r_err 0.652 deg/100m (317 segments)
[demo] RESULT: PASS sequence 07 t_err 0.80 % (paper 0.72) r_err 0.65 deg/100m (paper 0.55)
```

| Limit (written before the runs) | Paper | Here | Verdict |
| --- | --- | --- | --- |
| A. RC on 07 within +25 % (0.90 / 0.69) | 0.72 / 0.55 | 0.80 / 0.65 | PASS |
| B. RC has the lowest translation error of all rows run | yes | no, 4th of 8 | FAIL |
| D. Map of 07 from ground-truth poses, 260 to 352 MB | 306 MB | 427 MB | FAIL |
| E. Mesh vertices within 5 % | 32316 / 101338 / 304405 | the same three numbers | PASS |
| E. Ray casting faster than sampling | 1.73 / 1.54 / 1.47 times | 0.22 / 0.29 / 0.47 times | FAIL |
| F. Meshing more than 5 times matching (does not decide) | 5 s against 0.5 s | 6.5 against 0.97 s; 4.1 against 0.84 s in the 40-scan test | borderline |
| G. Optional: Mai City F-score within 5 points | 95.91 | 66.2 | FAIL |

Table II, sequence 07 (translation % / rotation deg per 100 m), released configs:

| Map | Method | Paper | Here | Within 30 % (C) |
| --- | --- | --- | --- | --- |
| none | point-to-point | 4.92 / 2.43 | 2.58 / 1.29 | no |
| none | point-to-plane | 5.53 / 4.17 | 3.77 / 2.71 | no |
| none | GICP | 6.40 / 2.87 | 0.78 / 0.52 | no |
| points | point-to-point | 8.35 / 0.56 | 0.64 / 0.37 | no |
| points | point-to-plane | 1.79 / 1.16 | 1.25 / 0.73 | no (30.4 %) |
| points | GICP | 1.19 / 0.78 | 0.71 / 0.55 | no |
| mesh | Ours, NN | 1.88 / 1.36 | 1.24 / 0.87 | no |
| mesh | **Ours, RC** | **0.72 / 0.55** | **0.80 / 0.65** | yes |

RC never needed its frame-to-frame fallback. With the calibration of sequence 07 instead of the constant in
`puma/utils/calibration.py` (that of sequences 00 to 02), RC gives 0.88 / 0.65.

**Why the baselines differ (tested after the FAIL of B).** Sec. IV-D says that all methods use the same normal computation and
that this makes them worse. The released `p2p_icp.yml` and `gicp.yml` have `normals: false`. With `normals: range_image`, which also
limits the scan to 50 m and 64 x 1024 points, the frame-to-frame rows become:

| Frame-to-frame | Paper | range_image, voxel grid | range_image, no voxel grid |
| --- | --- | --- | --- |
| point-to-point | 4.92 / 2.43 | 3.44 / 1.83 | 5.26 / 2.44 |
| point-to-plane | 5.53 / 4.17 | 3.77 / 2.71 | 7.41 / 5.09 |
| GICP | 6.40 / 2.87 | 4.17 / 3.58 | 15.42 / 4.41 |

The frame-to-map rows were repeated the same way later (2026-12-31, for this branch):

| Frame-to-map | Paper | range_image, voxel grid | range_image, no voxel grid |
| --- | --- | --- | --- |
| point-to-point | 8.35 / 0.56 | 0.67 / 0.42 | 0.81 / 0.49 |
| point-to-plane | 1.79 / 1.16 | 1.25 / 0.73 | 1.65 / 1.04 |
| GICP | 1.19 / 0.78 | 1.13 / 0.81 | 1.31 / 0.83 |

`normals: range_image` without the voxel grid is the preprocessing of `puma.yml`. With it, RC (0.80) has the lowest translation error of all
eight rows, as in the paper, but frame-to-map point-to-point is practically equal (0.81) and has a lower rotation error. Frame-to-map
point-to-plane and GICP and frame-to-frame point-to-point are then within 11 % of the paper's translation errors. Frame-to-frame
point-to-plane (+34 %) and GICP (2.4 times), and above all frame-to-map point-to-point (a tenth of the paper's error), are not. With the
voxel grid, frame-to-map point-to-point is better than RC (0.67). So the released configs of the baselines are probably not those of the
paper, but no configuration that we tried gives all six rows. These runs came after the FAIL of B and do not change it.

**Map size (D).** The repository's `get_mesh_size` counts 8-byte coordinates: 9,415,224 vertices and 18,557,137 triangles
give 427 MB. With 4-byte coordinates it is 320 MB, 5 % above the paper. Did the paper count floats? Not confirmed.

**Table III (E)**, authors' notebook functions, 30 scans of sequence 00, times in ms, 3 cores:

| Depth | Vertices (authors, here) | Paper sampling / ray | Open3D 0.15.2 | Open3D 0.12.0, 1 thread |
| --- | --- | --- | --- | --- |
| 8 | 32316, 32316 | 682 / 395 | 43 / 199 | 373 / 244 |
| 9 | 101338, 101338 | 645 / 418 | 58 / 204 | 364 / 256 |
| 10 | 304405, 304405 | 789 / 535 | 135 / 286 | 494 / 329 |

With the Open3D of the paper's time and one thread for ICP the ratios are 1.53, 1.42 and 1.50, as in the paper. With the Open3D of the
authors' 2022 image, or with several threads, nearest-neighbour ICP is faster. In this test (one pair of scans, the notebook's functions) the pose
of ray casting is farther from KITTI's ground truth than that of sampling (0.29 to 0.32 m against 0.06 to 0.09 m). In the full runs of 07 registration took 0.97 s
(RC) and 0.16 s (NN) per scan. The accuracy advantage of RC over NN on the complete sequence 07 does not depend on this.

**Table I (G).** Sequence 01 mapped with the ground-truth poses, compared with the 66.6 million points of sequence 02 (paper: 62.5
million) by the authors' `metrics.py`: precision 51.4, recall 93.0 (98.1 with 20 million samples), F-score 66.2 (67.4), Chamfer
0.023 (paper 93.28, 98.69, 95.91, 0.05). Against the CAD surface the precision is 54, so the sparse ground truth is not the reason.

We looked for a mistake of ours and did not find the reason:

- The `.ply` scans of sequence 01 are already preprocessed (`readme.txt` beside them), and our first test preprocessed them again.
  With the raw `.bin` scans and `bin2ply.py` the result is the same: precision 51.4, recall 93.0 (98.1), F-score 66.2 (67.5).
- The poses and the calibration are right: 100 % of the points of sequence 01 are within 3 cm of sequence 02.
- No voxel grid is used (`downsample: false`). Points without a normal have no effect (F-score 59.9 without them, 59.7 with them).
- The error grows with the distance from the street: precision 78 within 3 m of the vehicle's path, 16 at 10 to 20 m, below 4 beyond 20 m.

Other settings, tried after the FAIL (reference reduced to every third point and 3 million samples, which gives 59.7 instead of 66.2 for the
released settings; compare only within this table):

| Setting | Precision | Recall | F-score |
| --- | --- | --- | --- |
| released | 46.0 | 84.9 | 59.7 |
| density threshold 0.3 instead of 0.1 | 62.7 | 90.4 | 74.0 |
| points nearer than 25 m instead of 50 m | 69.7 | 94.6 | 80.2 |
| range limit 200 m | 24.4 | 64.9 | 35.5 |
| depth 11 | 60.6 | 94.0 | 73.7 |
| depth 12 | 75.6 | 96.8 | 84.9 |
| normals `kdtree`, all points | 20.1 | 57.7 | 29.8 |
| range image 2048 x 64 | 45.6 | 84.6 | 59.2 |
| the 320-beam scans of sequence 02 as input, one reconstruction, depth 12 | 88.0 | 91.8 | 89.8 |

The last row uses the reference scans themselves as input. It only shows that the metric can reach such values; it says nothing about the
paper. One difference is visible in the authors' notebook: their largest distance from a reference point to the map is 4.62 m, and
ours is 22.7 m, at least partly because the released code drops points beyond 50 m (12.5 m with a limit of 200 m). So the map of the paper reached farther and was probably made with other
settings. Which ones is not known.

## How to reproduce

```sh
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/PRBonn__puma.git
cd PRBonn__puma
docker build -f docker/Dockerfile.demo -t osrr/prbonn__puma:demo .
mkdir -p <out> && chmod 777 <out>
# <kitti>: KITTI odometry with sequences/07/{velodyne,calib.txt,times.txt} and poses/07.txt (registration needed)
docker run --rm --cpus=3 --memory=24g -v <kitti>:/data:ro -v <out>:/out osrr/prbonn__puma:demo 07       # 2.5 hours
docker run --rm --cpus=3 --memory=24g -v <kitti>:/data:ro -v <out>:/out osrr/prbonn__puma:demo 07 40    # 2 minutes, no score
docker run --rm --cpus=3 --memory=24g -e VARIANTS="nn f2f_p2p f2f_p2l f2f_gicp map_p2p map_p2l map_gicp gtmap" \
    -v <kitti>:/data:ro -v <out>:/out osrr/prbonn__puma:demo 07                                         # other rows
```

The Mai City demo (`docker/demo/mai_city.py`, no registration needed) was added later, for this branch; see the last section.

`<out>` needs 5 GB for the PLY scans and the map. `-e N_THREADS=-1` gives the upstream thread setting, which can crash.

## Limitations / notes

- One sequence of 11. Sequence 05 (2761 scans) would need about 6 hours with one Poisson thread. The averages of Tables II and III
  were not computed. SuMa and TSDF, which are other software, were not run.
- RC was run once in full. Its first run, with three threads, stopped at scan 338 and is not scored.
- All runs used `--cpus=3` and three pinned cores of an i7-11700KF; the paper used 8 cores. During the full RC run (2 h 20 min) the NN run
  shared the three cores, and other jobs ran on the computer (mean load 5.2). The 40-scan and Table III timings had no other
  container of this replication (load 2 to 6).
- `times.txt` of sequence 07 was missing in our copy and was filled with a constant rate. The pipeline does not use it.
- `build_gt_mesh_incremental.py` uses KITTI's calibration as a constant, so it is wrong for Mai City, whose calibration is the
  identity. The measurement above replaces it with the sequence's calibration, as `build_gt_mesh.py` does. The same script does
  nothing with its default `--n_scans -1`; give the number of scans.
- The warning `Found bad data` in each reconstruction appears in normal runs too. Its likely source are points without a normal
  (about 10 % of a Mai City scan have a zero normal).
- KITTI data are not in the image and not published. The scripts for Table III and Mai City need the authors' `evaluation.zip` and
  are not in the repository.

## Reviewer note (2026-12-31)

The KITTI errors of all 14 complete trajectories (Table II rows and the extra ICP runs) were computed again with a separately written
evaluator: same values to 0.001. The final map size (9,415,224 vertices, 18,557,137 triangles, 427 MB), the Table III counts and time
ratios and the Mai City precision were read in the raw logs, and `normals: false` in `p2p_icp.yml` and `gicp.yml` in the source.
`partial` is right: the main odometry number holds, limits B, D and one part of E do not.

## Test of this branch

2026-12-31, on the computer of the replication, CPU only, 3 cores.

- **New in this branch**: `docker/demo/mai_city.py`, which needs no registration. It reads the first 92 MB of the authors' archive and runs the
  unchanged `puma_pipeline.py` on the 100 scans of Mai City 01. Limits fixed before its first run: all poses, end position error at most 2 % of
  the distance, end rotation error at most 2 deg. First run: 0.41 % of 99 m and 0.36 deg, PASS, 4.6 minutes. The other scripts only got a blank
  line, and the comments of the Dockerfile were changed.
- **Final test, from a fresh clone of the branch**: the image builds. The Mai City demo gives 0.41 % and 0.36 deg again (PASS, 9.5 minutes with
  a slow download and other jobs on the computer; with `--network=host`, because name resolution inside containers failed on our computer that
  day). 40 scans of KITTI 07 give the same poses as the first 40 of the stored complete run (largest difference 4e-15); 40 scans have no score.
- **Not repeated**: the complete sequence 07 (more than 2 hours), because the code of `run_demo.sh` did not change. Its stored trajectory was
  evaluated again with the scripts of the fresh clone (0.803 % and 0.652 deg/100 m, PASS), and with another evaluator, written separately.
- All KITTI numbers of the tables above, the map sizes (427.9 and 320.1 MB) and the mean step times were computed again from the raw files.
- The local map of the crash at scan 338 was reconstructed again 12 times with `n_threads: -1` and 5 times with 1: no crash, 394117 vertices
  each time.
- `build_gt_mesh_incremental.py` unchanged on Mai City: the last pose is (0.0, -100, -0.8) m instead of (100, 0, 0), and the F-score is 0.8.
- **`docker/builder/Dockerfile`** fails today with the error of #20. It builds with three changes, tested in a separate copy: `[build-system]`
  with `pybind11` in `pyproject.toml` (from a comment in #20), `cython<3` in `3rdparty/embree.sh`, and `trimesh<4` in `requirements.txt` (trimesh 4
  uses `embreex` instead of `pyembree`). After `ldconfig`, the result gives the same trajectory as the prebuilt image on 36 scans of Mai City
  (largest difference 4e-15). The branch does not contain these changes.
