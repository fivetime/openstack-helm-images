# syntax=docker/dockerfile:1
# Fork-only: kolla horizon + the dashboard plugins kolla leaves out.
# The kolla 2026.1 horizon image bundles most dashboard plugins but not
# zun-ui, barbican-ui, freezer-web-ui or zaqar-ui; the airshipit (loci)
# horizon image bundles none at all. Add the missing plugins on top of the
# kolla base so conf.horizon.extra_panels can enable them (the chart start
# script symlinks enabled/ files and runs collectstatic+compress at startup,
# so no other build step is needed).
# zun-ui comes from the fivetime fork, which carries the $gray-lighter
# SCSS fix (compress aborts on it -> dashboard crash-loop) and the
# absolute-path validation on the mounts form.
#
# NOTE: upper-constraints pins no horizon plugin at all -- not zun-ui, not
# octavia-dashboard, not the three added here -- so these are pinned by hand.
# Bump them together with RELEASE. Their clients (python-freezerclient,
# python-zaqarclient, python-barbicanclient) ARE in constraints and are left
# to resolve from there.
ARG BASE=quay.io/openstack.kolla/horizon:2026.1-ubuntu-noble
FROM ${BASE}

ARG RELEASE=2026.1
ARG ZUN_UI_REPO=https://github.com/fivetime/openstack-zun-ui
ARG ZUN_UI_REF=master
# zunclient carries the CREATION_ATTRIBUTES whitelist zun-ui filters through;
# the flavor limit fields exist only in the fork.
ARG ZUNCLIENT_REPO=https://github.com/fivetime/openstack-zunclient
ARG ZUNCLIENT_REF=master

# blazar-dashboard ships in the kolla base, but that build has the panel look
# the reservation service up itself instead of using the endpoint horizon
# already resolved. That lookup goes through a keystoneauth adapter whose
# interface defaults to 'public', so with OPENSTACK_ENDPOINT_TYPE=internalURL
# every lease call still hits the public endpoint and fails wherever that name
# does not resolve. Install the fork over it; drop once the fix is upstream.
# Path is /fivetime/, not /openstack/, so ARG_REPO_RE in check_driver_packages.py
# does not take it for a backing service repo (same as ZUN_UI_REPO above).
ARG BLAZAR_UI_REPO=https://github.com/fivetime/openstack-blazar-ui
ARG BLAZAR_UI_REF=master

# trove-dashboard ships in the kolla base, but without any page for Trove
# modules. Vertica and Db2 take the license a tenant bought as a module of
# type vertica_license / db2_license, and the fork adds the Licenses panel,
# the license choice at launch and the Apply License action. Install it
# over the kolla build. Same /fivetime/ path rule as above.
# The repository keeps only .po files (*.mo is gitignored, as everywhere in
# OpenStack); the release tarball kolla installs has them compiled. A git
# install would leave Horizon with no translation of the Trove panels at
# all, so they are compiled below.
# The fork has the one branch, master: master-fivetime was merged into it
# on 2026-10-10 (509be3a) and removed, so the two cannot drift.
ARG TROVE_UI_REPO=https://github.com/fivetime/openstack-trove-dashboard
ARG TROVE_UI_REF=master

# barbican-ui is never published to PyPI and its master carries no release
# tags (pbr reports it as 0.0.1.devN), so it is pinned by commit. A SHA in
# the RUN line is its own cache key, so it needs no ADD cache-buster the way
# the moving branches above do.
# Deliberately NOT named *_REPO: check_driver_packages.py treats every
# "ARG <X>_REPO=https://{opendev,github}.com/openstack/<proj>" as a backing
# service repo and fetches requirements.txt from its stable/<release> branch.
# barbican-ui has only master, so that lookup 404s and, being the sole match,
# fails the whole build. horizon-kolla has no business in that scan anyway --
# it needs neither psycopg2 nor confluent-kafka.
ARG BARBICAN_UI_GIT=https://opendev.org/openstack/barbican-ui
ARG BARBICAN_UI_REF=f962e455b529580c2bb0e924a6fd39185a77ec16
# These two are on PyPI; 18.0.0 and 20.0.0 are the 2026.1 releases.
ARG FREEZER_WEB_UI_VERSION=18.0.0
ARG ZAQAR_UI_VERSION=20.0.0

# raas-ui: the RaaS (Runner-as-a-Service) Horizon panel, fivetime-only and
# in a PRIVATE repository. Pinned by commit rather than branch: the ADD
# refs-API cache-buster used above returns 404 anonymously for a private
# repo, and a branch name in a RUN line is an unchanging cache key -- the
# build would keep serving stale code without a word. RAAS_UI_REF is in
# PINNED_BUILD_ARGS so this default and the build-local.d pin cannot drift.
# Same *_GIT (not *_REPO) naming as barbican-ui, for the same
# check_driver_packages.py reason.
ARG RAAS_UI_GIT=https://github.com/fivetime/openstack-raas-ui
ARG RAAS_UI_REF=5f9f72db3825cbcd4fe77979218a336660b72515

