// The power menu has suspended the game and released DRM master.
// Map just its restored scanout read-only. Draw the UI in separate buffers.
#include <csignal>
namespace game_screen {
static volatile sig_atomic_t interrupted;
static void interrupt(int) { interrupted=1; }

static bool capture(Panel &panel) {
    Display &out=panel.display;
    int fd=panel.fd;
    int w=panel.mode.hdisplay, h=panel.mode.vdisplay;
    auto fb=drmModeGetFB(fd,panel.paused->buffer_id);
    if (!fb) return false;
    drm_mode_map_dumb map{};
    map.handle=fb->handle;
    bool valid=fb->bpp==32 && fb->width==uint32_t(w) && fb->height==uint32_t(h)
               && fb->pitch%4==0 && fb->pitch>=uint32_t(w*4) && fb->pitch<=16384;
    int pitch=fb->pitch/4;
    drmModeFreeFB(fb);
    if (!map.handle || !valid || drmIoctl(fd,DRM_IOCTL_MODE_MAP_DUMB,&map)) return false;
    size_t length=size_t(pitch)*h*4;
    void *mem=mmap(nullptr,length,PROT_READ,MAP_SHARED,fd,map.offset);
    if (mem==MAP_FAILED) return false;
    const auto *pixels=static_cast<const Color *>(mem);
    for (int y=0;y<out.height;y++) for (int x=0;x<out.width;x++) {
        int u=out.rotation==90 ? out.height-1-y : out.rotation==270 ? y : x;
        int v=out.rotation==90 ? x : out.rotation==270 ? out.width-1-x : y;
        out.frame[y*out.width+x]=pixels[v*pitch+u]&0xffffff;
    }
    munmap(mem,length);
    return true;
}

static bool encode(const Display &out,vector<uint8_t> &png) {
    for (int step:{1,2,4}) {
        int w=out.width/step,h=out.height/step;
        vector<uint8_t> rgb(w*h*3);
        for(int y=0;y<h;y++) for(int x=0;x<w;x++) {
            Color c=out.frame[step*(y*out.width+x)];
            auto p=&rgb[(y*w+x)*3];
            p[0]=c>>16; p[1]=c>>8; p[2]=c;
        }
        png_image im{};
        im.version=PNG_IMAGE_VERSION;
        im.width=w; im.height=h; im.format=PNG_FORMAT_RGB;
        png_alloc_size_t n=PNG_IMAGE_PNG_SIZE_MAX(im);
        png.resize(n);
        int ok=png_image_write_to_memory(&im,png.data(),&n,0,rgb.data(),0,nullptr);
        png_image_free(&im);
        if (!ok) return false;
        if (n<=2097152) { png.resize(n); return true; }
    }
    return false;
}

static int run() {
    signal(SIGTERM,interrupt); signal(SIGHUP,interrupt); signal(SIGPIPE,SIG_IGN);
    Panel panel;
    Display &out=panel.display;
    if (!panel.openPanel(true) || !capture(panel) || fcntl(0,F_SETFL,O_NONBLOCK)<0) return 2;
    Layout layout;
    layout.arrange(out.width,out.height);
    int width=min(layout.sourceWidth,SIDE*out.width/out.height);
    int height=width*out.height/out.width;
    fill_n(screen,W*SIDE,0x0d131c);
    for(int y=0;y<height;y++) for(int x=0;x<width;x++)
        screen[(y+(SIDE-height)/2)*W+x+(W-width)/2]=
            out.frame[(y*out.height/height)*out.width+x*out.width/width];
    vector<uint8_t> png;
    if (!encode(out,png)) return 3;
    printf("%zu\n",png.size());
    if (fwrite(png.data(),1,png.size(),stdout)!=png.size() || fflush(stdout)) return 4;
    View view;
    while(!interrupted && !quitting) {
        pollfd p{0,POLLIN,0};
        int rc=poll(&p,1,view.scrollRow>=0?50:200);
        if (rc<0 && errno==EINTR) continue;
        if (rc<0 || (p.revents&(POLLERR|POLLHUP|POLLNVAL))) break;
        if (rc>0) view.update();
        if (!view.serial || quitting) continue;
        if (!rc && !view.arrows && view.scrollRow<0) continue;
        if (!compose(out,layout,view,false)) return 5;
        panel.present();
    }
    return 0;
}
} // namespace game_screen
