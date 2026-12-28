/* Single-unit ARM build for the offline X-H1 simulator. */
#include "cine.c"
#include "detector.c"
#undef W
#undef H
#undef INLINE
#define mag local_mag
#include "locate.c"
#ifdef __arm__
void __aeabi_memclr4(void *p, unsigned length) {
    volatile unsigned char *v=p;
    while(length--)*v++=0;
}
#endif

/* Lab interface. A focus input is valid only if it was measured at the
   selected point for the current timestamp. All positions are synthetic. */
typedef struct { Eye eye; Hybrid af; U last,started,mode; } Movie;
_Static_assert(sizeof(Movie)==96,"ABI");
enum {OFFLINE_AREA=1, OFFLINE_EYE=2};
enum {NO_TARGET=0, PENDING=1, TRACKED=2, DISABLED=3, INVALID=4, OUTSIDE=5};
/* input words: time, mode, selected x/y (-1 if no tap), lens position,
   contrast, sharp, wide, detail, travel, phase age, measurement x/y,
   confirmed settled, number of detections, crop source width (0/3840/4096), matching phase flag.
   output: desired position, AF state, disparity, valid, x, y, target state.
   Time in ms. Coordinates use the 360 x 240 detector plane. */
void movie_step(int *out, Movie *s, const int *in,int *rows,const uint8_t *pair){
    int mode=in[1],p=in[4],tap=in[2]>=0,xy[2]={-1,-1};
    U t=(U)in[0];
    out[0]=(unsigned)p<=1000?p:-1;out[1]=GUARD;out[2]=out[3]=0;
    out[4]=out[5]=-1;out[6]=INVALID;
    if(mode==0){*s=(Movie){0};out[6]=DISABLED;return;}
    if((mode!=OFFLINE_AREA&&mode!=OFFLINE_EYE)||(unsigned)p>1000||
       (unsigned)in[5]>51000||(unsigned)in[14]>6||(!rows&&in[14])||
       (tap&&((unsigned)in[2]>=360||(unsigned)in[3]>=240))||
       (s->started&&(t==s->last||t-s->last>500))){
        *s=(Movie){0};return;
    }
    int reset=tap||mode!=(int)s->mode;
    if(reset)*s=(Movie){0};
    s->last=t;s->started=1;s->mode=mode;
    int target=TRACKED;
    if(mode==OFFLINE_EYE)target=sticky(&s->eye,rows,in[14],t,in[2],in[3],xy);
    else{
        if(tap||!s->eye.active){
           s->eye.x=tap?in[2]:180;s->eye.y=tap?in[3]:120;s->eye.active=1;
        }
        xy[0]=s->eye.x;xy[1]=s->eye.y;
    }
    /* The detector raster represents the full source, with no letterbox.
       Test pixel centers against the actual NV12 crop on both axes. */
    if(target==TRACKED&&in[15]){
        int rect[4];
        if(!scope(in[15],2160,rect)){*s=(Movie){0};return;}
        int x=(xy[0]*2+1)*in[15], y=(xy[1]*2+1)*2160;
        if(x<rect[0]*720||x>=(rect[0]+rect[2])*720||
           y<rect[1]*480||y>=(rect[1]+rect[3])*480)target=OUTSIDE;
    }
    out[6]=target;
    if(target==TRACKED){out[4]=xy[0];out[5]=xy[1];}
    if(target!=TRACKED || in[13]!=1 || in[11]!=xy[0] || in[12]!=xy[1]){
        s->af.near=0;s->af.previous=0;
        if(target==NO_TARGET)s->af=(Hybrid){0};
        return;
    }
    U readings[10]={FOLLOW,in[5],p,reset,in[6],in[7],in[9],in[8],in[10],in[16]==1};
    hybrid(out,&s->af,readings,pair,pair?pair+192:0);
}
