# syntax=docker/dockerfile:1
ARG BASE_VENV_BUILDER=quay.io/airshipit/venv_builder:2025.2-ubuntu_noble
ARG BASE_RUNTIME=quay.io/airshipit/base:2025.2-ubuntu_noble
FROM ${BASE_VENV_BUILDER} AS build

ENV PATH=/var/lib/openstack/bin:$PATH

# Upstream. Every cell builds opendev ceilometer and passes only
# CEILOMETER_REF; the 2026.1 cell passes master (see zuul.d/ceilometer.yaml
# for why). The fivetime fork this used to default to carried one fix, the
# ``provider`` metadata on volume.provider.pool.* samples, which upstream
# merged as f067b91d; once the fork's tree matched opendev master it was
# dropped from the build.
#
# The default has to be upstream regardless: the release cells pass only
# CEILOMETER_REF, and a fork default sent them to fork branches that do not
# exist, so both the ADD below and the clone failed on them.
ARG CEILOMETER_REPO=https://opendev.org/openstack/ceilometer
ARG CEILOMETER_REF=master
# python-gnocchiclient fork: percent-encodes resource ids in URL paths.
# Cinder pool names are "<host>@<backend>#<pool>"; upstream 7.2.0 puts the
# raw id in the path, '#' becomes a URL fragment and every resource
# update/show/delete on a pool lands on a nonexistent resource (404).
ARG GNOCCHICLIENT_REPO=https://github.com/fivetime/python-gnocchiclient
ARG GNOCCHICLIENT_REF=master
ARG EXTRA_PACKAGES=""
ARG EXTRA_PYTHON_PACKAGES=""

# System packages, installed in both the build and the runtime stage.
# Fork additions: libvirt0 (compute agent libvirt inspector).
COPY <<EOF /etc/image_info/packages.txt
apache2
libapache2-mod-wsgi-py3
libvirt0
EOF

# Python packages installed into the venv in addition to the project.
# Fork additions: confluent-kafka (oslo.messaging kafka driver, Redpanda);
# etcd3gw (tooz etcd3 driver); libvirt-python (compute agent libvirt
# inspector).
COPY <<EOF /etc/image_info/python_packages.txt
confluent-kafka
etcd3gw
fluent-logger
libvirt-python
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

# Cache-bust: the RUN below is keyed on its text, so a rebuild against the same
# branch name would silently reuse the layer with stale code. The branch head
# JSON changes on every push and forces the clone to re-run.
#
# The URL has to follow CEILOMETER_REPO, not just CEILOMETER_REF: the default
# is opendev's Gitea API for the branch being built, so a cell that builds
# from somewhere else must pass its own (GitHub's ref API for a GitHub repo).
# Both return only the branch head, so the file is byte-identical until the
# branch moves.
ARG CEILOMETER_REF_URL=https://opendev.org/api/v1/repos/openstack/ceilometer/branches/${CEILOMETER_REF}
ADD ${CEILOMETER_REF_URL} /tmp/ceilometer.ref
ADD https://api.github.com/repos/fivetime/python-gnocchiclient/git/refs/heads/${GNOCCHICLIENT_REF} /tmp/gnocchiclient.ref

# awscurl: ceilometer wants >=0.40 from 2026.2 on, for the tls_min/tls_max
# arguments make_request() grew in 0.40 and rgw_client.py now passes. The
# 2026.1 upper-constraints still pin ===0.36, so resolving master against
# them fails outright. Raise the pin rather than drop it, and raise it to
# the version upstream itself pins: both the 2026.2 and the master
# constraints are already on awscurl===0.44, and its make_request() keeps
# every positional argument 0.36 had, so the release cells are unaffected
# (2025.2 does not depend on awscurl at all, and 2026.2 is on 0.44 already,
# which makes this a no-op for both).
#
# CONSTRAINT_OVERRIDES is a comma-separated list of name===version pins that
# replace the ones in the release's constraints. A name the constraints do not
# carry fails the build, so a typo cannot leave the old version in place.
ARG CONSTRAINT_OVERRIDES=""
RUN sed -i '/^ceilometer===/d;s|^awscurl===.*|awscurl===0.44|' /upper-constraints.txt \
    && for c in $(echo "${CONSTRAINT_OVERRIDES}" | tr , " "); do \
         grep -q "^${c%%===*}===" /upper-constraints.txt || exit 1; \
         sed -i "s|^${c%%===*}===.*|${c}|" /upper-constraints.txt; \
       done \
    && git clone --filter=blob:none -b ${CEILOMETER_REF} ${CEILOMETER_REPO} /tmp/ceilometer \
    && uv pip install \
         --build-constraint /upper-constraints.txt \
         -c /upper-constraints.txt \
         -r /etc/image_info/python_packages.txt \
         /tmp/ceilometer \
    && git -C /tmp/ceilometer log --oneline -1 > /etc/image_info/project.txt \
    && rm -rf /tmp/ceilometer \
    && sed -i '/^gnocchiclient===/d' /upper-constraints.txt \
    && git clone --filter=blob:none -b ${GNOCCHICLIENT_REF} ${GNOCCHICLIENT_REPO} /tmp/gnocchiclient \
    && uv pip install --no-deps -c /upper-constraints.txt /tmp/gnocchiclient \
    && git -C /tmp/gnocchiclient log --oneline -1 > /etc/image_info/gnocchiclient.txt \
    && rm -rf /tmp/gnocchiclient \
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

# oslo.messaging: replaces the one of venv_builder in this image alone. Its
# Kafka driver delivers the notifications it has fetched when it cannot commit
# their offsets, and when the agent stops. The one in venv_builder drops them,
# and the resources that they end stay open in Gnocchi. Only the cells that set
# the ref (a commit) install it. *_GIT and not *_REPO, and the version named as venv_builder
# does, as in designate/Dockerfile.
ARG OSLO_MESSAGING_GIT=https://github.com/fivetime/oslo.messaging
ARG CEILOMETER_OSLO_MESSAGING_REF=
RUN if [ -n "${CEILOMETER_OSLO_MESSAGING_REF}" ]; then \
        git clone --filter=blob:none ${OSLO_MESSAGING_GIT} /tmp/oslo.messaging \
        && git -C /tmp/oslo.messaging checkout -q ${CEILOMETER_OSLO_MESSAGING_REF} \
        && version="$(git -C /tmp/oslo.messaging describe --tags --abbrev=0)+g$(git -C /tmp/oslo.messaging rev-parse --short=8 HEAD)" \
        && sed -i "s|^oslo.messaging===.*|oslo.messaging===${version}|" /upper-constraints.txt \
        && PBR_VERSION="${version}" uv pip install --no-deps /tmp/oslo.messaging \
        && rm -rf /tmp/oslo.messaging \
        && echo "${OSLO_MESSAGING_GIT}@${CEILOMETER_OSLO_MESSAGING_REF}" > /etc/image_info/oslo.messaging.txt \
        && python -c "import inspect; from oslo_messaging._drivers import impl_kafka as k; \
assert 'commit_error' in inspect.getsource(k.ConsumerConnection.consume)" \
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

RUN groupadd -g 42424 ceilometer \
    && useradd -u 42424 -g 42424 -M -d /var/lib/ceilometer \
               -s /usr/sbin/nologin -c "ceilometer user" ceilometer \
    && mkdir -p /etc/ceilometer /var/log/ceilometer /var/lib/ceilometer /var/cache/ceilometer \
    && chown ceilometer:ceilometer \
         /etc/ceilometer /var/log/ceilometer /var/lib/ceilometer /var/cache/ceilometer
