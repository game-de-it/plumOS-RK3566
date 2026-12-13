// Early boot display. No dependency on the fonts or libraries being replaced.
#include <errno.h>
#include <fcntl.h>
#include <linux/fb.h>
#include <poll.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <unistd.h>
#include <xf86drm.h>
#include <xf86drmMode.h>

static int width, height, angle, pitch, bytes, scale, left, top;
static unsigned char *pixels;
static uint32_t canvas[320*180];
static const char alphabet[]="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.%/-";
static const uint8_t glyph[][7]={
 {14,17,17,31,17,17,17},{30,17,17,30,17,17,30},{15,16,16,16,16,16,15},
 {30,17,17,17,17,17,30},{31,16,16,30,16,16,31},{31,16,16,30,16,16,16},
 {15,16,16,23,17,17,15},{17,17,17,31,17,17,17},{14,4,4,4,4,4,14},
 {7,2,2,2,2,18,12},{17,18,20,24,20,18,17},{16,16,16,16,16,16,31},
 {17,27,21,21,17,17,17},{17,25,21,19,17,17,17},{14,17,17,17,17,17,14},
 {30,17,17,30,16,16,16},{14,17,17,17,21,18,13},{30,17,17,30,20,18,17},
 {15,16,16,14,1,1,30},{31,4,4,4,4,4,4},{17,17,17,17,17,17,14},
 {17,17,17,17,17,10,4},{17,17,17,21,21,21,10},{17,17,10,4,10,17,17},
 {17,17,10,4,4,4,4},{31,1,2,4,8,16,31},
 {14,17,19,21,25,17,14},{4,12,4,4,4,4,14},{14,17,1,2,4,8,31},
 {30,1,1,14,1,1,30},{2,6,10,18,31,2,2},{31,16,16,30,1,1,30},
 {14,16,16,30,17,17,14},{31,1,2,4,8,8,8},{14,17,17,14,17,17,14},
 {14,17,17,15,1,1,14},{0,0,0,0,0,6,6},{25,25,2,4,8,19,19},
 {1,1,2,4,8,16,16},{0,0,0,14,0,0,0}
};

static void rect(int x,int y,int w,int h,uint32_t color) {
    for(int j=y;j<y+h;j++) for(int i=x;i<x+w;i++) canvas[320*j+i]=color;
}

static void text(int y,const char *s,uint32_t color) {
    int x=161-6*(int)strlen(s);
    if(x<0) return;
    for(;*s;s++,x+=12) {
        const char *g=strchr(alphabet,*s);
        if(!g) continue;
        for(int j=0;j<7;j++) for(int i=0;i<5;i++)
            if(glyph[g-alphabet][j] & (16>>i)) rect(x+2*i,y+2*j,2,2,color);
    }
}

static int rotation(const char *model) {
    if(width>=height) return 0;
    if(!strcmp(model,"Anbernic RG ARC") || !strcmp(model,"GameMT E5 Plus")) return 90;
    if(!strcasecmp(model,"Powkiddy RGB10 Max 3") || !strcasecmp(model,"Powkiddy RGB10MAX3")) return 270;
    return 0;
}

static void layout(const char *model) {
    angle=rotation(model);
    int w=angle?height:width, h=angle?width:height;
    scale=w/320<h/180?w/320:h/180;
    if(scale<1) exit(2);
    left=(w-320*scale)/2;
    top=(h-180*scale)/2;
    fprintf(stderr,"update display %dx%d rotation=%d scale=%d\n",width,height,angle,scale);
}

static void paint(int y0, int y1) {
    for(int y=y0*scale;y<y1*scale;y++) for(int x=0;x<320*scale;x++) {
        int u=x+left,v=y+top;
        int col=angle==90?width-1-v:angle==270?v:u;
        int row=angle==90?u:angle==270?height-1-u:v;
        unsigned char *p=pixels+row*pitch+col*bytes;
        uint32_t c=canvas[(y/scale)*320+x/scale];
        if(bytes==4) *(uint32_t*)p=c;
        else *(uint16_t*)p=((c>>8)&0xf800)|((c>>5)&0x7e0)|((c>>3)&31);
    }
}

static void draw(const char *stage,int percent,unsigned tick,int full) {
    const uint32_t bg=0x101925,orange=0xffa83c;
    if(full) {
        rect(0,0,320,180,bg);
        text(10,"PLUMOS SYSTEM UPDATE",orange);
        const char *label=!strcmp(stage,"update_runtime")?"INSTALLING":
                          !strcmp(stage,"update_extract")?"UNPACKING":
                          !strcmp(stage,"update_rollback")?"RESTORING":
                          !strcmp(stage,"update_finalize")?"FINISHING":
                          !strcmp(stage,"update_error")?"UPDATE FAILED":
                          !strcmp(stage,"update_prepare")?"PREPARING":"VERIFYING";
        char msg[32];
        if(percent>=0) snprintf(msg,sizeof msg,"%s  %d%%",label,percent);
        else snprintf(msg,sizeof msg,"%s",label);
        text(50,msg,0xffffff);
        rect(32,82,256,10,0x344659);
        if(percent>=0) rect(32,82,256*percent/100,10,0x46d8ae);
        text(136,"DO NOT POWER OFF",orange);
        text(158,"KEEP SD CARDS INSERTED",0xffffff);
    }
    rect(130,107,60,6,bg);
    for(unsigned i=0;i<5;i++) rect(133+12*i,107,6,6,i==tick%5?orange:0x516079);
    paint(full?0:107,full?180:113);
}

