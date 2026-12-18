#!/usr/bin/env bash
# Create the multi-arch tags of one job from the images this run pushed.
#
# The per-arch tags are shared by every run, so a run that overlaps this one
# can move them between our build and our merge. The digests cannot move.
set -euo pipefail

tier=$1 job=$2 release=$3 tag_bases=$4 archs=$5

dir=$(mktemp -d)
prefix="digest-${tier}-${job}-${release}"
gh run download "${GITHUB_RUN_ID}" -R "${GITHUB_REPOSITORY}" \
    --pattern "${prefix}-*" --dir "${dir}" || true

for tag_base in ${tag_bases}; do
    repo=${tag_base%:*}
    srcs=()
    for a in ${archs}; do
        f="${dir}/${prefix}-${a}/${a}"
        if [ ! -s "${f}" ]; then
            echo "::error::this run built no ${a} image of ${job} ${release}"
            exit 1
        fi
        srcs+=("${repo}@$(cat "${f}")")
    done

    # A run of an older commit must not take a tag back from a newer one.
    have=$(docker buildx imagetools inspect --raw "${tag_base}" 2>/dev/null \
        | python3 -c 'import json, sys
print(json.load(sys.stdin).get("annotations", {}).get(
    "org.opencontainers.image.revision", ""))' 2>/dev/null || true)
    if [ -n "${have}" ] && [ "${have}" != "${GITHUB_SHA}" ]; then
        status=$(gh api \
            "repos/${GITHUB_REPOSITORY}/compare/${GITHUB_SHA}...${have}" \
            -q .status 2>/dev/null || true)
        if [ "${status}" = "ahead" ]; then
            echo "::warning::${tag_base} was built from ${have}, newer than" \
                "this run's ${GITHUB_SHA}: left as it is"
            continue
        fi
    fi

    echo "::group::Merge ${tag_base}"
    echo "  sources: ${srcs[*]}"
    docker buildx imagetools create \
        --annotation "index:org.opencontainers.image.revision=${GITHUB_SHA}" \
        -t "${tag_base}" "${srcs[@]}"
    echo "::endgroup::"
done
