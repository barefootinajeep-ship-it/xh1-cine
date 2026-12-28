// Only for the single XPP simulator fixture.
typedef unsigned U;
typedef unsigned char B;
typedef unsigned short H;
#define IN static inline __attribute__((always_inline))
#define IO ((volatile H*)0xfff92200u)
#define DIAG ((volatile U*)0x18005000u)
IN U transfer(U write,U lba,U count,U *buf){
 volatile H *r=IO; volatile U *p=(volatile U*)r;
 if(!count || count>512 || lba>45500 || (write && lba!=12382 && (lba<12446||lba+count>45214)))return 0;
 r[22]=7;r[26]=0x7ff;r[27]=0x17ff;
 p[0]=(U)buf;p[1]=0x7200|(count<<16);p[2]=lba;p[3]=write?0x193a0027:0x123a0037;
 for(U i=0;i<200000;i++){
    U status=r[24];
    if(status&0x8002){
       r[24]=status;
       DIAG[0]=status;
       return (status&0x8002)==2;
    }
 }
 return 0;
}
