// No DRM, authentication, recording, or network. The optional fixture contains
// the 720x420 stage alone. Menu input uses the normal player wire format.
#define main muse_player_main
#include "native.cpp"
#undef main
#include <cassert>

static void verify(const View &view,int w,int h,const char *model,int angle,const char *preview) {
    Display out;
    assert(out.configure(w,h,model) && out.rotation==angle);
    Layout ui;
    ui.arrange(out.width,out.height);
    auto a=ui.art,m=ui.menu;
    assert(ui.split==(out.width*2>=out.height*3));
    assert(ui.menuHeight>0 && ui.menuHeight<=900);
    for(auto box:{a,m}) {
        assert(box.x>=0 && box.y>=0 && box.w>0 && box.h>0);
        assert(box.x+box.w<=out.width && box.y+box.h<=out.height);
    }
    assert(ui.split ? a.x+a.w<=m.x : a.y+a.h==m.y);
    assert(ui.sourceWidth>=SIDE && ui.sourceWidth<=W);
    assert(abs(a.w*SIDE-a.h*ui.sourceWidth)<=2*ui.sourceWidth);
    fill(out.frame.begin(),out.frame.end(),0x12345678);
    assert(compose(out,ui,view));
    assert(find(out.frame.begin(),out.frame.end(),0x12345678)==out.frame.end());
    if(view.rows[2]==string(27*39,'f')) {
        // The four rows must retain their text, including character 27.
        for(int index=0;index<4;index++) {
            Color ink=index==view.selected ? view.palette.focusInk : view.palette.ink;
            int first=ui.split ? ui.menuHeight*28/100 : ui.menuHeight==270 ? 68 : 78;
            int step=ui.split ? ui.menuHeight*14/100 : ui.menuHeight==270 ? 39 : 43;
            int y=m.y+(first+index*step+step/2)*m.h/ui.menuHeight;
            for(int cell:{0,26}) {
                int x=m.x+(36+cell*24+12)*m.w/W;
                assert((out.frame[y*out.width+x]&0xffffff)==ink);
            }
        }
    }
    if(preview) {
        FILE *f=fopen(preview,"wb");
        assert(f);
        fprintf(f,"P6\n%d %d\n255\n",out.width,out.height);
        for(auto color:out.frame) {
            putc(color>>16,f); putc(color>>8,f); putc(color,f);
        }
        fclose(f);
    }
    // An unchanged menu survives the next movie frame. A new command or
    // animated page arrows must invalidate the cached controls.
    View stable=view;
    stable.arrows=0;
    ++stable.serial;
    assert(compose(out,ui,stable));
    auto &corner=out.frame[m.y*out.width+m.x];
    corner=0x12345678;
    assert(compose(out,ui,stable));
    assert(corner==0x12345678);
    stable.palette.panel=0x1234ab;
    ++stable.serial;
    assert(compose(out,ui,stable));
    assert(corner==stable.palette.panel);
    corner=0x12345678;
    stable.arrows=3;
    assert(compose(out,ui,stable));
    assert(corner==stable.palette.panel);
    // Unique positions, including corners. Check the entire rotated scanout
    // and guard pixels at the end of every padded output row.
    for(unsigned i=0;i<out.frame.size();i++) out.frame[i]=i+1;
    vector<Color> test((w+13)*h);
    out.scanout(test.data(),w+13);
    for(int y=0;y<out.height;y++) for(int x=0;x<out.width;x++) {
        int px=angle==90?w-1-y:angle==270?y:x;
        int py=angle==90?x:angle==270?h-1-x:y;
        assert(test[py*(w+13)+px]==out.frame[y*out.width+x]);
    }
    for(int y=0;y<h;y++) for(int x=w;x<w+13;x++) assert(!test[y*(w+13)+x]);
}
static void verifyFilename() {
    View v;
    v.selected=0;
    v.rows[2]=string(27*39,'0');
    v.trackFilename(0);
    assert(v.scrollRow==-1);
    v.rows[2]+=string(3*39,'f');
    v.trackFilename(0);
    assert(v.scrollRow==2 && v.scrollOffset(900000)==0);
    assert(v.scrollOffset(1400000)==36);
    v.trackFilename(1600000);
    assert(v.scrollOffset(1900000)==72 && v.scrollOffset(3300000)==72);
    assert(v.scrollOffset(3400000)==0);
    int y=SIDE+78+39/2;
    for(int offset=0;offset<=72;offset++) {
        v.draw(H-SIDE,offset);
        auto line=screen+y*W;
        for(int i=24;i<W-24;i++) {
            bool lit=i>=W-36-offset && i<W-36;
            // At odd offsets a two-pixel dot can straddle the clipping edge.
            if(i!=W-37 || offset%2==0)
                assert(line[i]==(lit?v.palette.focusInk:v.palette.focus));
        }
    }
    v.rows[2]=string(255*39,'f');
    v.trackFilename(3000000);
    assert(v.scrollOffset(3000000)==0);
    v.draw(270,17);
    auto line=screen+(SIDE+68+35/2)*W;
    assert(line[35]==v.palette.focus && line[37]==v.palette.focusInk);
    v.selected=1;
    v.rows[3]=v.rows[2];
    v.trackFilename(4000000);
    assert(v.scrollRow==3 && v.scrollOffset(4000000)==0);
    v.selected=-1;
    v.rows[1]=v.rows[3];
    v.trackFilename(5000000);
    assert(v.scrollRow==1 && v.scrollOffset(5000000)==0);
}

