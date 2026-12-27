#!/bin/bash
# usage: run.sh BUILD_DIR PROGRAM ARGS...   runs a llama.cpp program on dies 0+1 under nvdriver (DIES=0,1)
B=$1; shift; P=$1; shift; L=$HOME/opt/cudalibs
# one job per die: wait for the lock of every die used (max 15 min)
LK=(); for d in $(echo ${DIES:-0,1} | tr , " "); do LK+=(flock -w 900 /tmp/m10-die-$d.lock); done
exec "${LK[@]}" sudo -n --preserve-env=M10_HC_ROWS,CUDA_LAUNCH_BLOCKING,M10_SPLIT_HEADS,M10_SPLIT_EXPERTS,M10_AR_STAT,M10_POOL_LEG,M10_AR4_SCATTER,M10_AR_SKIP,M10_P2P,M10_SPARSE,M10_MMQ_MOE,M10_SMALLK,LLAMA_SHARE_COMPUTE_BUFFERS,LLAMA_GRAPH_RESULT_DEBUG,M10_WIDE_ROWS,M10_PROF,M10_AR,M10_GRAPHS,M10_FUSION,CUDA_SCALE_LAUNCH_QUEUES,LLAMA_GRAPH_REUSE_DISABLE,GGML_CUDA_ALLREDUCE,GGML_CUDA_AR_BF16_THRESHOLD,GGML_CUDA_P2P,GGML_CUDA_AR_COPY_THRESHOLD env CUDA_VISIBLE_DEVICES=${DIES:-0,1} CUDA_DEVICE_ORDER=PCI_BUS_ID LD_LIBRARY_PATH=$B/bin:$L /opt/nvdriver/tools/host/nvrs-ns.sh $B/bin/$P "$@"
