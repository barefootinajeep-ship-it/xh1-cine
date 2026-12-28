/* Standalone, integer-only inference for the two fixed Pigo trees.
   One 360 x 240 monochrome plane. Models are read-only Q16 records.
   All output is in image coordinates, never a lens or camera command. */
#include <stdint.h>
#define W 360
#define H 240
#define INLINE static __attribute__((always_inline)) inline
typedef unsigned char Byte;
typedef struct { int x,y,s,votes,score; } Group;
INLINE int clamp(int x,int max){return x<0?0:x>max?max:x;}
INLINE int mag(int x){return x<0?-x:x;}
INLINE int px(const Byte *p,int x,int y){return p[clamp(y,H-1)*W+clamp(x,W-1)];}
INLINE int test(const Byte *im,int x,int y,int s,const int *m){
    int score=0,cut=0;
    for(int tree=0;tree<468;tree++,m+=128){
        int k=0;
        for(int d=0;d<6;d++){
            const signed char *off=(const signed char *)(m+k);
            int a=(y+((off[0]*s)>>8))*W+x+((off[1]*s)>>8);
            int b=(y+((off[2]*s)>>8))*W+x+((off[3]*s)>>8);
            k=2*k+1+(im[a]<=im[b]);
        }
        score+=m[k];cut=m[127];
        if(score<=cut)return 0;
    }
    return score-cut;
}
INLINE int median(int *v){
    for(int i=1;i<5;i++){
        int t=v[i],j=i;
        while(j>0 && v[j-1]>t){v[j]=v[j-1];j--;}
        v[j]=t;
    }
    return v[2];
}
INLINE void eye(const Byte *im,const int *trees,int u,int v,int scale,int *out){
    int xs[5],ys[5];
    for(int pass=0;pass<5;pass++){
        int delta=scale/10;
        int x=256*(u+(pass==1?-delta:pass==2?delta:0));
        int y=256*(v+(pass==3?-delta:pass==4?delta:0));
        int s=scale*256;
        const int *m=trees;
        for(int stage=0;stage<5;stage++){
            int dx=0,dy=0,b=(s+128)>>8;
            for(int t=0;t<20;t++,m+=3071){
                int k=0;
                for(int d=0;d<10;d++){
                    const signed char *off=(const signed char *)(m+k);
                    int a=px(im,(x>>8)+((b*off[1])>>8),(y>>8)+((b*off[0])>>8));
                    int z=px(im,(x>>8)+((b*off[3])>>8),(y>>8)+((b*off[2])>>8));
                    k=2*k+1+(a>z);
                }
                int leaf=1023+2*(k-1023);
                dy+=m[leaf];dx+=m[leaf+1];
            }
            x+=(dx*b)>>8;y+=(dy*b)>>8;s=(s*4+2)/5;
        }
        xs[pass]=clamp((x+128)>>8,W-1);ys[pass]=clamp((y+128)>>8,H-1);
    }
    out[0]=median(xs);out[1]=median(ys);
    out[2]=xs[4]-xs[0]+ys[4]-ys[0];
}
INLINE int detail(const Byte *p,int x,int y,int r){
    int lo=255,hi=0;
    for(int j=-r;j<=r;j++)for(int i=-r;i<=r;i++){
        int a=px(p,x+i,y+j);
        if(a<lo)lo=a;
        if(a>hi)hi=a;
    }
    return hi-lo;
}
/* Reject flat central strips and estimates well below the face center.
   Surrounding skin or an occluder edge alone can have high contrast. */
INLINE int core_detail(const Byte *p,int x,int y,int r){
    int hi=0,lo=255;
    for(int j=-1;j<=1;j++)for(int i=-r;i<=r;i++){
        int v=px(p,x+i,y+j);
        if(v>hi)hi=v;
        if(v<lo)lo=v;
    }
    return hi-lo;
}
/* Layout for each detection: center xy, size, evidence, image-left eye xy,
   image-right eye xy, accepted window count, maximum pupil dispersion. */
