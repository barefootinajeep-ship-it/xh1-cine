#include "io.h"
U start(void){
 U *dir=(U*)0x18008000,*code=(U*)0x18100000;
 if(!transfer(0,12318,1,dir) || dir[16]!=0x4c314858 || (dir[22]>>16)!=516)return 10;
 if(!transfer(0,45214,1,dir) || dir[16]!=0x454e4943 || dir[23]!=16384 || (dir[22]>>16)!=517)return 11;
 if(!transfer(0,45278,32,code))return 12;
 return ((U(*)(void))code)();
}
