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
# (the pool keeps every older version: Settings > Pine Update > Older versions installs them)
rm -rf "$PAGES/dists"
mkdir -p "$PAGES/pool"
cp -r "$ROOT/repo/dists" "$PAGES/"
cp -rp "$ROOT/repo/pool/." "$PAGES/pool/"
# versions.json: every version in the pool with its checksum, signed with the archive key (versions.json.asc);
# the update helper (pine-apt downgrade) checks the signature and the checksum before it installs one
python3 - "$PAGES" <<'PY'
import hashlib, json, os, subprocess, sys, datetime
root = sys.argv[1]
out = []
for d, _dirs, files in os.walk(os.path.join(root, "pool")):
    for f in files:
        if not (f.startswith("pine-desktop_") and f.endswith("_all.deb")):
            continue
        path = os.path.join(d, f)
        field = lambda k: subprocess.run(["dpkg-deb", "-f", path, k], capture_output=True, text=True).stdout.strip()
        name = field("Pine-Version-Name") or field("Version")
        out.append({"version": field("Version"), "name": "-".join(name.split()),
                    "file": os.path.relpath(path, root).replace(os.sep, "/"),
                    "sha256": hashlib.sha256(open(path, "rb").read()).hexdigest(), "size": os.path.getsize(path),
                    "date": datetime.date.fromtimestamp(os.path.getmtime(path)).isoformat()})
out.sort(key=lambda e: e["version"])
with open(os.path.join(root, "versions.json"), "w") as f:
    json.dump({"versions": out}, f, indent=1)
print("versions:", ", ".join(e["version"] for e in out))
PY
rm -f "$PAGES/versions.json.asc"
gpg --batch --yes --local-user "$PINE_REPO_KEY" --armor --detach-sign -o "$PAGES/versions.json.asc" "$PAGES/versions.json"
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
