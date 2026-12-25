# syntax=docker/dockerfile:1
ARG BASE_VENV_BUILDER=quay.io/airshipit/venv_builder:2025.2-ubuntu_noble
ARG BASE_RUNTIME=quay.io/airshipit/base:2025.2-ubuntu_noble
FROM ${BASE_VENV_BUILDER} AS build

ENV PATH=/var/lib/openstack/bin:$PATH

ARG IRONIC_REPO=https://opendev.org/openstack/ironic
ARG IRONIC_REF=stable/2026.1
ARG EXTRA_PACKAGES=""
ARG EXTRA_PYTHON_PACKAGES=""

# System packages, installed in both the build and the runtime stage.
# Fork additions: genisoimage (config drive); isolinux, syslinux-common (ISO
# boot images).
COPY <<EOF /etc/image_info/packages.txt
ethtool
genisoimage
ipmitool
iproute2
ipxe
isolinux
lshw
qemu-utils
syslinux-common
tftpd-hpa
EOF

# Python packages installed into the venv in addition to the project.
# Fork additions: confluent-kafka (oslo.messaging kafka driver, Redpanda);
# cryptography (PyMySQL caching_sha2_password full auth on a server cache
# miss); psycopg2-binary (PostgreSQL).
COPY <<EOF /etc/image_info/python_packages.txt
confluent-kafka
cryptography
fluent-logger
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

# Changes carried until they merge upstream, one directory per release under
# ironic/patches/ironic/ (IRONIC_REF without "stable/"); a release without one
# is built unpatched:
#   2026.2/0001-keep-the-rescue-ramdisk-running-with-virtual-media.patch --
#     with redfish-virtual-media, a rescued node was powered off as soon as the
#     rescue ramdisk was ready, so nobody could log in
#     (https://review.opendev.org/c/openstack/ironic/+/1022069; runtime file
#     only, the tests stay in the change).
# A patch that stops applying fails the build on purpose: rebase it, or drop it
# once merged.
COPY ironic/patches/ironic/ /tmp/patches/ironic/
# Fork addition: hardware type "incus", which installs and erases Incus
# instances through sushy-tools. It has to be enabled in ironic.conf.
ARG IRONIC_INCUS_DRIVER_REPO=https://github.com/fivetime/ironic-incus-driver
ARG IRONIC_INCUS_DRIVER_REF=12b58712b79b9f125e55646d6767c6f4ef59e578
RUN sed -i '/^ironic===/d' /upper-constraints.txt \
    && git clone --filter=blob:none -b ${IRONIC_REF} ${IRONIC_REPO} /tmp/ironic \
    && release=${IRONIC_REF#stable/} \
    && for p in /tmp/patches/ironic/${release}/*.patch; do \
           [ -e "${p}" ] || continue; \
           echo "applying ironic/${release}/${p##*/}"; \
           git -C /tmp/ironic apply "${p}" || exit 1; \
           echo "ironic patch ${release}/${p##*/}" >> /etc/image_info/patches.txt; \
       done \
    && rm -rf /tmp/patches \
    && uv pip install \
         --build-constraint /upper-constraints.txt \
         -c /upper-constraints.txt \
         -r /etc/image_info/python_packages.txt \
         /tmp/ironic \
    && uv pip install --no-deps \
         "git+${IRONIC_INCUS_DRIVER_REPO}@${IRONIC_INCUS_DRIVER_REF}" \
    && git -C /tmp/ironic log --oneline -1 > /etc/image_info/project.txt \
    && rm -rf /tmp/ironic \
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

RUN find /var/lib/openstack \( -name "*.pyc" -o -name "__pycache__" \) -delete \
    && rm -rf /tmp/* /root/.cache /etc/machine-id

RUN groupadd -g 42424 ironic \
    && useradd -u 42424 -g 42424 -M -d /var/lib/ironic \
               -s /usr/sbin/nologin -c "ironic user" ironic \
    && mkdir -p /etc/ironic /var/log/ironic /var/lib/ironic /var/cache/ironic \
    && chown ironic:ironic \
         /etc/ironic /var/log/ironic /var/lib/ironic /var/cache/ironic
