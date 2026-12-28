/* Offline X-H1 experiment. No device interfaces. 100 ms samples. */
#define seek cine_seek
#include "cine_search.h"
#undef seek

/* Detector output: six 10-int rows at most, on a 360 x 240 analysis plane.
   One selected side. While uncertain, emit no focus point or lens target. */
typedef struct {int x,y,w,dx,dy,side,active; U last;} Eye;
enum { LOST, WAIT, EYE };
static int abs_i(int v){return v<0?-v:v;}
static int point(int *p){return (unsigned)p[0]<360 && (unsigned)p[1]<240;}
int sticky(Eye *s, int *rows, int n, U t, int tap_x, int tap_y, int *xy){
    xy[0]=xy[1]=-1;
    int tap=tap_x>=0;
    if(tap || (s->active && t-s->last>500)) *s=(Eye){0};
    if(n<0 || n>6 || (!tap && !s->active) || (tap && (tap_x>=360 || (unsigned)tap_y>=240)))return LOST;
    int best=1000000,second=best,*hit=0,side=-1;
    int step=tap?0:(int)(t-s->last)/100;
    if(step>2)step=2;
    int x=tap?tap_x:s->x+s->dx*step,y=tap?tap_y:s->y+s->dy*step;
    for(int i=0;i<n;i++){
        int *d=rows+10*i,w=d[2];
        if(!point(d)||w<52||w>240)continue;
        if(!tap && (w*4<s->w*3 || w*3>s->w*4))continue;
        int j=tap?0:s->side;
        if(tap && point(d+4)&&point(d+6) && abs_i(x-d[6])<abs_i(x-d[4]))j=1;
        int *p=d+4+2*j;
        if(!point(p))continue;
        int a=p[0]-x,b=p[1]-y,c=tap?0:w-s->w;
        int cost=a*a+b*b+c*c/4;
        int gate=tap?w/2:s->w/4+3;
        if(cost>gate*gate)continue;
        if(cost<best){second=best;best=cost;hit=d;side=j;}
        else if(cost<second)second=cost;
    }
    if(!hit || second-best<64)return s->active?WAIT:LOST;
    int *p=hit+4+2*side;
    int dx=tap||t-s->last>150?0:p[0]-s->x;
    int dy=tap||t-s->last>150?0:p[1]-s->y;
    *s=(Eye){p[0],p[1],hit[2],dx,dy,side,1,t};
    xy[0]=p[0];xy[1]=p[1];return EYE;
}
/* Exact 239:100, square pixels. In-memory NV12 test planes only.
   Return crop x,y,width,height. Respect chroma alignment, no scaling. */
int scope(int w,int h,int *rect){
    if((w!=4096 && w!=3840)||h!=2160)return 0;
    rect[0]=(w-3824)/2;rect[1]=(h-1600)/2;
    rect[2]=3824;rect[3]=1600;return 1;
}
int crop_nv12(const uint8_t *src,U len,int w,int h,uint8_t *dst,U capacity){
    int r[4];
    if(!src||!dst||!scope(w,h,r)||len<(U)(w*h*3/2)||capacity<3824u*2400u)return 0;
    for(int plane=0;plane<2;plane++){
        const uint8_t *p=src+(plane?w*h:0)+(r[1]>>plane)*w+r[0];
        for(int y=0;y<(r[3]>>plane);y++,p+=w)
            for(int x=0;x<r[2];x++)*dst++=p[x];
    }
    return 1;
}

/* Synthetic split-pupil test interface. A and B are paired 192-byte
   monochrome rows. Positive disparity means increasing model position.
   Neither the format nor scale is known for the camera. */
enum { LIMIT=32, ROW=192 };
int disparity(const uint8_t *a,const uint8_t *b,int *shift){
    int costs[65],best=1000000,where=0,texture=0;
    *shift=0;
    if(!a||!b)return 0;
    for(int i=32;i<159;i++)texture+=abs_i(a[i+1]-a[i]);
    if(texture<127*5)return 0;
    for(int d=-LIMIT;d<=LIMIT;d++){
        int sad=0;
        for(int i=32;i<160;i++)sad+=abs_i(a[i]-b[i+d]);
        costs[d+LIMIT]=sad;
        if(sad<best){best=sad;where=d;}
    }
    /* Reject range clipping, poor matches and ambiguous repeated patterns. */
    if(abs_i(where)==LIMIT || best>128*18)return 0;
    for(int d=-LIMIT;d<=LIMIT;d++)
        if(abs_i(d-where)>1 && costs[d+LIMIT]<=best+128*6)return 0;
    *shift=where;return 1;
}
typedef struct {Search contrast; U locked,near; int previous;} Hybrid;
enum {GUARD,CONTRAST,DRIVE,SETTLE,STABLE,VERIFY};
/* in[0..7] as cine_seek. in[8] phase age (ms), in[9] paired measurement
   belongs to current subject. Caller resets on selection or mode change.
   Call only when settled. out: position, mode, signed shift, valid. */
void hybrid(int *out,Hybrid *h,const U *in,const uint8_t *a,const uint8_t *b){
    U p=in[2]; int d=0;
    out[0]=(int)p;out[1]=GUARD;out[2]=out[3]=0;
    if(in[3]||in[0]==USER_CONTROL||in[0]==STOCK)*h=(Hybrid){0};
    if(in[0]!=FOLLOW || p>1000 || in[1]>51000){
        h->previous=0;h->near=0;return;
    }
    if(in[8]>100 || !in[9] || !disparity(a,b,&d)){
        h->previous=0;h->near=0;
        if(!h->locked){
            U plan[4];cine_seek(plan,&h->contrast,in);
            out[0]=(int)plan[0];out[1]=CONTRAST;
            if(plan[1]==LOCK)h->locked=1;
        }
        return;
    }
    h->contrast=(Search){0};
    out[2]=d;out[3]=1;
    /* A small, consistent drift can precede a real depth change. Keep
       its sign while locked so verification starts inside the deadband. */
    int drift=(h->locked || h->near) && abs_i(d)>=2 && h->previous*d>0 &&
              abs_i(d)>abs_i(h->previous) && abs_i(d-h->previous)<=2;
    if(abs_i(d)<=2 && !drift){
        h->previous=d;
        if(h->near<2)h->near++;
        if(h->near>=2)h->locked=1;
        out[1]=h->locked?STABLE:SETTLE;return;
    }
    h->near=0;
    if(h->locked && (h->previous*d<=0 || abs_i(d-h->previous)>3)){
        h->previous=d;out[1]=VERIFY;return;
    }
    h->locked=0;h->previous=0;
    int next=(int)p+d*16;
    out[0]=next<0?0:next>1000?1000:next;
    out[1]=DRIVE;
}
