/* Offline continuous AF experiment. Pixel pairs must describe this face
   at the reported settled position. No device or I/O bindings. */
#include "cine.c"
typedef struct { unsigned id, seen, last, valid; int locked, pending; } Continuous;
typedef struct {
 unsigned id, confidence, eye, age, settled_at;
 const uint8_t *left, *right;
} Candidate;
int continuous(Continuous *s, unsigned now, int pos, int enabled, int manual,
               const Candidate *faces, unsigned count){
 if(!enabled || manual || pos<0 || pos>1000){
   *s=(Continuous){0}; return pos;
 }
 if(s->valid && (now==s->last || now-s->last>0x7fffffffu)) return pos;
 s->valid=1;s->last=now;
 if(s->id && now-s->seen>400){s->id=0;s->locked=0;s->pending=0;}
 const Candidate *pick=0;
 int best=-1,second=-1;
 if(!faces || count>MAX_FACES){s->pending=0;return pos;}
 for(unsigned i=0;i<count;i++){
   const Candidate *p=faces+i;
   if(!p->id || (s->id && s->id!=p->id) || p->confidence>100 ||
      p->confidence<(s->id?65u:85u) || p->age>50) continue;
   int score=p->confidence+(p->eye?5:0);
   if(score>best){second=best;best=score;pick=p;}else if(score>second)second=score;
 }
 if(!pick || (second>=0 && (s->id || best-second<8))){s->pending=0;return pos;}
 s->id=pick->id;s->seen=now;
 int d;
 if(pick->settled_at!=(unsigned)pos || !disparity(pick->left,pick->right,&d)){
   s->pending=0;return pos;
 }
 if(abs_i(d)<=2){s->locked=1;s->pending=0;return pos;}
 if(s->locked && (s->pending*d<=0 || abs_i(s->pending-d)>3)){
   s->pending=d;return pos;
 }
 s->pending=0;s->locked=0;
 int next=pos+d*16;
 return next<0?0:next>1000?1000:next;
}
