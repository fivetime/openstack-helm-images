# syntax=docker/dockerfile:1
ARG BASE_VENV_BUILDER=quay.io/airshipit/venv_builder:2025.2-ubuntu_noble
ARG BASE_RUNTIME=quay.io/airshipit/base:2025.2-ubuntu_noble
FROM ${BASE_VENV_BUILDER} AS build

ENV PATH=/var/lib/openstack/bin:$PATH

ARG DESIGNATE_REPO=https://opendev.org/openstack/designate
ARG DESIGNATE_REF=stable/2026.1
ARG EXTRA_PACKAGES=""
ARG EXTRA_PYTHON_PACKAGES=""

# System packages, installed in both the build and the runtime stage.
COPY <<EOF /etc/image_info/packages.txt
bind9-utils
EOF

# Python packages installed into the venv in addition to the project.
# Fork additions: confluent-kafka (oslo.messaging kafka driver, Redpanda);
# cryptography (PyMySQL caching_sha2_password full auth on a server cache
# miss); etcd3gw (tooz etcd3 driver, the producers share the zones through
# it); psycopg2-binary (PostgreSQL).
COPY <<EOF /etc/image_info/python_packages.txt
confluent-kafka
cryptography
etcd3gw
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

RUN sed -i '/^designate===/d' /upper-constraints.txt \
    # checkout, not clone -b: DESIGNATE_REF may be a commit
    && git clone --filter=blob:none ${DESIGNATE_REPO} /tmp/designate \
    && git -C /tmp/designate checkout -q ${DESIGNATE_REF} \
    && uv pip install \
         --build-constraint /upper-constraints.txt \
         -c /upper-constraints.txt \
         -r /etc/image_info/python_packages.txt \
         /tmp/designate \
    && git -C /tmp/designate log --oneline -1 > /etc/image_info/project.txt \
    && rm -rf /tmp/designate \
    && uv pip freeze > /etc/image_info/pip.txt

# cotyledon: Python 3.14 made 'forkserver' the default multiprocessing start
# method on Linux and cotyledon 2.2.0 follows the default, so its workers no
# longer inherit the logging set up in the master (INFO lost, errors printed
# as the bare message). The fork keeps forking (sileht/cotyledon#94). Only the
# cells that set COTYLEDON_REF install it -- the 2026.2 ones, the first on
# Python 3.14. The ref is a commit, so the layer needs no cache-bust.
ARG COTYLEDON_REPO=https://github.com/fivetime/cotyledon
ARG COTYLEDON_REF=
RUN if [ -n "${COTYLEDON_REF}" ]; then \
        sed -i '/^cotyledon===/d' /upper-constraints.txt \
        && uv pip install --no-deps "cotyledon @ git+${COTYLEDON_REPO}@${COTYLEDON_REF}" \
        && echo "${COTYLEDON_REPO}@${COTYLEDON_REF}" > /etc/image_info/cotyledon.txt \
        && uv pip freeze > /etc/image_info/pip.txt; \
    fi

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

# oslo.messaging: replaces the one of venv_builder in this image alone. Its
# branch adds a bound to the backlog of notification listeners (opendev
# review 999240, not for RPC servers): designate-sink reads a topic of Kafka
# from its start when its group is new, faster than it works, and took 6 GB.
# Only the cells that set the ref (a commit) install it. *_GIT and not *_REPO,
# as below. The version is named as venv_builder does.
ARG OSLO_MESSAGING_GIT=https://github.com/fivetime/oslo.messaging
ARG DESIGNATE_OSLO_MESSAGING_REF=
RUN if [ -n "${DESIGNATE_OSLO_MESSAGING_REF}" ]; then \
        git clone --filter=blob:none ${OSLO_MESSAGING_GIT} /tmp/oslo.messaging \
        && git -C /tmp/oslo.messaging checkout -q ${DESIGNATE_OSLO_MESSAGING_REF} \
        && version="$(git -C /tmp/oslo.messaging describe --tags --abbrev=0)+g$(git -C /tmp/oslo.messaging rev-parse --short=8 HEAD)" \
        && sed -i "s|^oslo.messaging===.*|oslo.messaging===${version}|" /upper-constraints.txt \
        && PBR_VERSION="${version}" uv pip install --no-deps /tmp/oslo.messaging \
        && rm -rf /tmp/oslo.messaging \
        && echo "${OSLO_MESSAGING_GIT}@${DESIGNATE_OSLO_MESSAGING_REF}" > /etc/image_info/oslo.messaging.txt \
        && python -c "from oslo_messaging.notify import listener; from oslo_messaging.rpc import server; \
assert listener.NotificationServer._bound_backlog and not server.RPCServer._bound_backlog" \
        && uv pip freeze > /etc/image_info/pip.txt; \
    fi

# parallax-designate: the backend that writes the zones of a private pool to
# Parallax. Needs the fivetime fork of Designate; it does nothing until a pool
# in pools.yaml has a target of type parallax. Private repository, so CI
# supplies src_repo_token; only the cells that set the ref (a commit) install
# it. *_GIT and not *_REPO for check_driver_packages.py.
ARG PARALLAX_DESIGNATE_GIT=https://github.com/fivetime/parallax-designate
ARG PARALLAX_DESIGNATE_REF=
RUN --mount=type=secret,id=src_repo_token \
    if [ -n "${PARALLAX_DESIGNATE_REF}" ]; then \
        if [ -s /run/secrets/src_repo_token ]; then \
            TOK="$(cat /run/secrets/src_repo_token)"; \
            git config --global \
              url."https://x-access-token:${TOK}@github.com/".insteadOf "https://github.com/"; \
        fi \
        && uv pip install --no-deps "parallax-designate @ git+${PARALLAX_DESIGNATE_GIT}@${PARALLAX_DESIGNATE_REF}" \
        && rm -f /root/.gitconfig \
        && echo "${PARALLAX_DESIGNATE_GIT}@${PARALLAX_DESIGNATE_REF}" > /etc/image_info/parallax-designate.txt \
        # guards: Designate finds the driver, and is the fork it needs
        && python -c "from stevedore import driver; \
b = driver.DriverManager('designate.backend', 'parallax').driver; assert b.tells_serial; \
import designate.conf; designate.conf.CONF['service:central'].private_pool_ids" \
        && uv pip freeze > /etc/image_info/pip.txt; \
    fi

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

RUN groupadd -g 42424 designate \
    && useradd -u 42424 -g 42424 -M -d /var/lib/designate \
               -s /usr/sbin/nologin -c "designate user" designate \
    && mkdir -p /etc/designate /var/log/designate /var/lib/designate /var/cache/designate \
    && chown designate:designate \
         /etc/designate /var/log/designate /var/lib/designate /var/cache/designate
