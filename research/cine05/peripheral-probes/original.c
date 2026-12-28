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
IN U encode(B *base,U frame){
 Bits s={base+4,0,0};
 *s.p++=frame?0x41:0x65;
 ue(&s,0);ue(&s,frame?0:2);ue(&s,0);put(&s,frame,8);
 if(!frame)ue(&s,0);
 if(frame)put(&s,0,2);
 put(&s,0,frame?1:2);ue(&s,0);ue(&s,1);
 U skip=0;
 for(U y=0;y<100;y++)for(U x=0;x<239;x++){
    U mark=x==60+frame && y>=28 && y<72;
    if(frame && !(y>=28 && y<72 && (x==59+frame || mark))){skip++;continue;}
    if(frame){ue(&s,skip);skip=0;}
    ue(&s,frame?30:25);align(&s);
    U grid=x%10==9 || y%10==0;
    U bar=y>=20 && y<25 && x>=49 && x<189;
    U foot=y>=76 && y<80 && x>=49 && x<189;
    U tile=x>=69 && x<169 && y>=34 && y<66;
    U line=y==49 || y==50;
    U l=bar?190:foot?35+(x-49)*7/5:line?100:grid?44:27;
    U cb=bar?50+((x-49)/20)*24:foot?128:tile?131:140;
    U cr=bar?182-((x-49)/20)*19:foot?128:tile?67:121;
    if(mark){l=196;cb=50;cr=170;}
    if(tile && !mark){
       U scale=(x-69)/25;
       for(U i=0;i<256;i++){
          U level=(((i>>4)^(i&15))>>scale)&1;
          *s.p++=level?176:83;
       }
    }else{
       for(U j=0;j<256;j++)*s.p++=l;
    }
    for(U j=0;j<64;j++)*s.p++=cb;
    for(U j=0;j<64;j++)*s.p++=cr;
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
