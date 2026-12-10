#!/bin/sh
# Build and push the dependency base image used by Dockerfile.
set -eu
cd "$(dirname "$0")/.."
TAG="deps-$(shasum -a 256 requirements-docker.lock | cut -c1-12)"
IMAGE="${1:-swr.cn-east-3.myhuaweicloud.com/release/eimosp-ontology-agentic-analytics-deps:${TAG}}"
echo "lock tag: ${TAG}"
echo "image:    ${IMAGE}"
docker buildx build --platform linux/amd64 -f Dockerfile.deps -t "${IMAGE}" --push .
echo "pushed ${IMAGE}"
