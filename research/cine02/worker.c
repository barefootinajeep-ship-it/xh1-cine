/* Emulator ABI. The monitor supplies the LCD and maps output bits to contacts. */
#define FN(offset) (0x18010000u+(offset))
void tick(void){
 int *m=(int*)0x18005000u,*meter=m+16,*out=m+24,*in=m+32;
 if(!m[0]){
   ((int(*)(int,int,int*))FN(2156))(3840,2160,m+8);
   m[1]=0x43494e45;
   return;
 }
 ((void(*)(int*,int*,int*,void*))FN(9940))(meter,m+12,m+4,(void*)0x18100000u);
 in[0]=m[0];in[1]=1;in[2]=in[3]=-1;
 in[4]=500; /* uncalibrated placeholder, never report as a lens reading */
 in[5]=meter[2];in[6]=meter[5];in[7]=meter[6];in[8]=meter[7];
 in[11]=180;in[12]=120;in[13]=0; /* no physical settle feedback */
 ((void(*)(int*,int*,int*,void*,void*))FN(11636))(out,m+64,in,0,0);
 int valid=meter[3]>=500 && out[6]==2 && meter[0]>=310 && meter[0]<=410 &&
           meter[1]>=200 && meter[1]<=280;
 m[14]=valid?m[14]+1:0;
 m[15]=valid?0:m[15]+1;
 if(m[14]>=2)m[2]=1;
 if(m[15]>=2)m[2]=0;
 /* Each change of recording intent emits one half/full/release sequence. */
 if(m[7]!=m[50] && !m[51] && (!m[7]||m[2])){
   m[50]=m[7];m[51]=1;
 }
 m[3]=m[51];
 if(m[51])m[51]=(m[51]+1)%4;
}