# daas-ui: the DaaS (Docker-as-a-Service) Horizon panels -- how a tenant
# opens an account and gets the certificate their docker client needs.
# Private and pinned by commit for the same reasons as raas-ui above, and
# DAAS_UI_REF is likewise in PINNED_BUILD_ARGS.
ARG DAAS_UI_GIT=https://github.com/fivetime/openstack-daas-ui
ARG DAAS_UI_REF=eb5c34c3125261ea56779795f9cbc98a31da1e0b
# senlin-dashboard and the python-senlinclient it uses: Senlin is retired
# upstream (PyPI's last client, 3.1.0, predates osc-lib 4), so both come
# from the private fivetime forks, pinned to release tags. A tag in the RUN
# line is its own cache key. Installed without PBR_VERSION: pbr reads the
# version from the tags, and the dashboard requires python-senlinclient
# >= 1.9.0, which a forced 0.1.0 would not satisfy.
ARG SENLIN_UI_GIT=https://github.com/fivetime/senlin-dashboard
ARG SENLIN_UI_REF=15.1.0
ARG SENLINCLIENT_GIT=https://github.com/fivetime/python-senlinclient
ARG SENLINCLIENT_REF=4.0.0
# karbor-dashboard and python-karborclient: Karbor is retired upstream too
# (PyPI's last client, 2.1.0, breaks with the PrettyTable of 2026.2); same
# rules as senlin's.
ARG KARBOR_UI_GIT=https://github.com/fivetime/karbor-dashboard
ARG KARBOR_UI_REF=2.0.3
ARG KARBORCLIENT_GIT=https://github.com/fivetime/python-karborclient
ARG KARBORCLIENT_REF=3.0.1
# qinling-dashboard and python-qinlingclient: Qinling is retired upstream as
# well (PyPI's last releases predate Django 4 and osc-lib 4); same rules.
ARG QINLING_UI_GIT=https://github.com/fivetime/qinling-dashboard
ARG QINLING_UI_REF=16.1.0
ARG QINLINGCLIENT_GIT=https://github.com/fivetime/python-qinlingclient
ARG QINLINGCLIENT_REF=6.1.0
# murano-dashboard, python-muranoclient and murano-pkg-check, which the
# client needs: Murano is retired upstream as well (PyPI's last releases
# predate Django 4 and do not install with 2026.2); same rules as karbor's.
ARG MURANO_UI_GIT=https://github.com/fivetime/murano-dashboard
ARG MURANO_UI_REF=17.0.4
ARG MURANOCLIENT_GIT=https://github.com/fivetime/python-muranoclient
ARG MURANOCLIENT_REF=3.0.2
ARG MURANOPKGCHECK_GIT=https://github.com/fivetime/murano-pkg-check
ARG MURANOPKGCHECK_REF=0.4.0

# Horizon fixes not yet in the kolla base, applied to the installed horizon.
# One commit of the fivetime/openstack-horizon branch 27.0.0-fivetime, pinned
# by SHA: a commit's .patch never changes, and the SHA in the RUN line is the
# layer's cache key. The diff also applies to 2026.1 (kolla ships 25.7.x).
# git apply refuses a hunk that does not apply cleanly, so a kolla base
# that moved on fails the build instead of shipping half a fix.
#  - volume attachments without a Nova server (bare metal attached through
#    the Cinder attachments API, standalone Ironic): the volume list showed
#    "Instance None could not be found" and the volume detail, extend, edit
#    and other volume pages did not open. Upstream: not submitted yet.
ARG HORIZON_FIX_SHA=306dad9bbe418ea53e8fe23002548ae03cf3e7ad

# A pip install from a moving branch is one unchanging RUN line, so the
# layer is reused and the branch's new commits never arrive -- an image
# that looks rebuilt and is not. Fetching the ref itself first makes the
# layer depend on where the branch points.
ADD https://api.github.com/repos/fivetime/openstack-zun-ui/git/refs/heads/master /tmp/zun-ui.ref
ADD https://api.github.com/repos/fivetime/openstack-zunclient/git/refs/heads/master /tmp/zunclient.ref
ADD https://api.github.com/repos/fivetime/openstack-blazar-ui/git/refs/heads/master /tmp/blazar-ui.ref
ADD https://api.github.com/repos/fivetime/openstack-trove-dashboard/git/refs/heads/master /tmp/trove-ui.ref

