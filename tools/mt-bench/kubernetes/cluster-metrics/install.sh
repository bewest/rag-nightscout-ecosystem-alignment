#!/usr/bin/env bash
# Install the cluster metrics stack (kube-prometheus-stack, pinned) into namespace cluster-metrics of one owned cluster.
# usage: install.sh KUBECONFIG CONTEXT          (never a shared or prepaid cluster without its owner's word)
# Then: snapshot.sh KUBECONFIG CONTEXT OUT.tar  after a run, for case_observer's local, network-less Prometheus.
set -euo pipefail
kubeconfig=$1; context=$2
here=$(cd "$(dirname "$0")" && pwd)
CHART_VERSION=93.3.0   # prometheus-community/kube-prometheus-stack, released 2026-11-13
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts >/dev/null 2>&1 || true
helm repo update prometheus-community >/dev/null
helm --kubeconfig "$kubeconfig" --kube-context "$context" upgrade --install cluster-metrics \
  prometheus-community/kube-prometheus-stack --version "$CHART_VERSION" --namespace cluster-metrics --create-namespace \
  -f "$here/values.yaml" --set prometheus.prometheusSpec.enableAdminAPI=true --wait --timeout 10m
kubectl --kubeconfig "$kubeconfig" --context "$context" -n cluster-metrics wait --for=condition=Ready pod -l app.kubernetes.io/name=prometheus --timeout=300s
