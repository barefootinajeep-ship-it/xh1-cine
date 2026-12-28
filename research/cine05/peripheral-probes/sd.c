typedef unsigned U;
typedef unsigned short H;
#define IO ((volatile H*)0xfff92200u)
#define OUT ((volatile U*)0x18005000u)
U job(U op,U block,U count){
 volatile H *r=IO;
 OUT[0]=r[24];
 if(!op)return 5;
 r[22]=7; r[26]=0x7ff; r[27]=0x17ff; U dma=0x19000000;
 volatile U *p=(volatile U*)r;p[0]=dma;p[1]=0x7200|(count<<16);
 p[2]=block;
 p[3]=op==1?0x123a0036:0x193a0026;
 for(U i=0;i<200000;i++){
    U status=r[24];
    if(status&32){r[24]=32;for(U j=0;j<128;j++)((U*)dma)[j]=p[8];}if((status&0x8002)!=0){r[24]=status;return status;}
 }
 return 0;
}
