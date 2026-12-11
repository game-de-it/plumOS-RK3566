# The pinned GameKiddy U-Boot uses this board name and sets hdmi_detect.
if test "${board}" != "odroid-m1" || test "${devtype}" != "mmc" || test "${devnum}" != "1"; then
    exit
fi
if test "${hdmi_detect}" != "yes" && test "${hdmi_detect}" != "no"; then
    exit
fi

echo "plumOS GKD: vendor U-Boot, common SD layout"
# Keep the vendor firmware from trying the other boards' kernel if loading fails.
setenv boot_extlinux false
setenv gkd_dtb lcd.dtb
if test "${hdmi_detect}" = "yes"; then
    setenv gkd_dtb hdmi.dtb
fi
if load mmc ${devnum}:3 ${ramdisk_addr_r} /plumos-gkd/initrd.gz; then
    setenv gkd_initrd_size ${filesize}
    if load mmc ${devnum}:3 ${kernel_addr_r} /plumos-gkd/Image; then
        if load mmc ${devnum}:3 ${fdt_addr_r} /plumos-gkd/${gkd_dtb}; then
            setenv bootargs "console=ttyFIQ0 rootwait rw rootfstype=ext4 panic=10 consoleblank=0 loglevel=7 cgroup_enable=cpuset cgroup_memory=1 cgroup_enable=memory swapaccount=1"
            booti ${kernel_addr_r} ${ramdisk_addr_r}:${gkd_initrd_size} ${fdt_addr_r}
        fi
    fi
fi
echo "plumOS GKD: could not start the vendor kernel"
