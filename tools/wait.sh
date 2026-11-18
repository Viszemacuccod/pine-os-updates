#!/bin/bash
# Waits for the build service to finish, then prints the result.
DISTRO="$(cd "$(dirname "$0")/../distro" && pwd)"
while [ "$(systemctl show -p SubState --value distro-build)" = running ]; do sleep 30; done
echo "RESULT=$(systemctl show -p Result --value distro-build) EXIT=$(systemctl show -p ExecMainStatus --value distro-build)"
ls -lh "$DISTRO"/*.iso 2>/dev/null
grep -nE '^(E:|W: Couldn|.*Unable to locate|.*error:)' "$DISTRO/build.log" | head -20
tail -n 15 "$DISTRO/build.log"
