// SPDX-License-Identifier: MIT
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <stdlib.h>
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

drmModePlaneResPtr drmModeGetPlaneResources(int fd)
{
    drmModePlaneResPtr (*get_planes)(int) =
        dlsym(RTLD_NEXT, "drmModeGetPlaneResources");
    if (!get_planes) {
        errno = ENOSYS;
        return NULL;
    }

    drmModePlaneResPtr planes = get_planes(fd);
    if (!planes || !getenv("PLUMOS_GKD_MALISX2_PRIMARY_PLANE"))
        return planes;

    /*
     * The GKD Bubble kernel advertises every primary plane for VP0.
     * With no active framebuffer, the display WSI normally picks the
     * last candidate, which underruns on the internal DSI connector.
     * Expose the first primary plane, used by the native DRM scanout.
     */
    for (uint32_t i = 0; i < planes->count_planes; i++) {
        drmModeObjectPropertiesPtr props =
            drmModeObjectGetProperties(fd, planes->planes[i], DRM_MODE_OBJECT_PLANE);
        if (!props)
            continue;
        int primary = 0;
        for (uint32_t p = 0; p < props->count_props; p++) {
            drmModePropertyPtr property = drmModeGetProperty(fd, props->props[p]);
            if (!property)
                continue;
            if (!strcmp(property->name, "type"))
                primary = props->prop_values[p] == DRM_PLANE_TYPE_PRIMARY;
            drmModeFreeProperty(property);
        }
        drmModeFreeObjectProperties(props);
        if (primary) {
            planes->planes[0] = planes->planes[i];
            planes->count_planes = 1;
            break;
        }
    }
    return planes;
}
