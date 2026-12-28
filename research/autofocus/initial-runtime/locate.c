/* Read one X-H1 lab RGBA scanout. Normalized chroma is learned on a single tap.
   No track coordinates, textures, IDs, scene depths or reference image supplied. */
#include <stdint.h>
#ifdef AREAS
#include "lab.h"
typedef struct {uint16_t x,y,id,primary;} Point;
#define ZONE ((const volatile Point*)(IO+66))
#endif
typedef uint32_t U;
typedef int32_t I;
static inline I mag(I n){return n<0?-n:n;}
static inline I luma(const uint8_t *p){return (p[0]+2*p[1]+p[2])>>2;}
enum {W=720, STRIDE=W*4, LEFT=100, RIGHT=660, TOP=106, BOTTOM=392};

void locate(U *out, I *color, const U *tap, const uint8_t *rgba) {
    out[0]=out[1]=out[2]=out[3]=out[4]=0;
#ifdef AF7
    out[5]=out[6]=out[7]=0;
#endif
#ifdef AREAS
    IO[23]=0; /* zero means no accepted point, otherwise index plus one */
    IO[24]=IO[25]=0;
    if(tap[0]) IO[26]=IO[27]=IO[28]=0;
#endif
    if(tap[0]) {
        U x=tap[1],y=tap[2];
        color[0]=color[1]=0;
        if (x<LEFT+6||x>=RIGHT-6||y<TOP+6||y>=BOTTOM-6) return;
        I r=0,b=0;
        for(U j=y-6;j<=y+6;j+=2)for(U i=x-6;i<=x+6;i+=2) {
            const uint8_t *p=rgba+j*STRIDE+i*4;
            r+=p[0]-p[1]; b+=p[2]-p[1];
        }
        color[0]=r/49; color[1]=b/49;
    }
    I r=color[0],b=color[1];
    if(r < -255 || r>255 || b < -255 || b>255) return;
    I norm=mag(r)+mag(b);
    if(norm<36) return;
    U n=0,sx=0,sy=0,xx=0,yy=0;
    /* Exclude status bars. Coordinates are actual display pixels. */
    for(U y=TOP;y<BOTTOM;y+=4)for(U x=LEFT;x<RIGHT;x+=4) {
        const uint8_t *p=rgba+y*STRIDE+x*4;
        I a=p[0]-p[1],c=p[2]-p[1],v=mag(a)+mag(c);
        if(v<32 || (mag(a*norm-r*v)+mag(c*norm-b*v))*5>3*v*norm) continue;
        ++n; sx+=x; sy+=y; xx+=x*x; yy+=y*y;
    }
    out[4]=n;
    if(n<300 || n>2300) return;
    U x=(sx+n/2)/n,y=(sy+n/2)/n;
    /* Large spatial variance suggests a second matching object. Reject it. */
    if(xx/n>x*x+3850 || yy/n>y*y+3400 || x<LEFT+44 || x>=RIGHT-44 ||
       y<TOP+32 || y>=BOTTOM-32) return;
#ifdef AREAS
    /* Learn the tapped subject with the original v7 chroma detector. The
       table describes the selected AF area only. No scene coordinates
       or focus distances are supplied. Measure at the chosen sensor. */
    const U mode=IO[64], count=IO[65];
    if(mode>6 || !count || count>153)return;
    IO[24]=x;IO[25]=y;
    U best=~0u,chosen=0,primary=0,bd=~0u;
    for(U k=0;k<count;k++){
        I dx=(I)x-ZONE[k].x,dy=(I)y-ZONE[k].y;
        U d=(U)(dx*dx+dy*dy);
        if(d<best){best=d;chosen=k;}
        if(ZONE[k].primary && d<bd){bd=d;primary=k;}
    }
    if(mode==5){
        /* A large jump requires a second nearby observation before handoff.
           All 153 sensors participate in detection. The primary moves. */
        if(best>24*24 || bd>32*32)return;
        I dx=(I)x-(I)IO[26],dy=(I)y-(I)IO[27];
        U jump=IO[26] && (dx*dx+dy*dy)>72*72;
        IO[26]=x;IO[27]=y;
        if(jump)return;
        chosen=primary;
    }else if(best>(mode==6?31u*31u:24u*24u))return;
    x=ZONE[chosen].x;y=ZONE[chosen].y;
    if(x<LEFT+44 || x>=RIGHT-44 || y<TOP+32 || y>=BOTTOM-32)return;
    IO[23]=ZONE[chosen].id+1u;
#endif
    U sum=0;
#ifdef AF7
    U fine=0,wide=0;
#endif
    for(U j=y-32;j<y+32;j+=2)for(U i=x-44;i<x+44;i++) {
        const uint8_t *p=rgba+j*STRIDE+i*4;
        I a=luma(p);
        sum+=mag(a-luma(p+4))+mag(a-luma(p+STRIDE));
#ifdef AF7
        /* Compare squared gradients over one and three pixels. Ratios
           reject a uniform gain change. Both sums fit in 30 bits. */
        I dx=a-luma(p+4),dy=a-luma(p+STRIDE);
        I wx=a-luma(p+12),wy=a-luma(p+3*STRIDE);
        /* Sample above and below to cover both row parities. */
        I by=a-luma(p-STRIDE),wy2=a-luma(p-3*STRIDE);
        fine+=(U)(2*dx*dx+dy*dy+by*by);
        wide+=(U)(2*wx*wx+wy*wy+wy2*wy2);
#endif
    }
#ifdef AF7
    /* Require texture to keep flat, noisy patches from qualifying. */
    out[5]=wide>5632u*1000u && fine*4u>=wide;
    out[6]=wide>>10;
    /* An eighth result for deciding whether to stay put after lock only.
       Accept lower texture energy if the fine-to-wide ratio still holds. */
    out[7]=wide>5632u*200u && fine*4u>=wide;
#endif
    out[0]=x; out[1]=y;
    out[2]=(sum*100+1408)/2816; /* gradient in hundredths */
    out[3]=n>=800?1000:n*5/4;
}