INLINE int scan(const Byte *im,const int *face,const int *pupil,int *out){
    Group g[48];int n=0,hits=0;
    for(int s=36;s<=238;s=(s*117+50)/100){
        int pad=(s+1)/2+1,step=(s*9+50)/100;
        for(int y=pad;y<=H-pad;y+=step)for(int x=pad;x<=W-pad;x+=step){
            int z=test(im,x,y,s,face);if(!z)continue;
            int j=0;
            for(;j<n;j++){
                int k=g[j].votes;
                if(3*mag(k*x-g[j].x)<g[j].s && 3*mag(k*y-g[j].y)<g[j].s &&
                   s*k<2*g[j].s)break;
            }
            if(j==n){
                if(n==48)continue;
                g[n].x=g[n].y=g[n].s=g[n].votes=g[n].score=0;n++;
            }
            g[j].votes++;g[j].x+=x;g[j].y+=y;g[j].s+=s;g[j].score+=z>>8;
        }
    }
    for(int j=0;j<n&&hits<6;j++){
        int k=g[j].votes;
        if(k<3 || g[j].score<35*256)continue;
        int x=g[j].x/k,y=g[j].y/k,s=g[j].s/k;
        int *d=out+hits*10;
        d[0]=x;d[1]=y;d[2]=s;d[3]=g[j].score;d[8]=k;
        int a[3],b[3];
        eye(im,pupil,x-s*175/1000,y-s*75/1000,s/4,a);
        eye(im,pupil,x+s*185/1000,y-s*75/1000,s/4,b);
        d[9]=a[2]>b[2]?a[2]:b[2];
        int sep=b[0]-a[0];
        int ok=s>=52 && 5*sep>s && 10*sep<6*s && 7*mag(a[1]-b[1])<s &&
            a[0]<x && b[0]>x && mag(a[1]-y)*3<s && mag(b[1]-y)*3<s &&
            a[1]<=y && b[1]<=y && d[9]*6<s &&
            core_detail(im,a[0],a[1],s/26)>12 && core_detail(im,b[0],b[1],s/26)>12 &&
            detail(im,a[0],a[1],s/17)>43 && detail(im,b[0],b[1],s/17)>43;
        d[4]=ok?a[0]:-1;d[5]=ok?a[1]:-1;d[6]=ok?b[0]:-1;d[7]=ok?b[1]:-1;
        hits++;
    }
    return hits;
}

/* The caller reserves 1024 bytes for output and controller state, followed
   by W*H scratch bytes. If the upright scan misses, try +/-20 degrees.
   Reproject accepted results into the original picture coordinates. */
INLINE int rx(int x,int y,int sin){
    return ((962*(x-W/2)-sin*(y-H/2)+512)>>10)+W/2;
}
INLINE int ry(int x,int y,int sin){
    return ((sin*(x-W/2)+962*(y-H/2)+512)>>10)+H/2;
}
int detect(const Byte *original,const int *face,const int *pupil,int *out){
    Byte *rot=(Byte *)out+1024;
    for(int pass=0;pass<3;pass++){
        int sn=pass==1?350:-350;
        if(pass){
            for(int y=0;y<H;y++)for(int x=0;x<W;x++)
                rot[y*W+x]=px(original,rx(x,y,sn),ry(x,y,sn));
        }
        int count=scan(pass?rot:original,face,pupil,out);
        if(!count)continue;
        if(!pass)return count;
        int accepted=0;
        for(int i=0;i<count;i++){
            int *src=out+10*i;
            int x=rx(src[0],src[1],sn),y=ry(src[0],src[1],sn);
            if(x<0||x>=W||y<0||y>=H||src[3]<45*256)continue;
            int *d=out+10*accepted++;
            for(int j=0;j<10;j++)d[j]=src[j];
            d[0]=x;d[1]=y;
            if(d[4]>=0){
                for(int j=4;j<=6;j+=2){
                    int u=d[j],v=d[j+1];
                    d[j]=clamp(rx(u,v,sn),W-1);
                    d[j+1]=clamp(ry(u,v,sn),H-1);
                }
            }
        }
        if(accepted)return accepted;
    }
    return 0;
}
