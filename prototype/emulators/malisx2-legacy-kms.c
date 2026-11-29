// SPDX-License-Identifier: MIT
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <string.h>
#include <xf86drmMode.h>

drmModePropertyPtr drmModeGetProperty(int fd, uint32_t property_id)
{
    drmModePropertyPtr (*get_property)(int, uint32_t) =
        dlsym(RTLD_NEXT, "drmModeGetProperty");
    if (!get_property) {
        errno = ENOSYS;
        return NULL;
    }

    drmModePropertyPtr property = get_property(fd, property_id);
    /*
     * The RK3566 4.19 KMS accepts this property without waiting on the fence.
     * Reporting it as unavailable lets MaliSX2's WSI wait on a display worker
     * before submitting the flip.
     */
    if (property && strcmp(property->name, "IN_FENCE_FD") == 0) {
        drmModeFreeProperty(property);
        errno = ENOENT;
        return NULL;
    }
    return property;
}