USER root
RUN curl -fsSL "https://releases.openstack.org/constraints/upper/${RELEASE}" \
        -o /tmp/uc.txt \
    && sed -i -e '/^zun-ui===/d' -e '/^python-zunclient===/d' /tmp/uc.txt \
    && /var/lib/kolla/venv/bin/pip install --no-cache-dir \
        -c /tmp/uc.txt \
        "git+${ZUNCLIENT_REPO}@${ZUNCLIENT_REF}#egg=python-zunclient" \
        "git+${ZUN_UI_REPO}@${ZUN_UI_REF}#egg=zun-ui" \
        "git+${BARBICAN_UI_GIT}@${BARBICAN_UI_REF}#egg=barbican-ui" \
        "git+${BLAZAR_UI_REPO}@${BLAZAR_UI_REF}#egg=blazar-dashboard" \
        "git+${TROVE_UI_REPO}@${TROVE_UI_REF}#egg=trove-dashboard" \
        "freezer-web-ui==${FREEZER_WEB_UI_VERSION}" \
        "zaqar-ui==${ZAQAR_UI_VERSION}" \
    && /var/lib/kolla/venv/bin/pip show zun-ui python-zunclient \
        barbican-ui blazar-dashboard trove-dashboard freezer-web-ui zaqar-ui \
        | grep -E "Name|Version" \
    && /var/lib/kolla/venv/bin/pip check \
    && rm -f /tmp/uc.txt \
    # compile the trove-dashboard catalogs the git install left uncompiled;
    # pybabel skips a locale that lacks the domain (cs has no djangojs).
    # python3.* not python3*: lib/python3 is a symlink to lib/python3.12,
    # and -d takes one directory.
    && for d in django djangojs; do \
         /var/lib/kolla/venv/bin/pybabel compile -D $d \
           -d "$(echo /var/lib/kolla/venv/lib/python3.*/site-packages/trove_dashboard/locale)" \
           || exit 1; \
       done \
    # guard: the fork must have fixed this, or compress dies at pod start
    && ! grep -rq '\$gray-lighter' /var/lib/kolla/venv/lib/python3*/site-packages/zun_ui/static \
    # guard: extra_panels matches on the *module* directory, which differs
    # from the pip name for every one of these (freezer-web-ui -> freezer_ui).
    # A plugin whose enabled/ files are missing is skipped in silence at pod
    # start, so fail the build here instead.
    && for m in zun_ui barbican_ui blazar_dashboard trove_dashboard freezer_ui zaqar_ui; do \
         ls /var/lib/kolla/venv/lib/python3*/site-packages/$m/enabled/_[1-9]*.py \
           >/dev/null || exit 1; \
       done \
       # guard: the only reason blazar-dashboard is installed here at all is
       # the endpoint fix. pip reports success just as happily after
       # reinstalling the same code, so check for the fix, not the package.
       && grep -q 'endpoint_override=blazar_url' \
            /var/lib/kolla/venv/lib/python3*/site-packages/blazar_dashboard/api/client.py \
       # guard: likewise for trove-dashboard -- the Licenses panel must be
       # there, and its Chinese catalog compiled
       && ls /var/lib/kolla/venv/lib/python3*/site-packages/trove_dashboard/enabled/_1770_project_database_licenses_panel.py \
       && grep -q '许可证' \
            /var/lib/kolla/venv/lib/python3*/site-packages/trove_dashboard/locale/zh_Hans/LC_MESSAGES/django.mo

# magnum-ui ships in the kolla base, but the 2026.2 release calls
# magnumclient 5.0's list() methods positionally while 5.0 takes keywords
# only: the Clusters panel and the admin Quotas panel fail with
# "ClusterManager.list() takes 1 positional argument but 6 were given".
# Upstream fixed it on master (6029838) with a few more (template update
# keeps driver/tags, Quotas restricted to admins, template filtering);
# none are on stable/2026.2 yet. Empty (2026.1) keeps the kolla build.
# --no-deps keeps the base's magnumclient; the commit is pinned.
ARG MAGNUM_UI_REPO=https://opendev.org/openstack/magnum-ui
ARG MAGNUM_UI_REF=""
RUN if [ -n "${MAGNUM_UI_REF}" ]; then \
        /var/lib/kolla/venv/bin/pip install --no-cache-dir --no-deps --force-reinstall \
            "git+${MAGNUM_UI_REPO}@${MAGNUM_UI_REF}#egg=magnum-ui" \
        && /var/lib/kolla/venv/bin/pip check \
        # guard: the reason for this layer is the keyword call
        && grep -q 'clusters.list(' /var/lib/kolla/venv/lib/python3*/site-packages/magnum_ui/api/magnum.py \
        && ! grep -q 'clusters.list(limit, marker' /var/lib/kolla/venv/lib/python3*/site-packages/magnum_ui/api/magnum.py \
        && ls /var/lib/kolla/venv/lib/python3*/site-packages/magnum_ui/enabled/_[1-9]*.py >/dev/null; \
    fi

