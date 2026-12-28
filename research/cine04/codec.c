typedef unsigned U;
void start(U w,U h){
 volatile U *p=(volatile U*)0xfff5c000;
 p[0]=0;p[2]=0x21;p[6]=(h<<16)|w;p[130]=0x04000400;
 p[7]=0x08000000;p[10]=0x08400000;p[11]=0x08001000;
 p[64]=0x01000000;p[65]=0x03000000;p[66]=0x05000000;
 p[128]=0x10001;
}
