// Emulator-only SD recording test. One reference, progressive baseline AVC.
// Intra PCM on refresh, skip unchanged blocks, no B frames.
#include "io.h"
typedef struct { B *p; U acc,bits; } Bits;
IN void put(Bits *s,U v,U n){
 s->acc=(s->acc<<n)|v;s->bits+=n;
 while(s->bits>=8){s->bits-=8;*s->p++=(B)(s->acc>>s->bits);}
}
IN void ue(Bits *s,U v){
 U n=31-__builtin_clz(v+1);
 put(s,0,n);put(s,v+1,n+1);
}
IN void align(Bits *s){if(s->bits)put(s,0,8-s->bits);}
IN U swap(U x){return __builtin_bswap32(x);}
#define Y ((B*)0x1b000000u)
#define UV (Y+4096*2160)
// A moving sail is drawn in source coordinates over the raw DCI fixture.
IN U pigment(int x,int y){
 if(x>=-1 && x<=1 && y>=0 && y<137)return 1;
 if(y>=6 && y<127 && x<=-4 && -x*2<y+4)return 2;
 if(y>=22 && y<127 && x>=4 && x*2<y-15)return 3;
 if(y>=134 && y<=147 && x>y-206 && x<208-y)return 1;
 if(y>=150 && y<173 && (y&3)==0 && x>-50 && x<50)return 1;
 return 0;
}
IN U paint(U original,U color,U channel){
 if(!color)return original;
 if(!channel)return color==1?25:color==2?223:174;
 if(channel==1)return color==1?142:color==2?99:58;
 return color==1?122:color==2?138:169;
}
IN U encode(B *base,U frame){
 Bits s={base+4,0,0};
 *s.p++=frame?0x41:0x65;
 ue(&s,0);ue(&s,frame?0:2);ue(&s,0);put(&s,frame,8);
 if(!frame)ue(&s,0);
 if(frame)put(&s,0,2);
 put(&s,0,frame?1:2);ue(&s,0);ue(&s,1);
 U skip=0;
 for(U y=0;y<100;y++)for(U x=0;x<239;x++){
    int dx=(int)(16*x)-(1232+(int)frame*4);
    int dy=(int)(16*y)-1088;
    int active=dx>=-96 && dx<=80 && dy>=0 && dy<176;
    if(frame && !active){skip++;continue;}
    if(frame){ue(&s,skip);skip=0;}
    ue(&s,frame?30:25);align(&s);
    // Encode one 16x16 block from a 4096x2160 NV12 surface.
    // Legal-range input avoids start codes inside the raw PCM blocks.
    B *l=Y+(280+y*16)*4096+136+16*x;
    B *uv=UV+(140+y*8)*4096+136+16*x;
    for(U j=0;j<16;j++)for(U k=0;k<16;k++)*s.p++=paint(l[4096*j+k],active?pigment(dx+(int)k,dy+(int)j):0,0);
    for(U c=0;c<2;c++)for(U j=0;j<8;j++)for(U k=0;k<8;k++)*s.p++=paint(uv[4096*j+k*2+c],active?pigment(dx+2*(int)k,dy+2*(int)j):0,c+1);
 }
 if(skip)ue(&s,skip);
 put(&s,1,1);align(&s);
 U size=s.p-base;
 *(U*)base=swap(size-4);
 return size;
}
U record(void){
 U *dir=(U*)0x18008000,*fat=(U*)0x18009000;
 U *head=(U*)0x18103000,*buf=(U*)0x19000000;
 if(!transfer(0,12382,1,dir)||dir[16]!=0x454b4154||dir[17]!=0x20202020||
    (dir[18]&0xffffff)!=0x504d54||dir[23]!=16777216||dir[22]>>16!=4)return 20;
 for(U i=0;i<2;i++){
    if(!transfer(0,8224+2047*i,5,fat))return 21;
    for(U j=4;j<515;j++)if(fat[j]!=j+1)return 22;
    if((fat[515]&0xfffffff)<0xffffff8)return 23;
 }
 // Read the entire raw 4096x2160 NV12 source into simulated RAM before
 // reusing the same scratch extent for this test movie.
 for(U i=0;i<25920;i+=512){
   U n=25920-i<512?25920-i:512;
   if(!transfer(0,12446+i,n,(U*)Y+i*128))return 28;
 }
 U sector=8;
 for(U f=0;f<120;f++){
    DIAG[1]=f;

    U size=encode((B*)buf,f),n=(size+511)/512;
    if(sector+n>32768)return 24;
    for(U j=size;j<n*512;j++)((B*)buf)[j]=0;
    head[154+f]=swap(size);head[278+f]=swap(sector*512);
    for(U j=0;j<n;j+=512){
       U k=n-j<512?n-j:512;
       if(!transfer(1,12446+sector+j,k,buf+128*j))return 25;
    }
    sector+=n;
    DIAG[2]=sector;
 }
 if(!transfer(1,12446,8,head))return 26;
 dir[18]=(dir[18]&0xff000000)|0x564f4d;
 if(!transfer(1,12382,1,dir))return 27;
 IO[26]=IO[27]=IO[22]=0;
 return 120;
}