# manila-ui ships in the kolla base, but upstream translates it into few
# languages and leaves some text untranslatable. The fork has all the
# languages of Horizon's menu. Empty (2026.1) keeps the kolla build.
# --no-deps keeps the base's manilaclient; the commit is pinned. *_GIT and
# not *_REPO for the check_driver_packages.py reason given at barbican-ui.
ARG MANILA_UI_GIT=https://github.com/fivetime/openstack-manila-ui
ARG MANILA_UI_REF=""
RUN if [ -n "${MANILA_UI_REF}" ]; then \
        /var/lib/kolla/venv/bin/pip install --no-cache-dir --no-deps --force-reinstall \
            "manila-ui @ git+${MANILA_UI_GIT}@${MANILA_UI_REF}" \
        && /var/lib/kolla/venv/bin/pip check \
        # the git install leaves the catalogs uncompiled
        && for po in /var/lib/kolla/venv/lib/python3.*/site-packages/manila_ui/locale/*/LC_MESSAGES/django.po; do \
             /var/lib/kolla/venv/bin/pybabel compile -i "$po" -o "${po%.po}.mo" || exit 1; \
           done \
        # guards: the translations are the reason for this layer, Django
        # loads them only for a registered application, and extra_panels
        # needs enabled/ (silently skipped otherwise)
        && grep -q "^ADD_INSTALLED_APPS = \['manila_ui'\]" \
             /var/lib/kolla/venv/lib/python3*/site-packages/manila_ui/local/enabled/_80_manila_project_add_share_panel_group.py \
        && grep -q '共享网络' \
             /var/lib/kolla/venv/lib/python3*/site-packages/manila_ui/locale/zh_Hans/LC_MESSAGES/django.mo \
        && ls /var/lib/kolla/venv/lib/python3*/site-packages/manila_ui/local/enabled/_[1-9]*.py >/dev/null \
        && ls /var/lib/kolla/venv/lib/python3*/site-packages/manila_ui/local/local_settings.d/*.py >/dev/null; \
    fi

# designate-dashboard ships in the kolla base. The fork offers private zones
# and their router when DESIGNATE_PRIVATE_ZONES is set, which is off by
# default; without it the panel behaves like the kolla build. Empty (2026.1)
# keeps that build. The rules are those of manila-ui above.
ARG DESIGNATE_UI_GIT=https://github.com/fivetime/designate-dashboard
ARG DESIGNATE_UI_REF=""
RUN if [ -n "${DESIGNATE_UI_REF}" ]; then \
        /var/lib/kolla/venv/bin/pip install --no-cache-dir --no-deps --force-reinstall \
            "designate-dashboard @ git+${DESIGNATE_UI_GIT}@${DESIGNATE_UI_REF}" \
        && /var/lib/kolla/venv/bin/pip check \
        # the git install leaves the catalogs uncompiled
        && for d in django djangojs; do \
             for po in /var/lib/kolla/venv/lib/python3.*/site-packages/designatedashboard/locale/*/LC_MESSAGES/$d.po; do \
               [ -e "$po" ] || continue; \
               /var/lib/kolla/venv/bin/pybabel compile -i "$po" -o "${po%.po}.mo" || exit 1; \
             done; \
           done \
        # guards: the feature is the reason for this layer, a 0.x version
        # means pbr saw no tag, and extra_panels needs enabled/
        && grep -q DESIGNATE_PRIVATE_ZONES \
             /var/lib/kolla/venv/lib/python3*/site-packages/designatedashboard/api/rest/designate.py \
        && ls /var/lib/kolla/venv/lib/python3*/site-packages/designatedashboard/static/designatedashboard/resources/os-designate-zone/scope.service.js \
             /var/lib/kolla/venv/lib/python3*/site-packages/designatedashboard/locale/zh_Hans/LC_MESSAGES/django.mo \
             /var/lib/kolla/venv/lib/python3*/site-packages/designatedashboard/locale/zh_Hans/LC_MESSAGES/djangojs.mo \
             /var/lib/kolla/venv/lib/python3*/site-packages/designatedashboard/enabled/_[1-9]*.py >/dev/null \
        && /var/lib/kolla/venv/bin/python3 -c "import importlib.metadata as m; \
v = m.version('designate-dashboard'); assert not v.startswith('0.'), v"; \
    fi

