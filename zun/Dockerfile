# syntax=docker/dockerfile:1
ARG BASE_VENV_BUILDER=quay.io/airshipit/venv_builder:2025.2-ubuntu_noble
ARG BASE_RUNTIME=quay.io/airshipit/base:2025.2-ubuntu_noble
ARG GOLANG_VERSION=1.26

# The CNI plugin binary the container runtime executes on the *host*
# (tools/zun-cni-shim in the fork). zun's own `zun-cni` console script cannot
# serve there: its shebang points at this image's Python, which the host does
# not have. The shim is static, forwards the call to zun-cni-daemon's /cni
# endpoint, and needs nothing on the host. The chart's cni-daemon DaemonSet
# copies it to the host's CNI bin dir.
FROM docker.io/library/golang:${GOLANG_VERSION}-alpine AS cni-shim
ARG ZUN_REPO=https://opendev.org/openstack/zun
ARG ZUN_REF=stable/2026.1
ADD https://api.github.com/repos/fivetime/openstack-zun/git/refs/heads/master /tmp/zun.ref
RUN apk add --no-cache git \
 && git clone --depth 1 -b ${ZUN_REF} ${ZUN_REPO} /src \
 && cd /src/tools/zun-cni-shim \
 && CGO_ENABLED=0 go test ./... \
 && CGO_ENABLED=0 go build -trimpath -ldflags "-s -w" -o /out/zun-cni . \
 && git -C /src log --oneline -1 > /out/zun-cni.txt
# The NRI plugin that puts --pids-limit, --shm-size, --ulimit, --tmpfs and
# --init into a container's specification (contrib/zun-nri in the fork), and
# the static init it hands to a container that asks for one. Both run on the
# host's side of the runtime, so both are static. The plugin runs beside
# zun-compute from this same image; the init is copied to the host, because
# the runtime binds it into containers from there.
RUN apk add --no-cache tini-static \
 && cd /src/contrib/zun-nri \
 && CGO_ENABLED=0 go test ./... \
 && CGO_ENABLED=0 go build -trimpath \
      -ldflags "-s -w -X main.version=$(git -C /src rev-parse --short HEAD)" \
      -o /out/zun-nri . \
 && cp /sbin/tini-static /out/zun-init

FROM ${BASE_VENV_BUILDER} AS build

ENV PATH=/var/lib/openstack/bin:$PATH

ARG ZUN_REPO=https://opendev.org/openstack/zun
ARG ZUN_REF=stable/2026.1
ARG EXTRA_PACKAGES=""
ARG EXTRA_PYTHON_PACKAGES=""

# System packages, installed in both the build and the runtime stage.
# iproute2, iptables and nftables: zun-cni-daemon sets up the capsules'
# storage links with them (zun.cni.binding.storage_link) -- without them
# no capsule with a share could start.
COPY <<EOF /etc/image_info/packages.txt
ceph-common
containerd
e2fsprogs
iproute2
iptables
nfs-common
nftables
openvswitch-switch
pciutils
EOF

# Python packages installed into the venv in addition to the project.
COPY <<EOF /etc/image_info/python_packages.txt
confluent-kafka
cryptography
psycopg2-binary
pymysql
python-memcached
uwsgi
EOF

# EXTRA_PACKAGES and EXTRA_PYTHON_PACKAGES are space-separated packages
# added to the lists above.
RUN for p in ${EXTRA_PACKAGES}; do echo "$p" >> /etc/image_info/packages.txt; done \
    && for p in ${EXTRA_PYTHON_PACKAGES}; do echo "$p" >> /etc/image_info/python_packages.txt; done

RUN if [ -s /etc/image_info/packages.txt ]; then \
        apt-get update \
        && DEBIAN_FRONTEND=noninteractive xargs apt-get install -y --no-install-recommends < /etc/image_info/packages.txt \
        && rm -rf /var/lib/apt/lists/*; \
    fi

# Same reason as horizon-kolla: a clone of a moving branch inside an
# unchanging RUN gets its layer reused and quietly builds yesterday's code.
ADD https://api.github.com/repos/fivetime/openstack-zun/git/refs/heads/master /tmp/zun.ref

RUN sed -i '/^zun===/d' /upper-constraints.txt \
    && git clone --filter=blob:none -b ${ZUN_REF} ${ZUN_REPO} /tmp/zun \
    && uv pip install \
         --build-constraint /upper-constraints.txt \
         -c /upper-constraints.txt \
         -r /etc/image_info/python_packages.txt \
         /tmp/zun \
    # fork master 的 CRI stub 由新工具链生成:api_pb2.py 要 protobuf runtime
    # >= gencode 7.35.1,api_pb2_grpc.py 要 grpcio>=1.83.0;upper-constraints
    # 钉的旧版会在驱动插件 import 时直接崩死(VersionError/RuntimeError),
    # 故这两个包脱离 constraints 单独升级
    && uv pip install 'protobuf>=7.35.1' 'grpcio>=1.83.0' \
    && git -C /tmp/zun log --oneline -1 > /etc/image_info/project.txt \
    && rm -rf /tmp/zun \
    && uv pip freeze > /etc/image_info/pip.txt

FROM ${BASE_RUNTIME} AS runtime

ENV PATH=/var/lib/openstack/bin:$PATH

COPY --from=build --link /var/lib/openstack /var/lib/openstack
COPY --from=build /etc/image_info /etc/image_info
COPY --from=build /upper-constraints.txt /
COPY --from=cni-shim /out/zun-cni /usr/local/libexec/zun/zun-cni
COPY --from=cni-shim /out/zun-cni.txt /etc/image_info/zun-cni.txt
COPY --from=cni-shim /out/zun-nri /usr/local/libexec/zun/zun-nri
COPY --from=cni-shim /out/zun-init /usr/local/libexec/zun/zun-init
# Fails the build if the shim does not run as-is (it must, on any host).
RUN CNI_COMMAND=VERSION /usr/local/libexec/zun/zun-cni </dev/null \
      | grep -q '"supportedVersions":\["0.3.1"\]' \
 && /usr/local/libexec/zun/zun-nri -version \
 && /usr/local/libexec/zun/zun-init --version

# Install the system packages listed in the build stage.
RUN if [ -s /etc/image_info/packages.txt ]; then \
        apt-get update \
        && DEBIAN_FRONTEND=noninteractive xargs apt-get install -y --no-install-recommends < /etc/image_info/packages.txt \
        && rm -rf /var/lib/apt/lists/*; \
    fi

RUN find /var/lib/openstack \( -name "*.pyc" -o -name "__pycache__" \) -delete \
    && rm -rf /tmp/* /root/.cache /etc/machine-id

RUN groupadd -g 42424 zun \
    && useradd -u 42424 -g 42424 -M -d /var/lib/zun \
               -s /usr/sbin/nologin -c "zun user" zun \
    && mkdir -p /etc/zun /var/log/zun /var/lib/zun /var/cache/zun \
    && chown zun:zun \
         /etc/zun /var/log/zun /var/lib/zun /var/cache/zun
