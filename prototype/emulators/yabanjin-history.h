/* Included in the pinned AArch64 recompiler. Store hints, never native code. */
#include <sys/file.h>
#include <sys/stat.h>
#include <dirent.h>
#include <unistd.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#define YH_FN __attribute__((no_profile_instrument_function))
#ifndef YH_ROOT
#define YH_ROOT "/storage/user/cache"
#endif
#define YH_DIR YH_ROOT "/yabanjin"
#ifndef YH_LIMIT
#define YH_LIMIT (512ULL * 1024 * 1024)
#endif
#define YH_MAX 65536
#define YH_MAGIC 0x31484a59u
typedef struct { uint32_t pc, size, hash; } YHint;
typedef struct { uint32_t magic, count, uses, checksum; uint64_t key; } YHeader;
static struct {
   char file[32];
   YHeader header;
   YHint list[YH_MAX];
   uint32_t slots[YH_MAX*2], count, loaded, cursor, compiled;
   unsigned char done[YH_MAX];
   int warming, restored;
} yh;
int yh_pending;

YH_FN static uint64_t yh_hash(uint64_t h, const void *buf, size_t n)
{
   const unsigned char *p = buf;
   while (n--) h = (h ^ *p++) * 1099511628211ULL;
   return h;
}
YH_FN static unsigned char *yh_ram(uint32_t pc, unsigned n)
{
   uint32_t a = pc & ~0x20000001u, off = a & 0xfffff;
   if (!n || (n & 1) || n > 8192 || off+n > 1048576) return NULL;
   if (a >= 0x6000000 && a < 0x6100000 && icache_shadow_page < 0 && HighWram)
      return (unsigned char *)HighWram + off;
   if (a >= 0x200000 && a < 0x300000 && LowWram)
      return (unsigned char *)LowWram + off;
   return NULL;
}
YH_FN static void yh_add(YHint h, int seen)
{
   unsigned i = (h.pc*2654435761u ^ h.hash ^ h.size) % (2*YH_MAX);
   while (yh.slots[i]) {
      unsigned j = yh.slots[i]-1;
      if (!memcmp(&yh.list[j], &h, sizeof h)) {
         if (seen) yh.done[j] = 1;
         return;
      }
      i = (i+1) % (2*YH_MAX);
   }
   if (yh.count == YH_MAX) return;
   yh.list[yh.count] = h;
   yh.done[yh.count] = seen;
   yh.slots[i] = ++yh.count;
}
YH_FN static void yh_record(unsigned pc)
{
   if (!yh.file[0] || yh.warming || drc_bogus || !source || slen <= 0) return;
   unsigned n = slen*2;
   if (yh_ram(pc,n) != (unsigned char *)source) return;
   yh_add((YHint){pc,n,(uint32_t)yh_hash(1,source,n)},1);
}
YH_FN static uint32_t yh_check(YHeader h, YHint *list)
{
   h.checksum = 0;
   return yh_hash(yh_hash(1,&h,sizeof h),list,h.count*sizeof *list);
}
YH_FN void yh_open(const char *path)
{
   memset(&yh,0,sizeof yh);
   yh_pending = 0;
   if (!path || !*path || !BiosRom) return;
   struct stat st;
   if (stat(path,&st) || !S_ISREG(st.st_mode)) return;
   uint64_t key = yh_hash(YH_MAGIC,path,strlen(path));
   key = yh_hash(key,&st.st_size,sizeof st.st_size);
   key = yh_hash(key,&st.st_mtime,sizeof st.st_mtime);
   key = yh_hash(key,BiosRom,524288);
   snprintf(yh.file,sizeof yh.file,"%016llx.yjh",(unsigned long long)key);
   yh.header = (YHeader){YH_MAGIC,0,0,0,key};
   char name[512];
   snprintf(name,sizeof name,"%s/%s",YH_DIR,yh.file);
   FILE *f = fopen(name,"rb");
   if (!f) return;
   YHeader h;
   if (fread(&h,sizeof h,1,f)==1 && h.magic==YH_MAGIC && h.key==key &&
       h.count<=YH_MAX && fread(yh.list,sizeof(YHint),h.count,f)==h.count &&
       fgetc(f)==EOF && !ferror(f) && h.checksum==yh_check(h,yh.list)) {
      for (unsigned i=0;i<h.count;i++) yh_add(yh.list[i],0);
      yh.loaded = yh.count;
      yh.header.uses = h.uses;
   }
   fclose(f);
}
/* Evict the least frequently launched title first, oldest on ties.
 * Include allocation rounding and reserve space for the atomic replacement. */
