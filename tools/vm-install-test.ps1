# Pine OS install test in a VirtualBox VM (Windows host): boots the ISO, installs with the
# "Erase disk" choice and a test user, restarts with the ISO still inserted, signs in.
# Screenshots of every step go to D:\PineOS\vm\shots\<vm>-*.png
# Usage:  powershell -File tools\vm-install-test.ps1 -Vm PineOS-bios -Iso D:\PineOS\releases\pine-os-0.8-amd64.hybrid.iso
# Test account: user "testu", password "pinetest1" (test VMs only).
param([string]$Vm, [string]$Iso, [string]$Step = "all")
$vb = "C:\Program Files\Oracle\VirtualBox\VBoxManage.exe"
$shots = "D:\PineOS\vm\shots"
New-Item -ItemType Directory -Force $shots | Out-Null

function key($codes) { & $vb controlvm $Vm keyboardputscancode $codes.Split(' '); Start-Sleep -Milliseconds 800 }
function typetext($text) { foreach ($ch in $text.ToCharArray()) { & $vb controlvm $Vm keyboardputstring "$ch"; Start-Sleep -Milliseconds 200 } }
function shot($name) { & $vb controlvm $Vm screenshotpng "$shots\$Vm-$name.png" }
$NEXT = "38 31 b1 b8"; $TAB = "0f 8f"; $ENTER = "1c 9c"; $SPACE = "39 b9"

if ($Step -in "all", "install") {
    & $vb storageattach $Vm --storagectl SATA --port 1 --device 0 --type dvddrive --medium $Iso
    & $vb startvm $Vm --type headless
    Start-Sleep 12; shot "1-bootmenu"
    key $ENTER; Start-Sleep 85; shot "2-welcome"
    key $NEXT; Start-Sleep 4; key $NEXT; Start-Sleep 4; key $NEXT; Start-Sleep 6
    key $TAB; key $TAB; key $TAB; shot "3-partitions"
}
if ($Step -in "all", "erase") {
    key $SPACE; Start-Sleep 3; key $NEXT; Start-Sleep 8
    typetext "Test User"; key $TAB; key $TAB; key $TAB; typetext "pinetest1"; key $TAB; typetext "pinetest1"
    Start-Sleep 2; shot "4-users"
    key $NEXT; Start-Sleep 4; shot "5-summary"
    key "38 17 97 b8"; Start-Sleep 3; key $ENTER          # Install, then "Install Now"
    Start-Sleep 40; shot "6-installing"
    Start-Sleep 420; shot "7-finished"
}
if ($Step -in "all", "restart") {
    key "38 20 a0 b8"                                      # Done: restart, USB still inserted
    Start-Sleep 8; shot "8-after-restart"
    Start-Sleep 70; shot "9-login"
    typetext "testu"; key $ENTER; Start-Sleep 3; typetext "pinetest1"; key $ENTER
    Start-Sleep 35; shot "10-desktop"
}

