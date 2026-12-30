#!/bin/bash
# Pass the prepared src/frontend directory used by build-frontend-docker.sh.
# The synthetic registration exists only inside the disposable container.
set -euo pipefail
src=$(cd "${1:?prepared frontend sources}" && pwd)
docker run --rm -i --network=none --platform linux/arm64 \
    -v "$src:/src:ro" plumos-rk3566-bubble-tools:ec81d42 bash -se <<'TEST'
mkdir -p /tmp/fe/apps/muse/app /storage/.muse-rgb30/state
cd /tmp/fe
touch apps/muse/app/launch
chmod +x apps/muse/app/launch
echo '{"apps":[{"id":"muse","menu":"apps","launch_profile":"shell:$PLUMOS_ROOT/apps/muse/app/launch","visible":true}]}' >apps.json
cat >test.c <<'C'
#include <assert.h>
#define main controller_main
#include "plumos_controller_ui.c"
#undef main

static struct ui_state u;
static struct rom_entry rom;

static void check(const char *path,int visible) {
    open_core_select_screen(&u,"gb",path);
    assert(!!u.core_muse.id[0]==visible);
    assert(core_menu_rows(&u)==(visible?5:4));
    move_core_menu_cursor(&u,-1);
    assert(u.core_menu_cursor==(visible?CORE_MENU_ROW_MUSE:CORE_MENU_ROW_CPU_FREQ));
    move_core_menu_cursor(&u,1);
    assert(u.core_menu_cursor==CORE_MENU_ROW_PROFILE);
    assert(load_apps_menu_entries(&u));
    assert(u.menu_count==1 && !strcmp(u.menu_entries[0].id,"muse"));
}

int main(void) {
    const char *token="/storage/.muse-rgb30/state/sdk_token";
    strcpy(u.plumos_root,"/tmp/fe");
    strcpy(u.apps_path,"/tmp/fe/apps.json");
    u.rom_entries=&rom;
    u.rom_count=1;
    strcpy(rom.title,"Test");
    strcpy(rom.relative_path,"Test.gb");
    check("Test.gb",0);
    FILE *f=fopen(token,"w");
    assert(f);
    check("Test.gb",0);
    fputs("fixture",f);
    fclose(f);
    check("Test.gb",1);
    check(NULL,0);
    rom.is_navigation_directory=1;
    check("Test.gb",0);
    rom.is_navigation_directory=0;
    check("Test.gb",1);
    assert(!unlink(token));
    check("Test.gb",0);
    puts("PASS: ROM menu, cursor, Apps, registration and removal");
    return 0;
}
C
cc -I/src -D_GNU_SOURCE -DPLUMOS_BUBBLE_INPUT=1 -std=gnu99 -O1 test.c -lm -o test
./test
TEST
