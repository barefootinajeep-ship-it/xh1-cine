typedef unsigned U;
#define SERVICE ((U(*)(U,U))0x18002000u)
#define CORE(n) (0x18010000u+(n))
#define REQUIRE(x) do{if(!(x)){m[1]=-__LINE__;return;}}while(0)
void tick(void){
 U *m=(U*)0x18005000u;
 if(!m[0]){
    ((int(*)(int,int,U*))CORE(2156))(3840,2160,m+8);
    m[1]=0x43494e45;return;
 }
 m[1]=0;
 if(m[0]==1){
    REQUIRE(((int(*)(void*,U,int,int,void*,U))CORE(2248))((void*)0x18400000u,12441600,3840,2160,(void*)0x19200000u,9177600));
 }else if(m[0]==2){
    U *sector=(U*)0x18004000u;
    REQUIRE(m[2]>0 && m[2]<=8388608 && SERVICE(1,12382));
    REQUIRE(sector[16]==0x454b4154 && sector[17]==0x20202020 &&
       (sector[18]&0xffffff)==0x504d54 && sector[23]==m[2] && (sector[22]>>16)==4);
    U total=(m[2]+511)/512;
    for(U i=0;i<total;i+=512){
       m[3]=total-i>512?512:total-i;
       REQUIRE(SERVICE(7,12446+i));
    }
    sector[18]=(sector[18]&0xff000000)|0x564f4d;
    REQUIRE(SERVICE(9,12382));
 }else return;
 m[1]=1;
}
