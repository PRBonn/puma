#!/bin/bash
# PUMA on one KITTI odometry sequence, with the upstream apps and configs.
#
#   run_demo.sh <sequence> [number of scans, default: all]
#
# VARIANTS (environment) chooses the rows of Table II:
#   rc                       frame-to-mesh, ray casting (the paper's method)
#   nn                       frame-to-mesh, vertex sampling
#   f2f_p2p f2f_p2l f2f_gicp frame-to-frame ICP
#   map_p2p map_p2l map_gicp frame-to-map ICP (last 30 scans)
#   gtmap                    mesh from ground-truth poses, map size (Fig. 4)
#
# N_THREADS (environment, default 1) is the thread count of the Poisson
# reconstruction. config/puma.yml has -1 (all cores), but the multi-threaded
# reconstruction of Open3D 0.15.2 sometimes ends with a segmentation fault;
# the authors advise one thread in issue #21. Use N_THREADS=-1 for upstream's.
set -euo pipefail

N_THREADS=${N_THREADS:-1}

SEQ=${1:-07}
N=${2:--1}
VARIANTS=${VARIANTS:-rc}
APPS=/opt/puma/apps
DEMO=/opt/puma/demo
PLY=$OUT_DIR/kitti-odometry/ply
RAW=$DATASETS

mkdir -p "$OUT_DIR/results" "$OUT_DIR/times"
cd "$OUT_DIR"

COUNT=$(find -L "$RAW/sequences/$SEQ/velodyne" -name '*.bin' | wc -l)
if [ ! -f "$PLY/sequences/$SEQ/done" ]; then
    python3 "$APPS/data_conversion/bin2ply.py" -d "$RAW" -o "$PLY" -s "$SEQ"
    cp "$RAW/sequences/$SEQ/"{calib,times}.txt "$PLY/sequences/$SEQ/"
    mkdir -p "$PLY/poses"
    cp "$RAW/poses/$SEQ.txt" "$PLY/poses/"
    touch "$PLY/sequences/$SEQ/done"
fi
[ "$N" = -1 ] && N=$COUNT

puma_config() { # variant, strategy: copy of config/puma.yml in the output folder
    sed -e "s/^strategy: .*/strategy: $2/" \
        -e "s/^n_threads: .*/n_threads: $N_THREADS/" \
        "$APPS/config/puma.yml" > "puma_${SEQ}_$1.yml"
    echo "puma_${SEQ}_$1.yml"
}

run() { # name, script, options...
    local name=$1 script=$2
    shift 2
    echo "[demo] $name: sequence $SEQ, $N scans, load $(cut -d' ' -f1-3 /proc/loadavg)"
    local start=$SECONDS
    python3 "$DEMO/run_timed.py" "times/${SEQ}_$name.csv" \
        "$APPS/pipelines/$script" -d "$PLY" -s "$SEQ" -n "$N" "$@"
    echo "[demo] $name took $((SECONDS - start)) s, load $(cut -d' ' -f1-3 /proc/loadavg)"
}

config() { # p2p, p2l or gicp
    if [ "$1" = gicp ]; then echo "$APPS/config/gicp.yml"
    else echo "$APPS/config/$1_icp.yml"; fi
}

score() { # name, poses
    python3 "$DEMO/eval_kitti.py" "$PLY/poses/$SEQ.txt" "$2" "$SEQ $1" \
        | tee "results/${SEQ}_$1.eval"
}

for v in $VARIANTS; do
    base=results/kitti-odometry_${SEQ}
    case $v in
    rc) run rc slam/puma_pipeline.py -c "$(puma_config rc raycasting)"
        score rc "${base}_depth_10_cropped_p2l_raycasting.txt" ;;
    nn) run nn slam/puma_pipeline.py -c "$(puma_config nn sample)"
        score nn "${base}_depth_10_cropped_p2l_sample.txt" ;;
    f2f_*) m=${v#f2f_}
        run "$v" odometry/icp_frame_2_frame.py -c "$(config "$m")"
        score "$v" "$(ls results/*_"${SEQ}_${m}"_frame2frame_icp.txt)" ;;
    map_*) m=${v#map_}
        run "$v" odometry/icp_frame_2_map.py -c "$(config "$m")"
        score "$v" "$(ls results/*_"${SEQ}"_frame2map_icp_*"${m}".txt)" ;;
    gtmap) run gtmap mapping/build_gt_mesh_incremental.py -c "$(puma_config gtmap raycasting)"
        tail -1 "$(ls results/*_"${SEQ}"_*_gt.csv)" ;;
    *) echo "unknown variant $v"; exit 2 ;;
    esac
done
python3 "$DEMO/check.py" "$SEQ" "$N" "$COUNT"
