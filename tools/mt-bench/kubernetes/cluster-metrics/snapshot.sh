#!/usr/bin/env bash
# Retain the cluster Prometheus TSDB (head included) as a tar, like execute.metrics_snapshot does for the lab Prometheus.
# usage: snapshot.sh KUBECONFIG CONTEXT OUT.tar
set -euo pipefail
kubeconfig=$1; context=$2; out=$3
test ! -e "$out"
pod=$(kubectl --kubeconfig "$kubeconfig" --context "$context" -n cluster-metrics get pod -l app.kubernetes.io/name=prometheus -o name | head -1)
kubectl --kubeconfig "$kubeconfig" --context "$context" -n cluster-metrics exec "$pod" -c prometheus -- sh -c \
  "set -e; n=\$(wget -qO- --post-data= 'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot?skip_head=false' | sed -n 's/.*\"name\":\"\\([^\"]*\\)\".*/\\1/p'); test -n \"\$n\"; cd /prometheus/snapshots/\$n; tar -cf - ." > "$out"
