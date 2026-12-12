# syntax=docker/dockerfile:1
ARG BASE_VENV_BUILDER=quay.io/airshipit/venv_builder:2026.1-ubuntu_noble
ARG BASE_RUNTIME=quay.io/airshipit/base:2026.1-ubuntu_noble
FROM ${BASE_VENV_BUILDER} AS build

ENV PATH=/var/lib/openstack/bin:$PATH

ARG DAAS_REPO=https://github.com/fivetime/openstack-daas
# A commit, not a branch. The repository is private, so the trick used
# for public forks -- fetching the ref through the API so the layer
# changes when the branch moves -- cannot authenticate. Naming the
# commit makes the build reproducible and invalidates the layer by
# itself.
ARG DAAS_REF=296839b243ba51c9b387638e3daf787e5693a41a
ARG EXTRA_PACKAGES=""
ARG EXTRA_PYTHON_PACKAGES=""

# The gateway sends a container's resolvers to zun, and zunclient checks
# the field names locally before anything is sent -- so an attribute the
# server understands is still refused here. `dns`/`dns_search` are in the
# fork and not in 5.4.0, so a container create fails with a list of
# allowed keys and no hint that the client is the one refusing.
#
# Cloned with its tags on purpose: pbr reads the version from them, and a
# shallow clone would build 0.0.1, which does not satisfy the
# python-zunclient>=4.2.0 that daas asks for -- so pip would quietly put
# the released version back on top of the fork.
ARG ZUNCLIENT_REPO=https://github.com/fivetime/openstack-zunclient
ARG ZUNCLIENT_REF=d4776b990c68cf72ae9477eddfb1ec8aad66d738

# Python packages installed into the venv in addition to the project.
COPY <<EOF /etc/image_info/python_packages.txt
pymysql
python-memcached
requests
uwsgi
websocket-client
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

# The repository is private. CI supplies src_repo_token as a BuildKit
# secret; the token and the temporary git rewrite live only inside
# this RUN and never reach an image layer.
RUN --mount=type=secret,id=src_repo_token \
    if [ -s /run/secrets/src_repo_token ]; then \
        token="$(cat /run/secrets/src_repo_token)"; \
        git config --global \
          url."https://x-access-token:${token}@github.com/".insteadOf \
          "https://github.com/"; \
    fi \
    && git init /tmp/daas \
    && git -C /tmp/daas remote add origin ${DAAS_REPO} \
    && git -C /tmp/daas fetch --depth=1 --filter=blob:none origin ${DAAS_REF} \
    && git -C /tmp/daas checkout --detach FETCH_HEAD \
    && rm -f /root/.gitconfig \
    && sed -i '/^python-zunclient===/d' /upper-constraints.txt \
    && git clone --filter=blob:none ${ZUNCLIENT_REPO} /tmp/zunclient \
    && git -C /tmp/zunclient checkout --detach ${ZUNCLIENT_REF} \
    && uv pip install \
         --build-constraint /upper-constraints.txt \
         -c /upper-constraints.txt \
         /tmp/zunclient \
    && rm -rf /tmp/zunclient \
    && uv pip install \
         --build-constraint /upper-constraints.txt \
         -c /upper-constraints.txt \
         -r /etc/image_info/python_packages.txt \
         /tmp/daas \
    && git -C /tmp/daas log --oneline -1 > /etc/image_info/project.txt \
    && uv pip show python-zunclient | awk '/^Version/{print "python-zunclient", $2}' \
         >> /etc/image_info/project.txt \
    && rm -rf /tmp/daas \
    && uv pip freeze > /etc/image_info/pip.txt

FROM ${BASE_RUNTIME} AS runtime

ENV PATH=/var/lib/openstack/bin:$PATH

COPY --from=build --link /var/lib/openstack /var/lib/openstack
COPY --from=build /etc/image_info /etc/image_info
COPY --from=build /upper-constraints.txt /

RUN if [ -s /etc/image_info/packages.txt ]; then \
        apt-get update \
        && DEBIAN_FRONTEND=noninteractive xargs apt-get install -y --no-install-recommends < /etc/image_info/packages.txt \
        && rm -rf /var/lib/apt/lists/*; \
    fi

RUN find /var/lib/openstack \( -name "*.pyc" -o -name "__pycache__" \) -delete \
    && rm -rf /tmp/* /root/.cache /etc/machine-id

RUN groupadd -g 42430 daas \
    && useradd -u 42430 -g 42430 -M -d /var/lib/daas \
               -s /usr/sbin/nologin -c "daas user" daas \
    && mkdir -p /etc/daas /var/log/daas /var/lib/daas \
    && chown daas:daas /etc/daas /var/log/daas /var/lib/daas

USER daas
