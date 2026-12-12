# Both GKD firmwares report odroid-m1. Leave Bubble's HDMI path untouched.
if test "${board}" = "odroid-m1" && test "${devtype}" = "mmc" && test "${devnum}" = "1" && test -z "${hdmi_detect}"; then
    setenv boot_extlinux false
    # The running vendor control tree drops the FIT model suffix "-1".
    setenv mini_model
    if test -n "${fdtcontroladdr}" && fdt addr ${fdtcontroladdr} && fdt get value mini_model / model; then
        if test "${mini_model}" = "GameKiddy GKDmini PRO UBOOT" || test "${mini_model}" = "GameKiddy GKDmini PRO UBOOT-1"; then
# INSERT_MINI_BOOT
        fi
    fi
    exit
fi
