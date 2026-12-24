// Unit tests for the load-only selector repair. Use the upstream field widths.
#include <assert.h>
#include <stdint.h>
typedef uint8_t u8;
#define MAX_SELECTORS 24
#define MAX_BLOCKS 200
#define CDB_DATATRANSTYPE_GETDELSECTOR 2

typedef struct {
    void *block[MAX_BLOCKS];
    u8 blocknum[MAX_BLOCKS], numblocks;
} partition_struct;
static struct {
    partition_struct partition[MAX_SELECTORS];
    int datatranstype;
    u8 datatranspartitionnum;
    uint16_t datatranssectpos, datasectstotrans;
} area, *Cs2Area = &area;

#include "yabanjin-cd-restore.h"

static void check(u8 saved, u8 expected)
{
    area.datatranspartitionnum = saved;
    Cs2RestoreSelector();
    assert(area.datatranspartitionnum == expected);
}

int main(void)
{
    partition_struct *p = &area.partition[15];
    area.datasectstotrans = p->numblocks = 14;
    for (unsigned i = 0; i < 14; ++i) {
        p->blocknum[i] = i;
        p->block[i] = p;
    }
    check(0, 0); // Ordinary Get Sector Data must not be changed.
    area.datatranstype = CDB_DATATRANSTYPE_GETDELSECTOR;
    check(0, 15);
    check(15, 15);
    area.partition[12] = *p;
    check(0, 0xff); // Ambiguous.
    check(12, 12);
    check(15, 15);
    p->blocknum[13] = 0xff;
    check(0, 12);
    area.partition[12].block[13] = 0;
    check(0, 0xff);
    area.datatranssectpos = 1;
    area.datasectstotrans = 12;
    check(0, 0xff);
    p->numblocks = 12;
    check(0, 12);
    area.datasectstotrans = 0;
    check(0, 0xff);
    area.datatranssectpos = area.datasectstotrans = UINT16_MAX;
    check(0, 0xff);
}
