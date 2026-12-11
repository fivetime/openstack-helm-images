# syntax=docker/dockerfile:1
ARG BASE_VENV_BUILDER=quay.io/airshipit/venv_builder:2025.2-ubuntu_noble
ARG BASE_RUNTIME=quay.io/airshipit/base:2025.2-ubuntu_noble
FROM ${BASE_VENV_BUILDER} AS build

ENV PATH=/var/lib/openstack/bin:$PATH

ARG GLANCE_REPO=https://opendev.org/openstack/glance
ARG GLANCE_REF=stable/2026.1
ARG EXTRA_PACKAGES=""
ARG EXTRA_PYTHON_PACKAGES=""

# System packages, installed in both the build and the runtime stage.
COPY <<EOF /etc/image_info/packages.txt
ceph-common
python3-rados
python3-rbd
qemu-utils
EOF

# Python packages installed into the venv in addition to the project.
# Fork additions: boto3 (glance_store s3 backend); confluent-kafka
# (oslo.messaging kafka driver, Redpanda); cryptography (PyMySQL
# caching_sha2_password full auth on a server cache miss);
# opentelemetry-exporter-otlp-proto-http, opentelemetry-sdk (osprofiler otlp
# tracing); psycopg2-binary (PostgreSQL).
COPY <<EOF /etc/image_info/python_packages.txt
boto3
confluent-kafka
cryptography
fluent-logger
opentelemetry-exporter-otlp-proto-http
opentelemetry-sdk
os-brick
oslo-rootwrap
psycopg2-binary
pymysql
python-cinderclient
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
# and quietly builds yesterday's code. The 2026.2 cell builds from the
# fivetime fork branch below; when it moves, this ref file changes and the
# clone layer rebuilds.
ADD https://api.github.com/repos/fivetime/openstack-glance/git/refs/heads/2026.2-fivetime /tmp/glance.ref

RUN sed -i '/^glance===/d' /upper-constraints.txt \
    && git clone --filter=blob:none -b ${GLANCE_REF} ${GLANCE_REPO} /tmp/glance \
    && uv pip install \
         --build-constraint /upper-constraints.txt \
         -c /upper-constraints.txt \
         -r /etc/image_info/python_packages.txt \
         /tmp/glance \
    && git -C /tmp/glance log --oneline -1 > /etc/image_info/project.txt \
    && rm -rf /tmp/glance \
    && python -c "import boto3, botocore" \
    && uv pip freeze > /etc/image_info/pip.txt

# osprofiler's otlp driver ([profiler] connection_string = otlp://...): fix it
# for forking and threaded services. See osprofiler-otlp/patch_otlp_driver.py.
COPY osprofiler-otlp/patch_otlp_driver.py /opt/
RUN PYTHONDONTWRITEBYTECODE=1 python3 /opt/patch_otlp_driver.py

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

RUN groupadd -g 42424 glance \
    && useradd -u 42424 -g 42424 -M -d /var/lib/glance \
               -s /usr/sbin/nologin -c "glance user" glance \
    && mkdir -p /etc/glance /var/log/glance /var/lib/glance /var/cache/glance \
    && chown glance:glance \
         /etc/glance /var/log/glance /var/lib/glance /var/cache/glance
