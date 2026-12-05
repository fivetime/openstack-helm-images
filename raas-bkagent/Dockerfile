# syntax=docker/dockerfile:1
# raas-bkagent: the agent baked into RaaS runner images (openstack-runner-images,
# install-raas-buildkit.sh). This image only distributes the binary; packer
# extracts /usr/bin/raas-bkagent from it, pulled through Harbor's cache-ghcr
# proxy. Same source as the raas image, a different entry point.

# Must be >= the go directive in openstack-raas go.mod (see raas/Dockerfile).
ARG GOLANG_VERSION=1.26

FROM docker.io/library/golang:${GOLANG_VERSION}-alpine AS build

ARG RAAS_REPO=https://github.com/fivetime/openstack-raas.git
# Pinned to a commit for the same reasons as raas/Dockerfile; the
# PINNED_BUILD_ARGS validator keeps it equal to build-local.d/raas-bkagent.yaml.
ARG RAAS_REF=742a0e5679a6741c58b964b68c2055c307807c9a

RUN --mount=type=secret,id=src_repo_token \
    apk add --no-cache git \
 && if [ -s /run/secrets/src_repo_token ]; then \
        token="$(cat /run/secrets/src_repo_token)"; \
        git config --global \
          url."https://x-access-token:${token}@github.com/".insteadOf \
          "https://github.com/"; \
    fi \
 && git init /src \
 && git -C /src remote add origin "${RAAS_REPO}" \
 && git -C /src fetch --depth=1 --filter=blob:none origin "${RAAS_REF}" \
 && git -C /src checkout --detach FETCH_HEAD \
 && rm -f /root/.gitconfig

WORKDIR /src
# Version is the 7-character commit, the form the runner images record in the
# Glance property raas_agent and the orchestrator logs as agent_version.
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    v="$(printf %.7s "${RAAS_REF}")" \
 && CGO_ENABLED=0 GOOS=linux go build -trimpath \
      -ldflags "-s -w -X main.version=${v}" \
      -o /out/raas-bkagent ./cmd/raas-bkagent \
 && [ "$(/out/raas-bkagent -version)" = "${v}" ]

# Same layout as openstack-raas Dockerfile.agent: scratch, binary at
# /usr/bin/raas-bkagent, ENTRYPOINT so "docker create" accepts the image and
# "docker run --rm <image> -version" reports the build.
FROM scratch
COPY --from=build /out/raas-bkagent /usr/bin/raas-bkagent
ENTRYPOINT ["/usr/bin/raas-bkagent"]