# The fivetime panels (raas-ui, daas-ui) go in their own layer with the
# secret mount, kept apart from the public plugins above so a token
# rotation or a panel bump does not invalidate their (slow,
# constraint-resolving) layer. CI supplies
# src_repo_token (from CR_PAT); the token and the git url rewrite live only
# inside this RUN and reach no image layer. With the secret absent (local
# build, or the repo made public) it falls through to an anonymous clone.
# build context is the repo root (build-local.d: context: .), so the source path is qualified
COPY horizon-kolla/check-ui-plugin.py /tmp/check-ui-plugin.py
RUN --mount=type=secret,id=src_repo_token \
    if ! command -v git >/dev/null; then \
        apt-get update && apt-get install -y --no-install-recommends git \
        && rm -rf /var/lib/apt/lists/*; \
    fi \
    && if [ -s /run/secrets/src_repo_token ]; then \
        TOK="$(cat /run/secrets/src_repo_token)"; \
        git config --global \
          url."https://x-access-token:${TOK}@github.com/".insteadOf "https://github.com/"; \
    fi \
    && PBR_VERSION=0.1.0 /var/lib/kolla/venv/bin/pip install --no-cache-dir \
        "raas-ui @ git+${RAAS_UI_GIT}@${RAAS_UI_REF}" \
        "daas-ui @ git+${DAAS_UI_GIT}@${DAAS_UI_REF}" \
    && rm -f /root/.gitconfig \
    && /var/lib/kolla/venv/bin/pip show raas-ui daas-ui | grep -E "Name|Version" \
    # same silent-skip guard as the four above: extra_panels needs enabled/
    && ls /var/lib/kolla/venv/lib/python3*/site-packages/raas_ui/enabled/_[1-9]*.py >/dev/null \
    && ls /var/lib/kolla/venv/lib/python3*/site-packages/daas_ui/enabled/_[1-9]*.py >/dev/null \
    # daas-ui keeps .po files only; without the compiled ones its pages are
    # in English whatever language the user picked
    && for po in /var/lib/kolla/venv/lib/python3.*/site-packages/daas_ui/locale/*/LC_MESSAGES/django.po; do \
         /var/lib/kolla/venv/bin/pybabel compile -i "$po" -o "${po%.po}.mo" || exit 1; \
       done \
    && ls /var/lib/kolla/venv/lib/python3*/site-packages/daas_ui/locale/zh_Hans/LC_MESSAGES/django.mo \
    # and the plugin must at least compile and its enabled/ modules import.
    # A *full* import (panel, api) is deliberately NOT attempted at build
    # time: it drags in openstack_dashboard.api -> openstack_auth -> Django
    # auth models, which need django.setup(), which then needs Horizon's
    # configured DB backend (MySQLdb here). That is a runtime dependency; no
    # image build can satisfy it, and two CI rounds proved it. The enabled/
    # files are plain Python with no Horizon import, so they are checkable;
    # whether the panel actually renders was verified against a live Horizon.
    && /var/lib/kolla/venv/bin/python3 -m compileall -q \
         /var/lib/kolla/venv/lib/python3*/site-packages/raas_ui \
         /var/lib/kolla/venv/lib/python3*/site-packages/daas_ui \
    && /var/lib/kolla/venv/bin/python3 -c "import raas_ui.enabled._2810_project_ci_panel_group, raas_ui.enabled._2820_project_runners_panel" \
    && /var/lib/kolla/venv/bin/python3 -c "import daas_ui.enabled._2910_project_daas_panel_group, daas_ui.enabled._2920_project_daas_overview_panel" \
    # pyflakes 只在构建期用:装、跑、卸,不留在镜像里
    && /var/lib/kolla/venv/bin/pip install --no-cache-dir pyflakes \
    && /var/lib/kolla/venv/bin/python3 /tmp/check-ui-plugin.py raas_ui \
    && /var/lib/kolla/venv/bin/python3 /tmp/check-ui-plugin.py daas_ui \
    && /var/lib/kolla/venv/bin/pip uninstall -y pyflakes

# senlin-dashboard, in a layer of its own so that a senlin bump leaves the
# raas/daas layer alone. Same secret handling as above.
RUN --mount=type=secret,id=src_repo_token \
    if [ -s /run/secrets/src_repo_token ]; then \
        TOK="$(cat /run/secrets/src_repo_token)"; \
        git config --global \
          url."https://x-access-token:${TOK}@github.com/".insteadOf "https://github.com/"; \
    fi \
    && /var/lib/kolla/venv/bin/pip install --no-cache-dir \
        "python-senlinclient @ git+${SENLINCLIENT_GIT}@${SENLINCLIENT_REF}" \
        "senlin-dashboard @ git+${SENLIN_UI_GIT}@${SENLIN_UI_REF}" \
    && rm -f /root/.gitconfig \
    && /var/lib/kolla/venv/bin/pip show python-senlinclient senlin-dashboard \
        | grep -E "Name|Version" \
    && /var/lib/kolla/venv/bin/pip check \
    # the versions come from the tags; 0.x means pbr saw none
    && /var/lib/kolla/venv/bin/python3 -c "import importlib.metadata as m; \
v = m.version('senlin-dashboard'); c = m.version('python-senlinclient'); \
assert v.split('.')[0] == '${SENLIN_UI_REF}'.split('.')[0], v; \
assert c.split('.')[0] == '${SENLINCLIENT_REF}'.split('.')[0], c" \
    # the git install leaves the catalogs uncompiled (as for trove-dashboard)
    && for d in django djangojs; do \
         /var/lib/kolla/venv/bin/pybabel compile -D $d \
           -d "$(echo /var/lib/kolla/venv/lib/python3.*/site-packages/senlin_dashboard/locale)" \
           || exit 1; \
       done \
    && ls /var/lib/kolla/venv/lib/python3*/site-packages/senlin_dashboard/locale/zh_Hans/LC_MESSAGES/django.mo \
    # extra_panels needs enabled/ (silently skipped otherwise)
    && ls /var/lib/kolla/venv/lib/python3*/site-packages/senlin_dashboard/enabled/_[1-9]*.py >/dev/null \
    # Horizon checks the policies of a service only if POLICY_FILES names
    # it; without this every senlin action shows for any role.
    && printf '%s\n' \
         '# Check the senlin panel actions against the senlin policies.' \
         'from senlin_dashboard import conf as _senlin_conf' \
         '_senlin_conf.register_policies(POLICY_FILES, DEFAULT_POLICY_FILES)' \
         > /etc/openstack-dashboard/local_settings.d/_1600_senlin_policy.py \
    && /var/lib/kolla/venv/bin/python3 -c "import os; \
POLICY_FILES = {}; DEFAULT_POLICY_FILES = {}; \
exec(open('/etc/openstack-dashboard/local_settings.d/_1600_senlin_policy.py').read()); \
assert os.path.isfile(POLICY_FILES['cluster']), POLICY_FILES; \
assert os.path.isfile(DEFAULT_POLICY_FILES['cluster']), DEFAULT_POLICY_FILES" \
    && /var/lib/kolla/venv/bin/python3 -m compileall -q \
         /var/lib/kolla/venv/lib/python3*/site-packages/senlin_dashboard \
    && /var/lib/kolla/venv/bin/pip install --no-cache-dir pyflakes \
    && /var/lib/kolla/venv/bin/python3 /tmp/check-ui-plugin.py senlin_dashboard \
    && /var/lib/kolla/venv/bin/pip uninstall -y pyflakes

