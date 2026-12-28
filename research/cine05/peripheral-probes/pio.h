// Only for the single XPP simulator fixture.
typedef unsigned U;
typedef unsigned char B;
typedef unsigned short H;
#define IN static inline __attribute__((always_inline))
#define IO ((volatile H*)0xfff92200u)
#define DIAG ((volatile U*)0x18005000u)
IN U transfer(U write,U lba,U count,U *buf){
 volatile H *r=IO; volatile U *p=(volatile U*)r;
 if(!count || count>512 || lba>45213 || (write && lba!=12382 && (lba<12446||lba+count>45214)))return 0;
 r[22]=7;r[26]=0x7ff;r[27]=0x17ff;
 p[0]=0x19000000;p[1]=0x7200|(count<<16);p[2]=lba;p[3]=write?0x193a0026:0x123a0036;
 U done=0,ready=write?16:32;
 for(U i=0;i<5000000;i++){
   U s=r[24];
   if(s&0x8000){DIAG[0]=s;return 0;}
   if(s&ready){
     if(done>=count)return 0;
     r[24]=ready;
     if(write){for(U j=0;j<128;j++)p[8]=*buf++;}
     else{for(U j=0;j<128;j++)*buf++=p[8];}
     ++done;
   }
   if(s&2){r[24]=s;r[26]=0;r[27]=0;r[22]=0;return done==count;}
 }
 DIAG[0]=r[24];DIAG[1]=done;return 0;
}
