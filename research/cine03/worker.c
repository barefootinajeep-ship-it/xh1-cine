// Strictly for the emulator. All calls terminate in monitor.py.
typedef unsigned U;
#define SERVICE ((U(*)(U,U))0x18002000u)
#define CORE(n) (0x18010000u+(n))
#define REQUIRE(x) do{if(!(x)){m[1]=-__LINE__; return;}}while(0)
static inline U be(U n){return __builtin_bswap32(n);}
void tick(void){
 int *m=(int*)0x18005000u,*meter=m+16,*out=m+24,*in=m+32;
 U *head=(U*)0x18020000u;
 int f=m[0]-1;
 if(f<0){
    ((int(*)(int,int,int*))CORE(2156))(3840,2160,m+8);
    m[1]=0x43494e45;
    m[52]=8;
    return;
 }
 m[1]=0;
 REQUIRE(f==m[53] && f<=120);
 if(f==120){
    U *sector=(U*)0x18004000u;
    REQUIRE(SERVICE(1,12382));
    REQUIRE(sector[16]==0x454b4154 && sector[17]==0x20202020 &&
       (sector[18]&0xffffff)==0x504d54 && sector[23]==8388608 &&
       (sector[22]>>16)==4);
    REQUIRE(SERVICE(8,8));
    sector[18]=(sector[18]&0xff000000)|0x564f4d;
    REQUIRE(SERVICE(9,12382));
    m[1]=2;
    return;
 }
 if(f%3==0){
    U position=SERVICE(4,0);
    REQUIRE(position<=4000);
    m[12]=position;
    m[4]=!f;m[5]=360;m[6]=244;
    ((void(*)(int*,int*,int*,void*))CORE(9940))(meter,m+56,m+4,(void*)0x18100000u);
    in[0]=m[2];in[1]=1;in[2]=in[3]=-1;in[4]=position/4;
    in[5]=meter[2];in[6]=meter[5];in[7]=meter[6];in[8]=meter[7];
    in[9]=75;in[11]=180;in[12]=120;in[13]=meter[3]>=500 && (!f || m[13]==(int)position);
    // Reopen contrast acquisition after two settled low-detail samples.
    if(in[13] && m[25]==0 && m[59]>500 && meter[2]*2<m[59])m[60]++;
    else m[60]=0;
    if(m[60]>=2){in[2]=180;in[3]=120;m[59]=m[60]=0;}
    ((void(*)(int*,int*,int*,void*,void*))CORE(11636))(out,m+64,in,0,0);
    if(out[1]==0 && in[13] && meter[2]>m[59])m[59]=meter[2];
    REQUIRE((U)out[0]<=1000);
    m[13]=4*out[0];
    if(in[13] && m[13]!=(int)position)REQUIRE(SERVICE(5,m[13]));
 }
 // 960x540 RGBA to centered 956x400, no rescale or matte.
 U *from=(U*)0x18300000u,*to=(U*)0x18600000u;
 for(U y=70;y<470;y++)for(U x=2;x<958;x++)*to++=from[y*960+x];
 U n=SERVICE(6,f);
 REQUIRE(n>128 && n<=131072);
 U count=(n+511)/512;
 REQUIRE(m[52]+count<=16384u);
 head[m[50]+f]=be(n);
 head[m[51]+f]=be(m[52]*512);
 m[54]=count;
 REQUIRE(SERVICE(7,12446+m[52]));
 m[52]+=count;
 m[53]++;
 m[1]=1;
}