# karbor-dashboard, in a layer of its own like senlin's.
RUN --mount=type=secret,id=src_repo_token \
    if [ -s /run/secrets/src_repo_token ]; then \
        TOK="$(cat /run/secrets/src_repo_token)"; \
        git config --global \
          url."https://x-access-token:${TOK}@github.com/".insteadOf "https://github.com/"; \
    fi \
    && /var/lib/kolla/venv/bin/pip install --no-cache-dir \
        "python-karborclient @ git+${KARBORCLIENT_GIT}@${KARBORCLIENT_REF}" \
        "karbor-dashboard @ git+${KARBOR_UI_GIT}@${KARBOR_UI_REF}" \
    && rm -f /root/.gitconfig \
    && /var/lib/kolla/venv/bin/pip show python-karborclient karbor-dashboard \
        | grep -E "Name|Version" \
    && /var/lib/kolla/venv/bin/pip check \
    # the versions come from the tags; 0.x means pbr saw none
    && /var/lib/kolla/venv/bin/python3 -c "import importlib.metadata as m; \
v = m.version('karbor-dashboard'); c = m.version('python-karborclient'); \
assert v.split('.')[0] == '${KARBOR_UI_REF}'.split('.')[0], v; \
assert c.split('.')[0] == '${KARBORCLIENT_REF}'.split('.')[0], c" \
    # the git install leaves the catalogs uncompiled
    && for d in django djangojs; do \
         for po in /var/lib/kolla/venv/lib/python3.*/site-packages/karbor_dashboard/locale/*/LC_MESSAGES/$d.po; do \
           [ -e "$po" ] || continue; \
           /var/lib/kolla/venv/bin/pybabel compile -i "$po" -o "${po%.po}.mo" || exit 1; \
         done; \
       done \
    # extra_panels needs enabled/ (silently skipped otherwise)
    && ls /var/lib/kolla/venv/lib/python3*/site-packages/karbor_dashboard/enabled/_[1-9]*.py >/dev/null \
    && /var/lib/kolla/venv/bin/python3 -m compileall -q \
         /var/lib/kolla/venv/lib/python3*/site-packages/karbor_dashboard \
    && /var/lib/kolla/venv/bin/pip install --no-cache-dir pyflakes \
    && /var/lib/kolla/venv/bin/python3 /tmp/check-ui-plugin.py karbor_dashboard \
    && /var/lib/kolla/venv/bin/pip uninstall -y pyflakes