static int kms(int fd,const char *model) {
    drmModeRes *res=drmModeGetResources(fd);
    if(!res) return -1;
    drmModeConnector *c=NULL;
    for(int i=0;i<res->count_connectors;i++) {
        drmModeConnector *q=drmModeGetConnector(fd,res->connectors[i]);
        if(q && q->connection==DRM_MODE_CONNECTED && q->count_modes &&
           q->connector_type==DRM_MODE_CONNECTOR_DSI) { c=q; break; }
        if(q) drmModeFreeConnector(q);
    }
    if(!c) return -1;
    drmModeModeInfo *m=c->modes;
    for(int i=0;i<c->count_modes;i++)
        if(c->modes[i].type & DRM_MODE_TYPE_PREFERRED) { m=&c->modes[i]; break; }
    uint32_t crtc=0, possible=0;
    for(int i=0;i<c->count_encoders;i++) {
        drmModeEncoder *e=drmModeGetEncoder(fd,c->encoders[i]);
        if(!e) continue;
        if(c->encoder_id==e->encoder_id) crtc=e->crtc_id;
        possible |= e->possible_crtcs;
        drmModeFreeEncoder(e);
    }
    for(int i=0;!crtc && i<res->count_crtcs;i++)
        if(possible & (1u<<i)) crtc=res->crtcs[i];
    if(!crtc) return -1;
    width=m->hdisplay; height=m->vdisplay; bytes=4;
    struct drm_mode_create_dumb bo={.width=width,.height=height,.bpp=32};
    if(drmIoctl(fd,DRM_IOCTL_MODE_CREATE_DUMB,&bo)) return -1;
    pitch=bo.pitch;
    struct drm_mode_map_dumb map={.handle=bo.handle};
    uint32_t id;
    if(drmModeAddFB(fd,width,height,24,32,pitch,bo.handle,&id) ||
       drmIoctl(fd,DRM_IOCTL_MODE_MAP_DUMB,&map)) return -1;
    pixels=mmap(NULL,bo.size,PROT_READ|PROT_WRITE,MAP_SHARED,fd,map.offset);
    if(pixels==MAP_FAILED) return -1;
    layout(model);
    draw("update_verify",-1,0,1);
    return drmModeSetCrtc(fd,crtc,id,0,0,&c->connector_id,1,m);
}

static int fb(const char *model) {
    int fd=open("/dev/fb0",O_RDWR);
    struct fb_var_screeninfo v;
    struct fb_fix_screeninfo f;
    if(fd<0 || ioctl(fd,FBIOGET_VSCREENINFO,&v) || ioctl(fd,FBIOGET_FSCREENINFO,&f)) return -1;
    if(v.bits_per_pixel!=16 && v.bits_per_pixel!=32) return -1;
    width=v.xres; height=v.yres; pitch=f.line_length; bytes=v.bits_per_pixel/8;
    if(((uint64_t)v.xoffset+width)*bytes>f.line_length ||
       ((uint64_t)v.yoffset+height)*f.line_length>f.smem_len) return -1;
    pixels=mmap(NULL,f.smem_len,PROT_READ|PROT_WRITE,MAP_SHARED,fd,0);
    if(pixels==MAP_FAILED) return -1;
    pixels+=v.yoffset*pitch+v.xoffset*bytes;
    for(int i=0;i<height;i++) memset(pixels+i*pitch,0,width*bytes);
    layout(model);
    ioctl(fd,FBIOBLANK,FB_BLANK_UNBLANK);
    return 0;
}

int main(int argc,char **argv) {
    char model[96]={0},stage[40]="update_verify",line[80];
    int percent=-1;
    if(argc==4) {
        width=atoi(argv[1]); height=atoi(argv[2]); pitch=4*width; bytes=4;
        if(width<320 || height<180 || width>4096 || height>4096) return 2;
        pixels=calloc(height,pitch);
        layout(argv[3]);
        draw("update_runtime",57,2,1);
        return fwrite(pixels,pitch,height,stdout)==(size_t)height?0:1;
    }
    FILE *file=fopen("/proc/device-tree/model","rb");
    if(file) { size_t n=fread(model,1,sizeof(model)-1,file); model[n]=0; fclose(file); }
    int fd=open("/dev/dri/card0",O_RDWR);
    if(fd<0 || kms(fd,model)) {
        if(fd>=0) close(fd);
        fprintf(stderr,"update display: fbdev fallback\n");
        if(fb(model)) return 1;
    }
    struct pollfd in={.fd=0,.events=POLLIN};
    setvbuf(stdin,NULL,_IONBF,0);
    for(unsigned tick=0;;tick++) {
        int ret=poll(&in,1,180);
        if(ret<0 && errno==EINTR) continue;
        if(ret<0 || (ret && !fgets(line,sizeof line,stdin))) break;
        if(ret && (sscanf(line,"%39s %d",stage,&percent)!=2 || percent>100)) break;
        draw(stage,percent,tick,ret || !tick);
    }
    return 0;
}