int main(int argc,char **argv) {
    verifyFilename();
    for (auto id : {AV_CODEC_ID_AAC,AV_CODEC_ID_ALAC,AV_CODEC_ID_MP3,AV_CODEC_ID_PCM_S16LE,
                    AV_CODEC_ID_PCM_S16BE,AV_CODEC_ID_FLAC,AV_CODEC_ID_OPUS,AV_CODEC_ID_VORBIS,
                    AV_CODEC_ID_WMAV2,AV_CODEC_ID_AMR_NB,AV_CODEC_ID_AMR_WB})
        assert(avcodec_find_decoder(id));
    for (auto name : {"mov","wav","mp3","aac","flac","ogg","aiff","asf","amr"})
        assert(av_find_input_format(name));
    Scale scale;
    vector<Color> src(2*W);
    src[1]=0xff0000; src[W]=0x00ff00; src[W+1]=0xffffff;
    Color dst[9];
    assert(scale.blit(src.data(),2,2,dst,3,3,3));
    assert(dst[0]==0 && dst[4]==0x808040 && dst[8]==0xffffff);
    src[0]=0xad4785;
    assert(scale.blit(src.data(),1,1,dst,3,3,3));
    for(auto color:dst) assert(color==src[0]);
    View view;
    if(argc==3) {
        auto f=fopen(argv[1],"rb");
        assert(f && fread(screen,sizeof(Color),W*SIDE,f)==W*SIDE);
        fclose(f);
        view.update();
    } else {
        for(auto &line:view.rows) line.assign(27*39,'f');
        view.selected=2;
        view.arrows=3;
    }
    for(auto size:{pair{640,480},pair{720,720},pair{1024,768},pair{960,544},pair{1280,720}}) {
        string name=argc==3?string(argv[2])+to_string(size.first)+".ppm":"";
        verify(view,size.first,size.second,"landscape",0,argc==3?name.c_str():nullptr);
    }
    verify(view,480,640,"Anbernic RG ARC",90,nullptr);
    verify(view,720,1280,"GameMT E5 Plus",90,nullptr);
    verify(view,720,1280,"Powkiddy RGB10 Max 3",270,nullptr);
    verify(view,720,1280,"Powkiddy RGB10MAX3",270,nullptr);
    verify(view,1280,720,"GameMT E5 Plus",0,nullptr);
    if(argc!=3) {
        for(auto &row:view.rows) row.assign(6*39,'f');
        for(char mode:{'h','d'}) {
            view.dashboardMode=mode;
            for(int i=0;i<4;i++){
                view.connected=i%2;
                view.selected=i;
                ++view.serial;
                verify(view,480,640,"Anbernic RG ARC",90,nullptr);
                verify(view,720,720,"Powkiddy RGB30",0,nullptr);
                verify(view,960,544,"Anbernic RG503",0,nullptr);
            }
        }
    }
    Display unknown;
    assert(!unknown.configure(720,1280,"unknown"));
    puts("Display checks passed");
}
