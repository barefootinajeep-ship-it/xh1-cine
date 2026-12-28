#include "continuous.c"
#include <stdio.h>
#include <assert.h>
int main(void){
 uint8_t texture[320];unsigned seed=215;
 for(unsigned i=0;i<320;i++){seed=seed*1664525u+1013904223u;texture[i]=seed>>24;}
 Candidate face={1,92,1,0,500,texture+64,texture+64};
 Continuous t={0};
 assert(continuous(&t,0,500,1,0,&face,1)==500 && t.locked);
 Candidate pair[]={face,face};pair[1].id=2;pair[1].confidence=100;pair[1].right-=12;
 for(int i=1;i<=240;i++){
   pair[0].eye=(i%4!=0);pair[0].right=texture+64+i%5-2;
   assert(continuous(&t,42*i,500,1,0,pair,2)==500 && t.id==1);
 }
 assert(continuous(&t,10122,500,1,0,pair+1,1)==500 && t.id==1);
 face.right-=10;
 assert(continuous(&t,10164,500,1,0,&face,1)==500);
 assert(continuous(&t,10206,500,1,0,&face,1)==660);
 assert(continuous(&t,10248,660,1,0,&face,1)==660);
 assert(continuous(&t,10290,660,1,1,&face,1)==660 && !t.id);
 face.age=90;assert(continuous(&t,10332,500,1,0,&face,1)==500);
 face.age=0;
 int arrived[2]={0}; int sum=0,oldsum=0,n=0;
 for(int goal=100;goal<=900;goal+=10){
   for(int old=0;old<=1;old++){
     Continuous test={0};Hybrid base={0};int p=500,target=500,done=0,recorded=0;
     for(int ms=0;ms<2000;ms+=old?100:42){
       int step=old?50:21;
       p+=target>p+step?step:target<p-step?-step:target-p;
       if(p!=target)continue;
       int e=goal-p,d=(e+(e>=0?8:-8))/16;
       face.right=texture+64-d;face.settled_at=p;
       if(old){int out[4];U in[10]={FOLLOW,0,p,0,0,0,0,0,0,1};hybrid(out,&base,in,face.left,face.right);target=out[0];}
       else target=continuous(&test,ms,p,1,0,&face,1);
       if(abs_i(e)<=40 && target==p && !recorded){arrived[old]+=ms;recorded=1;}
       if(abs_i(e)<=40 && target==p && (old?base.locked:test.locked)){
          done=1;if(old)oldsum+=ms;else sum+=ms;break;
       }
     }
     if(!done){printf("failed %d %d %d %d\n",old,goal,p,target);return 1;}
   }
   n++;
 }
 printf("Mean first settled sample within 40 units %.1f ms vs %.1f ms.\n",(double)arrived[0]/n,(double)arrived[1]/n);
 printf("%d synthetic planes, mean declared lock %.1f ms (previous 100ms loop %.1f ms). 240 jitter frames, eye loss, competitor, stale sample, manual override passed.\n",n,(double)sum/n,(double)oldsum/n);
}
