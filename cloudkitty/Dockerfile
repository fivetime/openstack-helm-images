# syntax=docker/dockerfile:1
ARG BASE_VENV_BUILDER=quay.io/airshipit/venv_builder:2025.2-ubuntu_noble
ARG BASE_RUNTIME=quay.io/airshipit/base:2025.2-ubuntu_noble
FROM ${BASE_VENV_BUILDER} AS build

ENV PATH=/var/lib/openstack/bin:$PATH

ARG CLOUDKITTY_REPO=https://opendev.org/openstack/cloudkitty
ARG CLOUDKITTY_REF=stable/2026.1
ARG EXTRA_PACKAGES=""
ARG EXTRA_PYTHON_PACKAGES=""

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

# Cache-bust: the RUN below is keyed on its text, so a rebuild against the same
# branch name would silently reuse the layer with stale code. The branch head
# JSON changes on every push and forces the clone to re-run. The URL has to
# follow CLOUDKITTY_REPO: the default is opendev's Gitea API, so a cell that
# builds from the GitHub fork passes GitHub's ref API instead.
ARG CLOUDKITTY_REF_URL=https://opendev.org/api/v1/repos/openstack/cloudkitty/branches/${CLOUDKITTY_REF}
ADD ${CLOUDKITTY_REF_URL} /tmp/cloudkitty.ref

RUN sed -i '/^cloudkitty===/d' /upper-constraints.txt \
    && git clone --filter=blob:none -b ${CLOUDKITTY_REF} ${CLOUDKITTY_REPO} /tmp/cloudkitty \
    && uv pip install \
         --build-constraint /upper-constraints.txt \
         -c /upper-constraints.txt \
         -r /etc/image_info/python_packages.txt \
         /tmp/cloudkitty \
    && git -C /tmp/cloudkitty log --oneline -1 > /etc/image_info/project.txt \
    && rm -rf /tmp/cloudkitty /tmp/cloudkitty.ref \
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

RUN groupadd -g 42424 cloudkitty \
    && useradd -u 42424 -g 42424 -M -d /var/lib/cloudkitty \
               -s /usr/sbin/nologin -c "cloudkitty user" cloudkitty \
    && mkdir -p /etc/cloudkitty /var/log/cloudkitty /var/lib/cloudkitty /var/cache/cloudkitty \
    && chown cloudkitty:cloudkitty \
         /etc/cloudkitty /var/log/cloudkitty /var/lib/cloudkitty /var/cache/cloudkitty