YH_FN static int yh_room(int dir, uint64_t need)
{
   for (;;) {
      DIR *d = fdopendir(openat(dir,".",O_RDONLY|O_DIRECTORY));
      if (!d) return 0;
      char victim[32] = "";
      uint32_t uses = UINT32_MAX;
      time_t oldest = 0;
      uint64_t total = need;
      struct dirent *e;
      while ((e=readdir(d))) {
         const char *name=e->d_name;
         if (strlen(name)!=20 || strspn(name,"0123456789abcdef")!=16 ||
             strcmp(name+16,".yjh")) continue;
         struct stat st;
         if (fstatat(dir,name,&st,AT_SYMLINK_NOFOLLOW) || !S_ISREG(st.st_mode)) continue;
         total += (uint64_t)st.st_blocks*512;
         if (!strcmp(name,yh.file)) continue;
         int fd=openat(dir,name,O_RDONLY|O_NOFOLLOW);
         if (fd<0) continue;
         YHeader h;
         unsigned u=read(fd,&h,sizeof h)==sizeof h && h.magic==YH_MAGIC ? h.uses : 0;
         close(fd);
         if (!*victim || u<uses || (u==uses && st.st_mtime<oldest)) {
            uses=u; oldest=st.st_mtime; memcpy(victim,name,21);
         }
      }
      closedir(d);
      if (total<=YH_LIMIT) return 1;
      if (!*victim || unlinkat(dir,victim,0)) return 0;
   }
}
YH_FN void yh_close(void)
{
   if (!yh.file[0] || !yh.count) { yh.file[0]=0; return; }
   mkdir(YH_ROOT,0755);
   mkdir(YH_DIR,0755);
   int dir=open(YH_DIR,O_RDONLY|O_DIRECTORY|O_NOFOLLOW);
   if (dir>=0 && !flock(dir,LOCK_EX|LOCK_NB)) {
      YHeader h=yh.header;
      h.count=yh.count;
      if (h.uses<UINT32_MAX) h.uses++;
      h.checksum=yh_check(h,yh.list);
      size_t size=h.count*sizeof(YHint);
      const char *tmp=".pending";
      unlinkat(dir,tmp,0);
      if (yh_room(dir,size+sizeof h+131072)) {
         int fd=openat(dir,tmp,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW,0644);
         if (fd>=0) {
            int ok=write(fd,&h,sizeof h)==sizeof h &&
                   write(fd,yh.list,size)==(ssize_t)size && !fsync(fd);
            if (!close(fd) && ok && !renameat(dir,tmp,dir,yh.file)) fsync(dir);
            else unlinkat(dir,tmp,0);
         }
      }
   }
   if (dir>=0) close(dir);
   fprintf(stderr,"Yabanjin history: loaded=%u prepared=%u total=%u\n",yh.loaded,yh.compiled,yh.count);
   yh.file[0]=0;
}
YH_FN void yh_tick(void)
{
   if (!yh.loaded) return;
   /* After state restore, prepare matching RAM before play. On normal boot
    * poll a small rotating sample and compile at most one block per frame. */
   int burst=yh_pending && !yh.restored;
   yh_pending=0;
   unsigned scans=16, budget=1;
   if (burst) {
      yh.restored=1; yh.cursor=0;
      scans=yh.loaded<4096 ? yh.loaded : 4096;
      budget=800;
   }
   unsigned saved_slave=slave;
   yh.warming=1;
   while (scans-- && budget) {
      unsigned i=yh.cursor++;
      if (yh.cursor==yh.loaded) yh.cursor=0;
      if (yh.done[i]) continue;
      YHint h=yh.list[i];
      unsigned char *p=yh_ram(h.pc,h.size);
      if (!p || (uint32_t)yh_hash(1,p,h.size)!=h.hash) continue;
      yh.done[i]=1;
      sh2_recompile_block(h.pc);
      yh.compiled++;
      budget--;
   }
   yh.warming=0;
   slave=saved_slave;
}
