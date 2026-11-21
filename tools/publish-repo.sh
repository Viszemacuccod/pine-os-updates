#!/bin/bash
# Publish the Pine update repository (repo/, made by tools/build-pine-debs.sh --repo) on
# GitHub Pages: the files go to the GitHub repository PINE_REPO_GIT (tools/pine-repo.conf),
# whose Pages site is PINE_REPO_URL.
#
#   tools/build-pine-debs.sh --repo && tools/publish-repo.sh
# Needs git and a GitHub login on this computer (gh auth login).
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=/dev/null
. "$ROOT/tools/pine-repo.conf"
[ -n "$PINE_REPO_GIT" ] || { echo "Set PINE_REPO_GIT in tools/pine-repo.conf"; exit 1; }
[ -f "$ROOT/repo/dists/pine/InRelease" ] || { echo "No repository yet: run tools/build-pine-debs.sh --repo"; exit 1; }
V=$(head -n 1 "$ROOT/VERSION" | tr -d '\r' | sed 's/^ *//; s/ *$//')   # e.g. "0.8.7 stable"
PAGES="$ROOT/build/pages"

if [ -d "$PAGES/.git" ]; then
    git -C "$PAGES" pull -q --ff-only
else
    rm -rf "$PAGES"
    git clone -q "$PINE_REPO_GIT" "$PAGES"
fi

# The repository as apt reads it (reprepro's own db/ and conf/ stay here)
rm -rf "$PAGES/dists" "$PAGES/pool"
cp -r "$ROOT/repo/dists" "$ROOT/repo/pool" "$PAGES/"
cp "$ROOT/repo/pine-archive-keyring.gpg" "$PAGES/"
touch "$PAGES/.nojekyll"                       # serve the files as they are
cat > "$PAGES/README.md" <<EOF
# Pine OS updates

The apt repository Pine OS gets its updates from (Settings > Pine Update).
Latest Pine OS version: **$V**

Installed Pine OS systems already list it. By hand (\`/etc/apt/sources.list.d/pine.sources\`):

\`\`\`
Types: deb
URIs: ${PINE_REPO_URL}
Suites: pine
Components: main
Signed-By: /usr/share/keyrings/pine-archive-keyring.gpg
\`\`\`

The signing key: [pine-archive-keyring.gpg](pine-archive-keyring.gpg)
(fingerprint \`${PINE_REPO_KEY}\`).
EOF

cd "$PAGES"
# Commits in the public repository carry GitHub's private "noreply" address, not a real one
if [ -z "$(git config user.email)" ] && command -v gh >/dev/null; then
    login=$(gh api user --jq .login) && id=$(gh api user --jq .id) &&
        git config user.name "$login" && git config user.email "$id+$login@users.noreply.github.com"
fi
git add -A
if git diff --cached --quiet; then
    echo "Nothing new to publish"
    exit 0
fi
git commit -q -m "Pine OS $V"
git push -q
echo "Published Pine OS $V: $PINE_REPO_URL (GitHub Pages updates it within a minute or two)"
