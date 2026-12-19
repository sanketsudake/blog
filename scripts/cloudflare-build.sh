#!/usr/bin/env bash
# Cloudflare Workers Builds entrypoint for the Hugo site.
#
# Wired up in: Workers project -> Settings -> Build -> Build command:
#   bash scripts/cloudflare-build.sh
#
# Production (master) builds use the baseURL from config/_default/hugo.toml
# (https://ssudake.com/) and run with `-e production`, which layers in
# config/production/hugo.toml — the only place the Google Analytics ID
# is configured. Preview builds on every other branch run with `-e
# preview`, which has no overlay directory, so GA is never injected
# into preview HTML and analytics stays clean of *.workers.dev traffic.
#
# Previews also override baseURL with the per-branch *.workers.dev URL
# so asset references and Hugo's SRI integrity hashes resolve
# same-origin — otherwise the preview HTML points at ssudake.com for
# its CSS/JS, fails SRI's CORS check, and renders unstyled.
#
# Workers Builds doesn't inject a deployment-URL env var (Pages exposed
# CF_PAGES_URL; Workers Builds only gives us WORKERS_CI_BRANCH and
# WORKERS_CI_COMMIT_SHA), so we construct the URL from the branch name.
# The slug transform (lowercase + non-alphanumeric -> '-') matches
# Cloudflare's own subdomain sanitization, so 'feature/auth' becomes
# 'feature-auth' and lines up with the actual preview hostname.

set -euo pipefail

PRODUCTION_BRANCH="master"
WORKER_NAME="ssudake-blog"
ACCOUNT_SUBDOMAIN="sanketsudake"

# The Workers build image installs tools before this command runs. Use the
# versions in this checkout even when the image has different defaults.
go_version=$(awk '$1 == "go" {print $2; exit}' go.mod)
export GOTOOLCHAIN="go${go_version:?Missing go directive in go.mod}"
go version

# Workers and the manual Pages build both use Linux x86-64 runners.
version=0.172.4
if [[ "$(uname -sm)" == "Linux x86_64" && "$(hugo version 2>/dev/null || true)" != "hugo v${version}"[-+\ ]* ]]; then
    tools=$(mktemp -d)
    trap 'rm -rf "$tools"' EXIT
    archive="hugo_${version}_linux-amd64.tar.gz"
    curl -fsSL --retry 3 "https://github.com/gohugoio/hugo/releases/download/v$version/$archive" -o "$tools/$archive"
    echo "e7a5c3373338eea0dad89f13a612ea2885cf60b25d72f33ce772f4a6f9a82a14  $tools/$archive" | sha256sum -c -
    tar -xzf "$tools/$archive" -C "$tools" hugo
    export PATH="$tools:$PATH"
fi

if [ "${WORKERS_CI_BRANCH:-}" = "$PRODUCTION_BRANCH" ]; then
    hugo --gc --minify -e production
else
    slug=$(printf '%s' "${WORKERS_CI_BRANCH:-local}" | tr '[:upper:]' '[:lower:]' | tr -c 'a-z0-9' '-')
    preview_url="https://${slug}-${WORKER_NAME}.${ACCOUNT_SUBDOMAIN}.workers.dev/"
    echo "Preview build for branch '${WORKERS_CI_BRANCH:-local}' -> baseURL ${preview_url}"
    hugo --gc --minify -e preview --baseURL "$preview_url"
fi
