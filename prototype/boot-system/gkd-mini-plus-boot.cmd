if test "${board}" != "odroid-m1" || test "${devtype}" != "mmc" || test "${devnum}" != "1"; then
    exit
fi
echo "plumOS RK3566: GKD mini PLUS"
setenv boot_extlinux false
if load mmc ${devnum}:3 ${ramdisk_addr_r} /plumos-mini-plus/initrd.gz; then
    setenv mini_initrd_size ${filesize}
    if load mmc ${devnum}:3 ${kernel_addr_r} /plumos-mini-plus/Image; then
        setenv mini_dtb_root /dtbs/4.19.193-51-rockchip-gb2c01b3d79f2/rockchip
        if load mmc ${devnum}:3 ${fdt_addr_r} ${mini_dtb_root}/rk3566-gkdmini-pro.dtb; then
            fdt addr ${fdt_addr_r}
            fdt resize 65536
            setenv mini_overlay_addr 0x02000000
            for overlay in ${mini_dtb_root}/overlay/rk3568-fiq-debugger-uart2m0.dtbo ${mini_dtb_root}/overlay/rk3568-disable-npu.dtbo /overlay-user/mini-plus-sd1-sdr104.dtbo /overlay-user/gkd-menu-key.dtbo; do
                if load mmc ${devnum}:3 ${mini_overlay_addr} ${overlay}; then
                    if fdt apply ${mini_overlay_addr}; then
                        echo "Applied ${overlay}"
                    else
                        exit
                    fi
                else
                    exit
                fi
            done
            setenv bootargs "console=ttyFIQ0 rootwait rw rootfstype=ext4 panic=10 consoleblank=0 loglevel=7 cgroup_enable=cpuset cgroup_memory=1 cgroup_enable=memory swapaccount=1"
            booti ${kernel_addr_r} ${ramdisk_addr_r}:${mini_initrd_size} ${fdt_addr_r}
        fi
    fi
fi
echo "plumOS RK3566: could not start GKD mini PLUS kernel"
