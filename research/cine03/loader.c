#include <stdint.h>
typedef uint32_t U;
#define IO ((volatile U*)0x18003000u)
#define SECTOR ((const uint8_t*)0x18004000u)
#define CARD_CODE 0x18010000u
enum {READ_BLOCK=1,CHECK_IMAGE,FAILED};
static inline U device(U op,U arg){return ((U(*)(U,U))0x18002000u)(op,arg);}
#define INL static inline __attribute__((always_inline))
INL U le16(const uint8_t *p){ return p[0]+(U)p[1]*256; }
INL U le32(const uint8_t *p){ return le16(p)+(le16(p+2)<<16); }
INL U find_entry(int dir) {
    U found=0;
    for(U i=0;i<512;i+=32) {
        const uint8_t *e=SECTOR+i;
        if(e[0]==0)break;
        if(e[0]==0xe5||e[11]==15)continue;
        /* Exactly XH1LAB or CINE.ARM in 8.3 short-name format. */
        int match=dir?(le32(e)==0x4c314858u && le32(e+4)==0x20204241u &&
                       le16(e+8)==0x2020u && e[10]==32):
                      (le32(e)==0x454e4943u && le32(e+4)==0x20202020u &&
                       le16(e+8)==0x5241u && e[10]==77);
        if(!match)continue;
        if(found || (e[11]&0x18)!=(dir?16:0) || (!dir && le32(e+28)!=16384))return 0;
        found=(le16(e+20)<<16)|le16(e+26);
    }
    return found;
}
INL int allocated(U table,U len,U cluster) {
    for(U mirror=0;mirror<2;mirror++) {
        if(!device(READ_BLOCK,table+mirror*len+(cluster>>7)))return 0;
        if((le32(SECTOR+(cluster&127)*4)&0x0fffffffu)<0x0ffffff8u)return 0;
    }
    return 1;
}
#define REQUIRE(ok,why) do{ if(!(ok)){device(FAILED,why);return;} }while(0)
void reset(void){
    REQUIRE(device(READ_BLOCK,0),1);
    REQUIRE(le16(SECTOR+510)==0xaa55 && SECTOR[450]==0x0c,2);
    U start=le32(SECTOR+454), count=le32(SECTOR+458);
    REQUIRE(start && start<IO[3] && count<=IO[3]-start && count>65536,3);
    REQUIRE(device(READ_BLOCK,start),1);
    U spc=SECTOR[13],reserved=le16(SECTOR+14),len=le32(SECTOR+36),root=le32(SECTOR+44);
    REQUIRE(le16(SECTOR+510)==0xaa55 && le16(SECTOR+11)==512 &&
            SECTOR[16]==2 && spc>=32 && spc<=128 && (spc&(spc-1))==0 &&
            le32(SECTOR+32)==count && reserved>0 && len && len<(count-reserved)/2,4);
    U table=start+reserved,data=table+2*len,clusters=(count-reserved-2*len)/spc;
    REQUIRE(clusters>=65525 && clusters+2<=len*128 && root==2,5);
    REQUIRE(allocated(table,len,root),6);
    REQUIRE(device(READ_BLOCK,data),1);
    U folder=find_entry(1);
    REQUIRE(folder>2 && folder<clusters+2,7);
    REQUIRE(allocated(table,len,folder),8);
    REQUIRE(device(READ_BLOCK,data+(folder-2)*spc),1);
    U file=find_entry(0);
    REQUIRE(file>2 && file<clusters+2 && file!=folder,9);
    REQUIRE(allocated(table,len,file),10);
    U first=data+(file-2)*spc;
    for(U i=0;i<32;i++) {
        REQUIRE(device(READ_BLOCK,first+i),1);
        U *to=(U*)CARD_CODE+128*i;
        for(U j=0;j<128;j++)to[j]=((const U*)SECTOR)[j];
    }
    REQUIRE(device(CHECK_IMAGE,first),11);
    ((void (*)(void))(CARD_CODE+12548))();
}
