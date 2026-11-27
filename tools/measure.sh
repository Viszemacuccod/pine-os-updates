#!/bin/sh
# Pine OS: boot time, idle memory and how many programs get started while idle.
# Run inside a signed-in Pine OS, a few minutes after sign-in, and leave the computer alone:
#   sh measure.sh > measure.txt
echo "== boot"
systemd-analyze
systemd-analyze blame | head -n 12
echo "== memory (MB)"
free -m
echo "== your biggest programs (PSS, MB)"
for d in /proc/[0-9]*; do
    [ -O "$d" ] || continue
    kb=$(awk '/^Pss:/ {print $2}' "$d/smaps_rollup" 2>/dev/null)
    [ -n "$kb" ] || continue
    echo "$((kb / 1024)) $(tr '\0' ' ' < "$d/cmdline" | cut -c1-90)"
done | sort -rn | head -n 20
echo "== programs started in 60 idle seconds (whole system)"
a=$(awk '/^processes/ {print $2}' /proc/stat)
sleep 60
b=$(awk '/^processes/ {print $2}' /proc/stat)
echo $((b - a))
