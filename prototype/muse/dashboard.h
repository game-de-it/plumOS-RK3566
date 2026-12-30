// The dashboard uses the same 720-wide surface as the caption renderer.
// All shapes are rasterised only when the menu, palette or minute changes.
namespace dashboard {
static void box(int x,int y,int w,int h,int r,Color c) {
    for(int j=0;j<h;++j) {
        int edge=min(j,h-1-j);
        int gap=0;
        while(gap<r && (r-gap)*(r-gap)+(r-edge)*(r-edge)>r*r && edge<r) ++gap;
        fill_n(screen+(SIDE+y+j)*W+x+gap,w-2*gap,c);
    }
}
static void line(int x,int y,int a,int b,int r,Color c) {
    int n=max(1,max(abs(a-x),abs(b-y)));
    for(int i=0;i<=n;++i)box(x+(a-x)*i/n-r,y+(b-y)*i/n-r,2*r+1,2*r+1,r,c);
}
static void icon(int id,int x,int y,int scale,Color ink) {
    auto stroke=[&](int a,int b,int c,int d) {
        line(x+a*scale/10,y+b*scale/10,x+c*scale/10,y+d*scale/10,scale/5,ink);
    };
    auto path=[&](initializer_list<pair<int,int>> points) {
        auto prev=*points.begin();
        for(auto p:points){stroke(prev.first,prev.second,p.first,p.second);prev=p;}
    };
    if(id==0) {
        path({{-15,14},{-15,21},{-5,16},{13,16},{20,9},{20,-10},{14,-16},{-14,-16},{-20,-10},{-20,9},{-15,14}});
        for(int i:{-8,0,8})stroke(i,0,i,0);
    } else if(id==1) {
        path({{-6,10},{-15,18},{-20,18},{-23,13},{-19,-9},{-13,-15},{13,-15},{19,-9},
              {23,13},{20,18},{15,18},{6,10},{-6,10}});
        stroke(-14,-2,-4,-2); stroke(-9,-7,-9,3);stroke(8,1,8,1);stroke(14,-5,14,-5);
    } else if(id==2) {
        path({{-19,19},{-16,9},{10,-17},{18,-9},{-9,17},{-19,19}});
        stroke(4,-10,11,-3);stroke(-19,-11,-7,-11);stroke(-13,-17,-13,-5);
        stroke(6,13,18,13);stroke(12,7,12,19);
    } else {
        path({{-20,16},{-20,-16},{-6,-16},{0,-10},{20,-10},{20,16},{-20,16}});
        path({{-3,-3},{6,3},{-3,9},{-3,-3}});
    }
}
static int minute(){
    time_t t=time(nullptr);
    tm local{};
    localtime_r(&t,&local);
    return local.tm_hour*60+local.tm_min;
}
static void clockText(int x,int y,int s,Color ink,int time) {
    constexpr unsigned char digits[11][7]={
        {14,17,19,21,25,17,14},{4,12,4,4,4,4,14},{14,17,1,2,4,8,31},
        {30,1,1,14,1,1,30},{2,6,10,18,31,2,2},{31,16,16,30,1,1,30},
        {14,16,16,30,17,17,14},{31,1,2,4,8,8,8},{14,17,17,14,17,17,14},
        {14,17,17,15,1,1,14},{0,0,4,0,4,0,0}};
    for(int n:{time/600,time/60%10,10,time%60/10,time%10}) {
        for(int j=0;j<7;j++)for(int k=0;k<5;k++)
            if(digits[n][j] & (16>>k)) box(x+k*s,y+j*s,s,s,0,ink);
        x+=6*s;
    }
}
static void draw(int h,const Palette &p,const string *rows,int selected,char mode,bool online) {
    bool split=h>400;
    int mid=h*13/100;
    if(mode=='d'){
        int size=min(17,h/23);
        clockText((W-29*size)/2,h*43/100-7*size/2,size,p.focus,minute());
        text(SIDE+h*14/100-13,rows[0].c_str(),p.second);
        text(SIDE+h*69/100-13,rows[1].c_str(),p.title);
    } else {
        int top=h*(split?20:26)/100, bottom=h*(split?84:77)/100;
        mid=top/2;
        line(42,mid,72,mid,2,p.focus);line(57,mid-15,57,mid+15,2,p.focus);
        box(50,mid-7,15,15,7,p.focus);
        text(SIDE+mid-13,rows[0].c_str(),p.title,87);
        // Radio indicator, then the X shortcut and a 24-hour clock.
        Color wifi=online?p.focus:p.hint;
        for(int i=0;i<3;i++){
            int v=mid-14+i*10, r=17-i*7;
            line(464-r,v+5,464,v,2,wifi);line(464,v,464+r,v+5,2,wifi);
        }
        if(!online)line(449,mid-16,479,mid+15,2,p.hint);
        box(508,mid-16,32,32,16,p.hint);
        box(510,mid-14,28,28,14,p.panel);
        line(518,mid-7,530,mid+7,1,p.hint);line(518,mid+7,530,mid-7,1,p.hint);
        clockText(565,mid-14,4,p.title,minute());
        int cols=split?2:4, gap=split?20:12;
        int w=(W-60-(cols-1)*gap)/cols, high=(bottom-top-(split?gap:0))/(4/cols);
        for(int i=0;i<4;++i){
            int x=30+(w+gap)*(i%cols), y=top+(high+gap)*(i/cols);
            bool on=i==selected;
            Color ink=on?p.focusInk:p.ink;
            box(x,y,w,high,16,on?p.focus:p.row);
            if(on)box(x+w-21,y+12,9,9,4,ink);
            icon(i,x+w/2,y+high*35/100,split?15:11,on?ink:p.focus);
            const string &label=rows[i+2];
            text(SIDE+y+high*75/100-13,label.c_str(),ink,x+(w-int(label.size()/39)*24)/2);
        }
    }
    text(SIDE+h*(split?92:91)/100-13,rows[6].c_str(),p.hint);
}
} // namespace dashboard
