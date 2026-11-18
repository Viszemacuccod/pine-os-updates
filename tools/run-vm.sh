#!/bin/bash
# Boot a Pine OS ISO in QEMU (UEFI by default, "bios" as 2nd arg for legacy boot).
# Usage: tools/run-vm.sh [path/to.iso] [uefi|bios]
ISO="${1:-$(ls -t "$(dirname "$0")"/../distro/*.iso 2>/dev/null | head -1)}"
[ -f "$ISO" ] || { echo "Nincs ISO. Add meg: tools/run-vm.sh /utvonal/pine-os.iso"; exit 1; }
DISK="$(dirname "$0")/../vm-disk.qcow2"
[ -f "$DISK" ] || qemu-img create -f qcow2 "$DISK" 30G
FW=()
if [ "${2:-uefi}" = uefi ]; then
    VARS="$(dirname "$0")/../vm-ovmf-vars.fd"
    [ -f "$VARS" ] || cp /usr/share/OVMF/OVMF_VARS_4M.fd "$VARS"
    FW=(-drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd
        -drive if=pflash,format=raw,file="$VARS")
fi
exec qemu-system-x86_64 -enable-kvm -cpu host -smp 4 -m 4096 "${FW[@]}" \
    -drive file="$DISK",if=virtio -cdrom "$ISO" -boot menu=on \
    -device virtio-vga-gl -display gtk,gl=on -audiodev pipewire,id=a -device intel-hda -device hda-duplex,audiodev=a \
    -nic user,model=virtio-net-pci