# qinling-dashboard, in a layer of its own like karbor's.
RUN /var/lib/kolla/venv/bin/pip install --no-cache-dir \
        "python-qinlingclient @ git+${QINLINGCLIENT_GIT}@${QINLINGCLIENT_REF}" \
        "qinling-dashboard @ git+${QINLING_UI_GIT}@${QINLING_UI_REF}" \
    && /var/lib/kolla/venv/bin/pip show python-qinlingclient qinling-dashboard \
        | grep -E "Name|Version" \
    && /var/lib/kolla/venv/bin/pip check \
    # the versions come from the tags; 0.x means pbr saw none
    && /var/lib/kolla/venv/bin/python3 -c "import importlib.metadata as m; \
v = m.version('qinling-dashboard'); c = m.version('python-qinlingclient'); \
assert v.split('.')[0] == '${QINLING_UI_REF}'.split('.')[0], v; \
assert c.split('.')[0] == '${QINLINGCLIENT_REF}'.split('.')[0], c" \
    # the git install leaves the catalogs uncompiled
    && for d in django djangojs; do \
         for po in /var/lib/kolla/venv/lib/python3.*/site-packages/qinling_dashboard/locale/*/LC_MESSAGES/$d.po; do \
           [ -e "$po" ] || continue; \
           /var/lib/kolla/venv/bin/pybabel compile -i "$po" -o "${po%.po}.mo" || exit 1; \
         done; \
       done \
    && ls /var/lib/kolla/venv/lib/python3*/site-packages/qinling_dashboard/locale/zh_Hans/LC_MESSAGES/django.mo \
    # extra_panels needs enabled/ (silently skipped otherwise)
    && ls /var/lib/kolla/venv/lib/python3*/site-packages/qinling_dashboard/enabled/_[1-9]*.py >/dev/null \
    # as for senlin: without it every qinling action shows for any role
    && printf '%s\n' \
         '# Check the qinling panel actions against the qinling policies.' \
         'from qinling_dashboard import conf as _qinling_conf' \
         '_qinling_conf.register_policies(POLICY_FILES, DEFAULT_POLICY_FILES)' \
         > /etc/openstack-dashboard/local_settings.d/_1610_qinling_policy.py \
    && /var/lib/kolla/venv/bin/python3 -c "import os; \
POLICY_FILES = {}; DEFAULT_POLICY_FILES = {}; \
exec(open('/etc/openstack-dashboard/local_settings.d/_1610_qinling_policy.py').read()); \
assert os.path.isfile(POLICY_FILES['function_engine']), POLICY_FILES; \
assert os.path.isfile(DEFAULT_POLICY_FILES['function_engine']), DEFAULT_POLICY_FILES" \
    && /var/lib/kolla/venv/bin/python3 -m compileall -q \
         /var/lib/kolla/venv/lib/python3*/site-packages/qinling_dashboard \
    && /var/lib/kolla/venv/bin/pip install --no-cache-dir pyflakes \
    && /var/lib/kolla/venv/bin/python3 /tmp/check-ui-plugin.py qinling_dashboard \
    && /var/lib/kolla/venv/bin/pip uninstall -y pyflakes

# murano-dashboard, in a layer of its own like karbor's. Its own
# local_settings.d/_50_murano.py is not installed: it switches Horizon to
# database sessions on an SQLite file, which would log everyone out of a
# Horizon on cached sessions; only its policy file is registered. That
# file is a copy whose "default" requires member, as the API's policy in
# this cloud does (overrides/murano/policy.yaml; murano's own default
# passes any role), so readers see no buttons the API refuses.
RUN --mount=type=secret,id=src_repo_token \
    if [ -s /run/secrets/src_repo_token ]; then \
        TOK="$(cat /run/secrets/src_repo_token)"; \
        git config --global \
          url."https://x-access-token:${TOK}@github.com/".insteadOf "https://github.com/"; \
    fi \
    && /var/lib/kolla/venv/bin/pip install --no-cache-dir \
        "murano-pkg-check @ git+${MURANOPKGCHECK_GIT}@${MURANOPKGCHECK_REF}" \
        "python-muranoclient @ git+${MURANOCLIENT_GIT}@${MURANOCLIENT_REF}" \
        "murano-dashboard @ git+${MURANO_UI_GIT}@${MURANO_UI_REF}" \
    && rm -f /root/.gitconfig \
    && /var/lib/kolla/venv/bin/pip show murano-pkg-check python-muranoclient murano-dashboard \
        | grep -E "Name|Version" \
    && /var/lib/kolla/venv/bin/pip check \
    # the versions come from the tags; 0.x for the dashboard means pbr saw none
    && /var/lib/kolla/venv/bin/python3 -c "import importlib.metadata as m; \
v = m.version('murano-dashboard'); c = m.version('python-muranoclient'); \
p = m.version('murano-pkg-check'); \
assert v.split('.')[0] == '${MURANO_UI_REF}'.split('.')[0], v; \
assert c.split('.')[0] == '${MURANOCLIENT_REF}'.split('.')[0], c; \
assert p.split('.')[:2] == '${MURANOPKGCHECK_REF}'.split('.')[:2], p" \
    # the git install leaves the catalogs uncompiled
    && for d in django djangojs; do \
         for po in /var/lib/kolla/venv/lib/python3.*/site-packages/muranodashboard/locale/*/LC_MESSAGES/$d.po; do \
           [ -e "$po" ] || continue; \
           /var/lib/kolla/venv/bin/pybabel compile -i "$po" -o "${po%.po}.mo" || exit 1; \
         done; \
       done \
    # extra_panels needs local/enabled (silently skipped otherwise)
    && ls /var/lib/kolla/venv/lib/python3*/site-packages/muranodashboard/local/enabled/_[1-9]*.py >/dev/null \
    && /var/lib/kolla/venv/bin/python3 -c "import json, os, muranodashboard; \
src = os.path.join(os.path.dirname(muranodashboard.__file__), 'conf', 'murano_policy.json'); \
rules = json.load(open(src)); \
assert rules['default'] == '', rules['default']; \
rules['default'] = 'role:admin or role:member'; \
json.dump(rules, open('/etc/openstack-dashboard/murano_policy.json', 'w'), indent=4)" \
    && printf '%s\n' \
         '# Check the murano panel actions against the murano policies.' \
         'POLICY_FILES["murano"] = "/etc/openstack-dashboard/murano_policy.json"' \
         > /etc/openstack-dashboard/local_settings.d/_1620_murano_policy.py \
    && /var/lib/kolla/venv/bin/python3 -c "import json, os; \
POLICY_FILES = {}; \
exec(open('/etc/openstack-dashboard/local_settings.d/_1620_murano_policy.py').read()); \
assert json.load(open(POLICY_FILES['murano']))['default'] == 'role:admin or role:member', POLICY_FILES" \
    && /var/lib/kolla/venv/bin/python3 -m compileall -q \
         /var/lib/kolla/venv/lib/python3*/site-packages/muranodashboard \
    && /var/lib/kolla/venv/bin/pip install --no-cache-dir pyflakes \
    && /var/lib/kolla/venv/bin/python3 /tmp/check-ui-plugin.py muranodashboard \
    && /var/lib/kolla/venv/bin/pip uninstall -y pyflakes \
    && rm -f /tmp/check-ui-plugin.py

