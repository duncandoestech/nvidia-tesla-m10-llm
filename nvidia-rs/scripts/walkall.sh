#!/bin/bash
for d in 03 04 05 06; do python3 /data/nvdriver-m10/bar1cmp.py $d > /data/nvdriver-m10/bar1cmp-$d.txt 2>&1; done
