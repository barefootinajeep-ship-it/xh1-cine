#include "io.h"
U job(void){
 U *buf=(U*)0x19000000;
 if(!transfer(0,12382,1,buf) || buf[16]!=0x454b4154 || buf[23]!=16777216 || buf[22]>>16!=4)return 1;
 for(U i=0;i<128*8;i++)buf[i]=i+39;
 if(!transfer(1,12446,8,buf))return 2;
 if(!transfer(0,12446,8,buf+2048))return 3;
 for(U i=0;i<128*8;i++)if(buf[i+2048]!=i+39)return 4;
 return 9;
}