RUN curl -fsSL -o /tmp/horizon-fix.patch \
        "https://github.com/fivetime/openstack-horizon/commit/${HORIZON_FIX_SHA}.patch" \
    && cd "$(echo /var/lib/kolla/venv/lib/python3.*/site-packages)" \
    # the base ships no release notes; tests are installed and patched too
    && git apply --verbose --exclude='releasenotes/*' /tmp/horizon-fix.patch \
    && grep -q '^def is_server_attachment' openstack_dashboard/api/cinder.py \
    && /var/lib/kolla/venv/bin/python3 -m compileall -q \
         openstack_dashboard/api openstack_dashboard/dashboards/project/volumes \
         openstack_dashboard/dashboards/admin/volumes \
    && rm -f /tmp/horizon-fix.patch

# The per-network internal DNS option, until upstream changes 1013445 (horizon)
# and 1013442 (openstacksdk) merge. openstacksdk drops the attributes it does
# not know, so the form needs both. The same for the metadata address on stateful
# IPv6 subnets, a fork-only option (feature/network-metadata-stateful-ipv6).
# 0003 is upstream change 1008545: without it the network quotas of a project
# can be neither seen nor changed. A patch that stops applying fails the build.
COPY horizon-kolla/patches/ /tmp/horizon-patches/
RUN cd "$(echo /var/lib/kolla/venv/lib/python3.*/site-packages)" \
    && git apply --verbose /tmp/horizon-patches/horizon/0001-network-internal-dns.patch \
    && git apply --verbose /tmp/horizon-patches/openstacksdk/0001-network-internal-dns.patch \
    && git apply --verbose /tmp/horizon-patches/horizon/0002-network-metadata-stateful-ipv6.patch \
    && git apply --verbose /tmp/horizon-patches/openstacksdk/0002-network-metadata-stateful-ipv6.patch \
    && git apply --verbose --exclude='releasenotes/*' /tmp/horizon-patches/horizon/0003-neutron-quota-names.patch \
    && grep -q '^def _quota_set' openstack_dashboard/api/neutron.py \
    && grep -q internal_dns openstack_dashboard/dashboards/project/networks/workflows.py \
    && grep -q is_internal_dns_enabled openstack/network/v2/network.py \
    && grep -q metadata_stateful_ipv6 openstack_dashboard/dashboards/project/networks/workflows.py \
    && grep -q is_metadata_stateful_ipv6_address openstack/network/v2/network.py \
    && /var/lib/kolla/venv/bin/python3 -m compileall -q \
         openstack_dashboard/dashboards/project/networks \
         openstack_dashboard/dashboards/admin/networks openstack/network/v2 \
         openstack_dashboard/api \
    && rm -rf /tmp/horizon-patches

# Horizon caches the HTML templates of all Angular panels as one fragment, in
# the default cache, under a key that names no version. With a memcached shared
# by the replicas, a pod of a new image compresses the templates of the old
# one; and once the fragment is rewritten, the pods of the other version look
# up a hash that their offline manifest lacks and answer 500
# (OfflineGenerationError). Keep it in the process: each one then reads the
# templates of its own image. Sessions stay in the shared cache. The snippet
# sorts after the one that sets CACHES (_9998 here).
RUN printf '%s\n' \
         '# Template fragments belong to this image, not to the shared cache.' \
         "CACHES = dict(CACHES, template_fragments={" \
         "    'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'," \
         "    'LOCATION': 'template-fragments'})" \
         "COMPRESS_CACHE_BACKEND = 'template_fragments'" \
         > /etc/openstack-dashboard/local_settings.d/_9999_template_fragments.py \
    && grep -q 'template_fragments' \
         /var/lib/kolla/venv/lib/python3*/site-packages/django/templatetags/cache.py \
    && /var/lib/kolla/venv/bin/python3 -c "CACHES = {'default': 1}; \
exec(open('/etc/openstack-dashboard/local_settings.d/_9999_template_fragments.py').read()); \
assert CACHES['default'] == 1 and COMPRESS_CACHE_BACKEND in CACHES, CACHES"
USER horizon
