// Exercise the actual player at the final scanout size, without opening DRM.
#define main muse_player_main
#include "native.cpp"
#undef main
#include <cassert>
int main(int argc,char** argv) {
    if(argc!=3) return 2;
    setbuf(stdout,nullptr);
    Wallpaper front(true),wall;
    assert(wall.load(argv[1]));
    assert(!front.load(argv[1])); // a completely opaque PNG must not hide the avatar
    assert(front.load(argv[2]));
    assert(over(0,0xff6588ab)==0xff6588ab);
    assert(over(0xff331100,0xff6588ab)==0xff331100);
    assert(over(0x80800000,0xff0000ff)==0xff80007f);
    int fully[W]={},visible[W]={};
    for(int y=0;y<SIDE;++y)for(int x=0;x<W;++x){
        unsigned alpha=front.bg[y*W+x]>>24;
        fully[x]+=alpha==255;
        visible[x]+=alpha==0;
    }
    int a=(W-SIDE)/2,b=a+SIDE-1;
    printf("opaque rows x%d=%d x%d=%d center clear=%d\n",a,fully[a],b,fully[b],visible[W/2]);
    int l=a,r=b;
    while(l<W/2 && fully[l]==SIDE)++l;
    while(r>W/2 && fully[r]==SIDE)--r;
    printf("overlap inside movie left=%d right=%d\n",l-a,b-r);
    fill_n(screen,W*H,0x00abcdef);
    front.drawFront();
    assert(screen[W/2]==0x00abcdef);
    assert(all_of(screen+W*SIDE,screen+W*H,[](Color c){return c==0x00abcdef;}));
    assert(fully[a]==SIDE && fully[b]==SIDE && visible[W/2]==SIDE);
    return 0;
}
