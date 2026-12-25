# Redfish BMC emulator for the libvirt domains and the Incus instances of a
# host. Built from the fivetime fork of sushy-tools, which adds the Incus
# driver; the quay.io/metal3-io image only knows libvirt. Runs from a Podman
# Quadlet on the KVM hosts, see fivetime/cockpit-in-podman.
ARG ALPINE_VERSION=3.24
FROM docker.io/library/alpine:${ALPINE_VERSION} AS build
ARG SUSHY_TOOLS_REPO=https://github.com/fivetime/openstack-sushy-tools.git
ARG SUSHY_TOOLS_REF=68f7bb75182fc763f21ba537a6305521e939267a
ARG SUSHY_TOOLS_VERSION=2.2.1.dev17
ARG INCUS_SDK_REPO=https://github.com/fivetime/incus-python-sdk.git
ARG INCUS_SDK_REF=c172c79340fdf324c97de21a43fc38eebedb72f9
RUN apk add --no-cache git python3 py3-pip py3-pbr py3-setuptools py3-wheel \
 && fetch_ref() { \
        git init -q "$3" && git -C "$3" remote add origin "$1" \
        && git -C "$3" fetch -q --depth=1 origin "$2" \
        && git -C "$3" checkout -q --detach FETCH_HEAD; \
    } \
 && fetch_ref "${SUSHY_TOOLS_REPO}" "${SUSHY_TOOLS_REF}" /src/sushy-tools \
 && fetch_ref "${INCUS_SDK_REPO}" "${INCUS_SDK_REF}" /src/incus-python-sdk \
 && PBR_VERSION="${SUSHY_TOOLS_VERSION}" pip install --no-cache-dir --no-deps \
        --no-build-isolation --break-system-packages --prefix=/usr --root=/out \
        /src/sushy-tools /src/incus-python-sdk

FROM docker.io/library/alpine:${ALPINE_VERSION}
ARG SUSHY_TOOLS_REF
ARG INCUS_SDK_REF
RUN apk add --no-cache ca-certificates openssl python3 \
        py3-flask py3-requests py3-tenacity py3-bcrypt py3-webob \
        py3-libvirt \
        py3-cryptography py3-dateutil py3-requests-toolbelt py3-ws4py \
 && mkdir -p /etc/image_info \
 && printf 'sushy-tools %s\nincus-python-sdk %s\n' \
        "${SUSHY_TOOLS_REF}" "${INCUS_SDK_REF}" > /etc/image_info/sushy-tools.txt
COPY --from=build /out/usr/ /usr/
# The SDK warns about every attribute that only Incus has
ENV PYTHONUNBUFFERED=1 PYLXD_WARNINGS=none
# Fails the build if a driver cannot be loaded.
RUN python3 -c 'from sushy_tools.emulator import main as m; assert m.libvirtdriver.is_loaded and m.incusdriver.is_loaded' \
 && sushy-emulator --help >/dev/null
EXPOSE 8000
CMD ["sushy-emulator"]
