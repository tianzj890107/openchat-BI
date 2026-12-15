#!/bin/sh
# Build and push the dependency base image used by Dockerfile.
set -eu
cd "$(dirname "$0")/.."
TAG="deps-$(shasum -a 256 requirements-docker.lock | cut -c1-12)"
IMAGE="${1:-swr.cn-east-3.myhuaweicloud.com/release/eimosp-ontology-agentic-analytics-deps:${TAG}}"
echo "lock tag: ${TAG}"
echo "image:    ${IMAGE}"
EXTRA_ARGS=""
if [ -n "${PIP_INDEX_URL:-}" ]; then
  EXTRA_ARGS="--build-arg PIP_INDEX_URL=${PIP_INDEX_URL}"
fi
docker buildx build --platform linux/amd64 -f Dockerfile.deps \
  ${EXTRA_ARGS} -t "${IMAGE}" --push .
echo "pushed ${IMAGE}"
