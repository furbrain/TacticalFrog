#!/bin/bash
# Install this release's systemd units and boot configuration. As root:
#   /opt/TacticalFrog/current/raspbian/install_system.sh [--restart]
# Run by bootstrap.sh, when the releases arrive (its tacticalfrog-await-releases), by tacticalfrog_update.py
# after an update, and by the disk image build, so units and config.txt always follow the installed release.
#  - every *.service in raspbian/ is linked into /etc/systemd/system, through /opt/TacticalFrog/current so
#    the links follow updates, and enabled as its [Install] WantedBy= says. Units without one (such as
#    tacticalfrog-update) are only linked. The links of units a release no longer has are removed.
#  - raspbian/config.txt becomes /boot/firmware/config.txt, where there is one (a Raspberry Pi). The first
#    time, the original is kept as config.txt.pre-tacticalfrog. A change takes effect at the next reboot.
#  - --restart restarts the enabled units, e.g. after an update
set -euo pipefail

release=/opt/TacticalFrog/current/raspbian
systemd_dir=/etc/systemd/system
boot_config=/boot/firmware/config.txt
restart=0
[ "${1:-}" != --restart ] || restart=1

[ "$(id -u)" = 0 ] || { echo "install_system.sh: run it as root" >&2; exit 1; }
[ -d "$release" ] || { echo "install_system.sh: no $release" >&2; exit 1; }

# remove a unit's links: its own, and those in the *.wants folders
unlink_unit() {
  rm -f "$systemd_dir/$1"
  find "$systemd_dir" -mindepth 2 -maxdepth 2 -path '*.wants/*' -name "$1" -type l -delete
}

# units from an earlier release that this one doesn't have
for link in "$systemd_dir"/*.service; do
  [ -L "$link" ] || continue
  case $(readlink "$link") in
    "$release"/*) [ -e "$release/$(basename "$link")" ] || { echo "removing $(basename "$link")"; unlink_unit "$(basename "$link")"; } ;;
  esac
done

enabled=()
for file in "$release"/*.service; do
  [ -e "$file" ] || continue
  unit=$(basename "$file")
  unlink_unit "$unit" # wants links are made afresh, in case WantedBy changed
  ln -sfn "$file" "$systemd_dir/$unit"
  targets=$(sed -n 's/^[[:space:]]*WantedBy=//p' "$file" | tr ' ' '\n' | grep . || true)
  for target in $targets; do
    install -d "$systemd_dir/$target.wants"
    ln -sfn "$systemd_dir/$unit" "$systemd_dir/$target.wants/$unit"
  done
  if [ -n "$targets" ]; then enabled+=("$unit"); fi
done
echo "units: ${enabled[*]}"

if [ -f "$boot_config" ] && [ -f "$release/config.txt" ]; then
  [ -e "$boot_config.pre-tacticalfrog" ] || cp "$boot_config" "$boot_config.pre-tacticalfrog"
  if ! cmp -s "$release/config.txt" "$boot_config"; then
    cp "$release/config.txt" "$boot_config.new"
    mv "$boot_config.new" "$boot_config"
    sync
    echo "$boot_config updated: it takes effect at the next reboot"
  fi
fi

systemctl daemon-reload
if [ "$restart" = 1 ] && [ "${#enabled[@]}" -gt 0 ]; then
  systemctl --no-block restart "${enabled[@]}"
fi
