# syntax=docker/dockerfile:1
ARG BASE_VENV_BUILDER=quay.io/airshipit/venv_builder:2025.2-ubuntu_noble
ARG BASE_RUNTIME=quay.io/airshipit/base:2025.2-ubuntu_noble
FROM ${BASE_VENV_BUILDER} AS build

ENV PATH=/var/lib/openstack/bin:$PATH

ARG TROVE_REPO=https://opendev.org/openstack/trove
ARG TROVE_REF=stable/2026.1
ARG EXTRA_PACKAGES=""
ARG EXTRA_PYTHON_PACKAGES=""

# System packages, installed in both the build and the runtime stage.
COPY <<EOF /etc/image_info/packages.txt
apache2
curl
libapache2-mod-wsgi-py3
mysql-client
postgresql-client
EOF

# Python packages installed into the venv in addition to the project.
# Fork additions: confluent-kafka (oslo.messaging kafka driver, Redpanda);
# cryptography (PyMySQL caching_sha2_password full auth on a server cache
# miss); etcd3gw (tooz etcd3 driver); psycopg2-binary (PostgreSQL).
COPY <<EOF /etc/image_info/python_packages.txt
confluent-kafka
cryptography
etcd3gw
psycopg2-binary
pymysql
python-memcached
python-swiftclient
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

# A clone of a moving branch inside an unchanging RUN gets its layer reused
# and quietly builds yesterday's code. The 2026.1 cell builds from the
# fivetime fork branch below; when it moves, this ref file changes and the
# clone layer rebuilds.
ADD https://api.github.com/repos/fivetime/openstack-trove/git/refs/heads/master /tmp/trove.ref

RUN sed -i '/^trove===/d' /upper-constraints.txt \
    && git clone --filter=blob:none -b ${TROVE_REF} ${TROVE_REPO} /tmp/trove \
    && uv pip install \
         --build-constraint /upper-constraints.txt \
         -c /upper-constraints.txt \
         -r /etc/image_info/python_packages.txt \
         /tmp/trove \
    && git -C /tmp/trove log --oneline -1 > /etc/image_info/project.txt \
    && rm -rf /tmp/trove \
    && uv pip freeze > /etc/image_info/pip.txt

# etcd3gw and tooz: a client that logs in to etcd as a user. No release of
# either has it yet (opendev review 1013860 for etcd3gw, bug 1837488 for
# tooz). The forks add it, with the password read from a file, and keep
# working with the credentials set while authentication is still disabled
# on etcd. The tooz backend URL then takes
# etcd3+https://USER@HOST:2379?password_file=/path. Only the cells that set
# the refs install them; the refs are commits, so the layer needs no
# cache-bust. TOOZ_AUTH_REF must be a backport onto the tooz release of the cell.
ARG ETCD3GW_AUTH_REPO=https://github.com/fivetime/openstack-etcd3gw
ARG ETCD3GW_AUTH_REF=
ARG TOOZ_AUTH_REPO=https://github.com/fivetime/openstack-tooz
ARG TOOZ_AUTH_REF=
RUN if [ -n "${ETCD3GW_AUTH_REF}" ]; then \
        sed -i '/^etcd3gw===/d' /upper-constraints.txt \
        && uv pip install --no-deps "etcd3gw @ git+${ETCD3GW_AUTH_REPO}@${ETCD3GW_AUTH_REF}" \
        && echo "${ETCD3GW_AUTH_REPO}@${ETCD3GW_AUTH_REF}" > /etc/image_info/etcd3gw.txt \
        && python -c "import etcd3gw; etcd3gw.client(username='u', password_file='/nonexistent')"; \
    fi \
    && if [ -n "${TOOZ_AUTH_REF}" ]; then \
        sed -i '/^tooz===/d' /upper-constraints.txt \
        && uv pip install --no-deps "tooz @ git+${TOOZ_AUTH_REPO}@${TOOZ_AUTH_REF}" \
        && echo "${TOOZ_AUTH_REPO}@${TOOZ_AUTH_REF}" > /etc/image_info/tooz.txt \
        && python -c "import inspect, tooz.drivers.etcd3gw as d; assert 'password_file' in inspect.getsource(d)"; \
    fi \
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

RUN groupadd -g 42424 trove \
    && useradd -u 42424 -g 42424 -M -d /var/lib/trove \
               -s /usr/sbin/nologin -c "trove user" trove \
    && mkdir -p /etc/trove /var/log/trove /var/lib/trove /var/cache/trove \
    && chown trove:trove \
         /etc/trove /var/log/trove /var/lib/trove /var/cache/trove
