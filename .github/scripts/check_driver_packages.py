#!/usr/bin/env python3
"""Check that each service image lists the fork's database and Kafka drivers.

Each OpenStack service that uses oslo.db / SQLAlchemy needs psycopg2-binary
to talk to PostgreSQL (alongside the bundled MySQL driver) and cryptography
to complete MySQL 8 / Percona XtraDB caching_sha2_password authentication,
and each service using oslo.messaging needs confluent-kafka. The images
list their python packages in their Dockerfiles, as upstream does; this
check scans each service's upstream requirements at the release ref and
fails when a Dockerfile's list lacks a driver its service needs, so a new
service or a new dependency cannot ship an image without it.

Why the drivers are needed at all: MySQL 8 and Percona XtraDB default to
caching_sha2_password. That auth method has a fast path (server-side hash
cache hit) which needs nothing extra, and a full path (cache miss) which
must send the password either over TLS or RSA-encrypted. Without TLS on the
DB connection the RSA branch runs, and PyMySQL's sha2_rsa_encrypt() raises
  RuntimeError: 'cryptography' package is required for
  sha256_password or caching_sha2_password auth methods
A cache hit masks it: a service works until the server's cache entry for
its user goes away (PXC restart, user recreated), and then every connection
fails at once while the pods still look healthy. Without confluent-kafka
the oslo.messaging kafka driver fails to load (DriverLoadFailure).

Failure mode: fail-fast. If any service's requirements cannot be fetched,
the script exits non-zero and the workflow fails before any build. The
daily cron retries the next day.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import re
import sys
import tomllib
import urllib.error
import urllib.request
from pathlib import Path

# Top-level dirs that do NOT correspond to OpenStack service projects.
# We skip these when auto-discovering services.
SKIP_DIRS = {
    "base",
    "venv_builder",
    "libvirt",
    "fluentd",
    "nagios",
    "mariadb",
    "node-problem-detector",
    "prometheus-webhook-snmp",
    "ceph-config-helper",
    "ceph-daemon",
    "ceph-osd",
    "ceph-utility",
    "tempest",  # tempest is a test runner, not a deploy target needing PG/Kafka
}

# Extra dirs that have Dockerfile but are fork-only or non-Python:
SKIP_DIRS_FORK = {
    "ovn",
    "openvswitch",
    "ovn-bgp-agent",
    "percona-timescaledb",
}

ARG_REPO_RE = re.compile(
    r"^ARG\s+(\w+)_REPO\s*=\s*(https?://(?:opendev\.org|github\.com)/openstack/\S+)",
    re.MULTILINE,
)

OSLO_DB_RE = re.compile(r"^(SQLAlchemy|oslo\.db)\b", re.MULTILINE | re.IGNORECASE)
OSLO_MESSAGING_RE = re.compile(r"^oslo\.messaging\b", re.MULTILINE | re.IGNORECASE)

# The python package list each Dockerfile writes with a heredoc.
PYTHON_LIST_RE = re.compile(
    r"^COPY <<EOF /etc/image_info/python_packages\.txt\n(.*?)^EOF$",
    re.MULTILINE | re.DOTALL,
)
PG_DRIVERS = ("psycopg2-binary", "cryptography")
KAFKA_DRIVERS = ("confluent-kafka",)


def discover_services(repo_root: Path) -> list[tuple[str, list[str]]]:
    """Return (service_dir, [repo_url, ...]) tuples.

    Auto-discovers each top-level dir with a Dockerfile, skipping foundation
    images and non-OpenStack components. For each candidate, collects every
    ``ARG <PREFIX>_REPO=https://(opendev|github)/openstack/<proj>`` entry --
    a service may depend on multiple OpenStack projects (e.g. skyline
    composes skyline-apiserver + skyline-console; nova references nova,
    novnc, spice).
    """
    services: list[tuple[str, list[str]]] = []
    for child in sorted(repo_root.iterdir()):
        if not child.is_dir():
            continue
        if child.name in SKIP_DIRS or child.name in SKIP_DIRS_FORK:
            continue
        dockerfile = child / "Dockerfile"
        if not dockerfile.is_file():
            continue
        content = dockerfile.read_text(encoding="utf-8", errors="replace")
        repos: list[str] = []
        for m in ARG_REPO_RE.finditer(content):
            url = m.group(2).rstrip("/").removesuffix(".git")
            # Normalise github.com -> opendev.org for raw fetch (canonical)
            url = url.replace("github.com/openstack/", "opendev.org/openstack/")
            if url not in repos:
                repos.append(url)
        if not repos:
            sys.stderr.write(
                f"skip {child.name}: no OpenStack _REPO ARG found\n"
            )
            continue
        services.append((child.name, repos))
    return services


def _fetch(url: str, timeout: int) -> str:
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_requirements(repo_url: str, ref: str, timeout: int = 30) -> str:
    """Return the runtime requirements, one per line.

    Projects are moving their runtime dependencies out of requirements.txt
    and into PEP 621 metadata -- python-openstackclient's master did so and
    404s here -- so fall back to pyproject.toml and flatten [project]
    dependencies into the shape the oslo regexes expect. A pyproject that
    declares dependencies dynamically states nothing, so it is reported as
    absent rather than as a project with no dependencies at all.
    """
    base = f"{repo_url}/raw/branch/{ref}"
    try:
        return _fetch(f"{base}/requirements.txt", timeout)
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    url = f"{base}/pyproject.toml"
    deps = (
        tomllib.loads(_fetch(url, timeout)).get("project", {}).get("dependencies")
    )
    if not deps:
        raise urllib.error.HTTPError(
            url, 404, "pyproject.toml declares no static dependencies", {}, None
        )
    return "\n".join(deps)


def scan_service(
    service: str, repos: list[str], ref: str
) -> tuple[str, bool, bool]:
    """Scan every backing OpenStack project for oslo.db / oslo.messaging.

    A service is flagged as needing the driver if ANY of its backing
    projects pulls in the corresponding oslo lib. Missing requirements.txt
    on a sub-project (e.g. skyline-console is JS-only) is not fatal --
    that project simply contributes nothing to the union.
    """
    needs_pg = False
    needs_kafka = False
    fetched_any = False
    last_error: Exception | None = None
    for repo_url in repos:
        try:
            content = fetch_requirements(repo_url, ref)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                # Sub-project may not have requirements.txt (e.g. JS-only)
                last_error = e
                continue
            raise
        fetched_any = True
        if OSLO_DB_RE.search(content):
            needs_pg = True
        if OSLO_MESSAGING_RE.search(content):
            needs_kafka = True
    if not fetched_any:
        # Every backing repo 404'd -- treat as fatal so the check fails
        # rather than silently passing a service it could not scan.
        raise RuntimeError(
            f"{service}: no requirements.txt found in any backing repo "
            f"({repos}) -- last error: {last_error}"
        )
    return service, needs_pg, needs_kafka


def explicit_python_list(dockerfile: Path) -> set[str] | None:
    """Return the heredoc python package list, or None if there is none."""
    m = PYTHON_LIST_RE.search(
        dockerfile.read_text(encoding="utf-8", errors="replace")
    )
    if m is None:
        return None
    return {
        line.strip().lower()
        for line in m.group(1).splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }


def check_explicit_lists(
    repo_root: Path, pg_services: list[str], kafka_services: list[str]
) -> list[str]:
    """Return one message per driver missing from a service's list."""
    problems: list[str] = []
    for svc in sorted(set(pg_services) | set(kafka_services)):
        listed = explicit_python_list(repo_root / svc / "Dockerfile")
        if listed is None:
            problems.append(
                f"{svc}/Dockerfile: no /etc/image_info/python_packages.txt "
                "heredoc to check"
            )
            continue
        wanted: list[str] = []
        if svc in pg_services:
            wanted += PG_DRIVERS
        if svc in kafka_services:
            wanted += KAFKA_DRIVERS
        for pkg in wanted:
            if pkg not in listed:
                problems.append(
                    f"{svc}/Dockerfile: {pkg} missing from "
                    "/etc/image_info/python_packages.txt"
                )
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    ap.add_argument("--repo-root", type=Path, default=Path("."))
    ap.add_argument("--release", required=True,
                    help="Git ref to fetch requirements.txt against "
                         "(e.g. 'stable/2026.1' or 'master')")
    ap.add_argument("--max-workers", type=int, default=8)
    args = ap.parse_args()

    services = discover_services(args.repo_root)
    if not services:
        sys.stderr.write("error: no services discovered\n")
        return 1

    print(f"Discovered {len(services)} services to scan against {args.release}",
          file=sys.stderr)

    pg_services: list[str] = []
    kafka_services: list[str] = []
    failures: list[tuple[str, Exception]] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.max_workers) as ex:
        futures = {
            ex.submit(scan_service, svc, repos, args.release): svc
            for svc, repos in services
        }
        for fut in concurrent.futures.as_completed(futures):
            svc = futures[fut]
            try:
                _, needs_pg, needs_kafka = fut.result()
            except Exception as e:
                failures.append((svc, e))
                continue
            if needs_pg:
                pg_services.append(svc)
            if needs_kafka:
                kafka_services.append(svc)
            print(
                f"  {svc:30s} pg={'Y' if needs_pg else '.'} "
                f"kafka={'Y' if needs_kafka else '.'}",
                file=sys.stderr,
            )

    if failures:
        sys.stderr.write("\nERROR: failed to fetch requirements.txt for:\n")
        for svc, e in failures:
            sys.stderr.write(f"  {svc}: {e}\n")
        sys.stderr.write(
            "\nThis is likely a transient opendev.org issue. The next daily\n"
            "cron will retry.\n"
        )
        return 1

    problems = check_explicit_lists(args.repo_root, pg_services, kafka_services)
    if problems:
        sys.stderr.write("\nERROR: add the drivers to the Dockerfile lists:\n")
        for p in problems:
            sys.stderr.write(f"  {p}\n")
        return 1

    print(
        f"\nAll lists have their drivers ({len(pg_services)} pg, "
        f"{len(kafka_services)} kafka) for {args.release}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
