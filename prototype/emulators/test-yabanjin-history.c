/* Compile with gcc -std=gnu11 -Wall, then run in a disposable directory. */
#include <assert.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdio.h>
#include <unistd.h>
static unsigned char bios[524288], high[1048576], low[1048576];
static unsigned char *HighWram=high,*LowWram=low,*BiosRom=bios;
static int icache_shadow_page=-1, drc_bogus, slen=4;
static uint16_t *source;
static unsigned slave,calls;
static int sh2_recompile_block(unsigned pc) {
   assert(pc==0x6000001);
   calls++;
   slave=1;
   return 0;
}
#define YH_ROOT "cache"
#include "yabanjin-history.h"
static void record(const char *file) {
   yh_open(file);
   source=(uint16_t*)high;
   yh_record(0x6000001);
   yh_record(0x6000001);
   assert(yh.count==1);
   yh_close();
}
int main(void) {
   char tmp[]="/tmp/yh-XXXXXX";
   assert(mkdtemp(tmp) && !chdir(tmp));
   for (int i=0;i<3;i++) {
      char name[]="a";
      name[0]+=i;
      assert(!fclose(fopen(name,"wb")));
   }
   record("a");
   yh_open("a");
   assert(yh.loaded==1);
   yh_pending=1;
   high[0]=1;
   yh_tick();
   assert(!calls);
   high[0]=0;
   yh_tick(); yh_tick();
   assert(calls==1 && slave==0);
   yh_close();
   bios[0]++;
   yh_open("a");
   assert(!yh.loaded);
   bios[0]--;
   assert(!yh_ram(0x060ffffe,4) && !yh_ram(0x05000000,4));
   record("b");
   char bad[128];
   yh_open("b");
   snprintf(bad,sizeof bad,"%s/%s",YH_DIR,yh.file);
   FILE *f=fopen(bad,"r+b");
   assert(f && !fseek(f,-1,SEEK_END));
   int x=fgetc(f);
   assert(!fseek(f,-1,SEEK_END));
   fputc(x^1,f); fclose(f);
   yh_open("b"); assert(!yh.loaded);
   record("b");
   record("c");
   yh_open("c");
   int dir=open(YH_DIR,O_RDONLY|O_DIRECTORY);
   struct stat st;
   assert(!stat(bad,&st));
   assert(yh_room(dir,YH_LIMIT-st.st_blocks*512*2));
   assert(access(bad,F_OK)!=0);
   close(dir);
   yh_open("a"); assert(yh.loaded==1);
   assert(!unlinkat(AT_FDCWD,"a",0));
   assert(!unlink("b") && !unlink("c"));
   DIR *d=opendir(YH_DIR);
   struct dirent *e;
   while ((e=readdir(d))) if (e->d_name[0]!='.') unlinkat(dirfd(d),e->d_name,0);
   closedir(d);
   assert(!rmdir(YH_DIR) && !rmdir(YH_ROOT) && !chdir("/") && !rmdir(tmp));
}
