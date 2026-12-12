# syntax=docker/dockerfile:1
ARG BASE_VENV_BUILDER=quay.io/airshipit/venv_builder:2025.2-ubuntu_noble
ARG BASE_RUNTIME=quay.io/airshipit/base:2025.2-ubuntu_noble
FROM ${BASE_VENV_BUILDER} AS build

ENV PATH=/var/lib/openstack/bin:$PATH

ARG MAGNUM_REPO=https://opendev.org/openstack/magnum
ARG MAGNUM_REF=stable/2026.1
# Cluster API driver for Magnum (vexxhost). Published as cp38-abi3 manylinux
# wheels with the Rust extension precompiled, so no cargo toolchain needed.
# Built from the fork, not PyPI: magnum-cluster-api compiles its Helm charts into
# the Rust extension with include_dir!, so the CSI controller-plugin DNS fix only
# takes effect if the wheel itself is rebuilt -- patching the chart files that land
# in site-packages does nothing at all. That is why the Rust toolchain is here.
# The tag is cut at the 0.38.2 release commit plus that chart fix and two
# additions:
#   - the RuntimeClass addon: the driver creates a RuntimeClass for every handler
#     the node image ships, so a tenant can name one in their own YAML. Without
#     it the handlers are installed on the node and unusable -- RuntimeClass is a
#     cluster-scoped object and the image cannot ship one.
#   - the Manila StorageClass gate: it used to publish a StorageClass only when
#     the cluster carried a manila_csi_share_network_id label, so on this
#     DHSS=False cloud the Manila CSI plugin was installed, running and unusable
#     -- no StorageClass, so no RWX, while every component reported healthy. Now
#     it gates on driver_handles_share_servers instead.
# The StorageClass half only became safe to ship once Manila actually served NFS,
# which needed ceph/ceph#69250 (see Rook-Ceph-Deploy.md 6.9). Before that it would
# have published a StorageClass whose PVCs could never bind.
# fivetime.16 runs under Magnum 2026.2, which dropped eventlet and novaclient:
# the Rust calls only go through eventlet.tpool when eventlet is patched in (a
# tpool call from a native thread never returns), and novaclient is optional.
# fivetime.17 merges upstream 0.39.0 and later: upstream took that 2026.2 fix in
# its reworked form (nova through openstacksdk on every release), empty
# failureDomain values are now really removed, pkg_resources is gone, and new
# opt-in labels arrived (kubelet serving certificate verification, cinder CSI
# topology and volume binding mode). The fork's additions are unchanged.
# fivetime.18 makes auto_scaling_enabled work without cluster-wide permissions,
# reports a resize complete only when the nodes are there, and puts cluster and
# node group into the Nova metadata of every server (label server_metadata).
# fivetime.20 can host the control plane with Kamaji (label
# control_plane_provider=kamaji, off until [kamaji] enabled is set).
ARG MAGNUM_CLUSTER_API_REPO=https://github.com/fivetime/magnum-cluster-api.git
# Must be a tag, not a branch: build.rs feeds git describe into VERGEN_GIT_DESCRIBE,
# which names the ClusterClass and is asserted non-empty at compile time. A shallow
# branch clone carries no tags and the build fails there.
ARG MAGNUM_CLUSTER_API_REF=v0.39.0-fivetime.20
ARG EXTRA_PACKAGES=""
ARG EXTRA_PYTHON_PACKAGES=""

# Python packages installed into the venv in addition to the project.
# Fork additions: confluent-kafka (oslo.messaging kafka driver, Redpanda);
# cryptography (PyMySQL caching_sha2_password full auth on a server cache
# miss); psycopg2-binary (PostgreSQL).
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

RUN sed -i '/^magnum===/d;/^magnum-cluster-api===/d' /upper-constraints.txt \
    && git clone --filter=blob:none -b ${MAGNUM_REF} ${MAGNUM_REPO} /tmp/magnum \
    && git clone --depth 1 -b ${MAGNUM_CLUSTER_API_REF} ${MAGNUM_CLUSTER_API_REPO} /tmp/mcapi \
    && uv pip install \
         --build-constraint /upper-constraints.txt \
         -c /upper-constraints.txt \
         -r /etc/image_info/python_packages.txt \
         /tmp/magnum \
         /tmp/mcapi \
         'setuptools<81' \
    && git -C /tmp/magnum log --oneline -1 > /etc/image_info/project.txt \
    && git -C /tmp/mcapi log --oneline -1 >> /etc/image_info/project.txt \
    && python3 -c "import magnum_cluster_api, pathlib, sys; \
p = pathlib.Path(magnum_cluster_api.__file__).parent / 'charts' / 'openstack-cinder-csi' / 'templates' / 'controllerplugin-deployment.yaml'; \
sys.exit(0 if 'dnsPolicy' in p.read_text() else 'chart fix missing from the built wheel')" \
    && rm -rf /tmp/magnum /tmp/mcapi \
    && uv pip freeze > /etc/image_info/pip.txt

FROM ${BASE_RUNTIME} AS runtime

ENV PATH=/var/lib/openstack/bin:$PATH

COPY --from=build --link /var/lib/openstack /var/lib/openstack
COPY --from=build /etc/image_info /etc/image_info
COPY --from=build /upper-constraints.txt /

# Install the system packages listed in the build stage.
RUN if [ -s /etc/image_info/packages.txt ]; then \
        apt-get update \
        && DEBIAN_FRONTEND=noninteractive xargs apt-get install -y --no-install-recommends < /etc/image_info/packages.txt \
        && rm -rf /var/lib/apt/lists/*; \
    fi

# magnum-cluster-api shells out to `helm` to install its in-cluster addon
# charts (cilium, CCM, cinder/manila CSI, autoscaler), so the binary has to
# be in the runtime image -- upstream's own image does the same.
# NOTE: ARG scope is per-stage; a redeclaration without a default resolves to
# the empty string, which silently turns the download URL into a 404.
ARG HELM_VERSION=v3.19.4
ARG TARGETARCH
RUN curl -fsSL "https://get.helm.sh/helm-${HELM_VERSION}-linux-${TARGETARCH}.tar.gz" \
        -o /tmp/helm.tgz \
    && tar -xzf /tmp/helm.tgz -C /tmp \
    && install -o root -g root -m 0755 "/tmp/linux-${TARGETARCH}/helm" /usr/local/bin/helm \
    && rm -rf /tmp/helm.tgz "/tmp/linux-${TARGETARCH}" \
    && helm version --short >> /etc/image_info/project.txt

RUN find /var/lib/openstack \( -name "*.pyc" -o -name "__pycache__" \) -delete \
    && rm -rf /tmp/* /root/.cache /etc/machine-id

RUN groupadd -g 42424 magnum \
    && useradd -u 42424 -g 42424 -M -d /var/lib/magnum \
               -s /usr/sbin/nologin -c "magnum user" magnum \
    && mkdir -p /etc/magnum /var/log/magnum /var/lib/magnum /var/cache/magnum \
    && chown magnum:magnum \
         /etc/magnum /var/log/magnum /var/lib/magnum /var/cache/magnum
