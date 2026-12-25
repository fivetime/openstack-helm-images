# syntax=docker/dockerfile:1
ARG BASE_VENV_BUILDER=quay.io/airshipit/venv_builder:2026.2-ubuntu_resolute
ARG BASE_RUNTIME=quay.io/airshipit/base:2026.2-ubuntu_resolute
FROM ${BASE_VENV_BUILDER} AS build

ENV PATH=/var/lib/openstack/bin:$PATH

# From our fork: stable/2026.2, and hosts that create a subnetpool of the
# same subnet at the same time no longer break the network for all of them.
ARG KURYR_LIBNETWORK_REPO=https://github.com/fivetime/kuryr-libnetwork
ARG KURYR_LIBNETWORK_REF=fivetime/2026.2
# kuryr-lib from our fork: binding scripts run with set -e so a failed
# ovs-vsctl fails the binding instead of silently leaving the port DOWN
ARG KURYR_LIB_REPO=https://github.com/fivetime/openstack-kuryr
ARG KURYR_LIB_REF=master
ARG EXTRA_PACKAGES=""
ARG EXTRA_PYTHON_PACKAGES=""

# System packages, installed in both the build and the runtime stage.
COPY <<EOF /etc/image_info/packages.txt
openvswitch-switch
EOF

# Python packages installed into the venv in addition to the project.
COPY <<EOF /etc/image_info/python_packages.txt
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

# Read again by every build: when a branch moves, the layers below are not
# taken from the cache.
ADD https://api.github.com/repos/fivetime/kuryr-libnetwork/git/refs/heads/fivetime/2026.2 /tmp/kuryr-libnetwork.ref
ADD https://api.github.com/repos/fivetime/openstack-kuryr/git/refs/heads/master /tmp/kuryr-lib.ref

RUN sed -i -e '/^kuryr-libnetwork===/d' -e '/^kuryr-lib===/d' /upper-constraints.txt \
    && git clone --filter=blob:none -b ${KURYR_LIBNETWORK_REF} ${KURYR_LIBNETWORK_REPO} /tmp/kuryr-libnetwork \
    && git clone --filter=blob:none -b ${KURYR_LIB_REF} ${KURYR_LIB_REPO} /tmp/kuryr-lib \
    && uv pip install \
         --build-constraint /upper-constraints.txt \
         -c /upper-constraints.txt \
         -r /etc/image_info/python_packages.txt \
         /tmp/kuryr-lib \
         /tmp/kuryr-libnetwork \
    && git -C /tmp/kuryr-libnetwork log --oneline -1 > /etc/image_info/project.txt \
    && git -C /tmp/kuryr-lib log --oneline -1 >> /etc/image_info/project.txt \
    && rm -rf /tmp/kuryr-libnetwork /tmp/kuryr-lib \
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

RUN groupadd -g 42424 kuryr \
    && useradd -u 42424 -g 42424 -M -d /var/lib/kuryr \
               -s /usr/sbin/nologin -c "kuryr user" kuryr \
    && mkdir -p /etc/kuryr /var/log/kuryr /var/lib/kuryr /var/cache/kuryr \
    && chown kuryr:kuryr \
         /etc/kuryr /var/log/kuryr /var/lib/kuryr /var/cache/kuryr
