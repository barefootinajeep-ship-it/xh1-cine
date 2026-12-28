/* Pure contrast controller for a *simulated* lens. No hardware or I/O.
   Inputs are the selector action, measured gradient, current position, reset.
   Output is the new virtual position, phase, best score and low count. */
#include "policy.h"
typedef uint32_t U;
enum {IDLE,SWEEP,PLUS,MINUS,RETURN,LOCK,WEAK};
typedef struct {U phase,goal,peak,at,center,reverse,low,lock_score,origin,turned;} Search;
_Static_assert(sizeof(Search)==40, "Search ABI");
static inline U down(U c,U d){return c>d?c-d:0;}
static inline U up(U c,U d){return c+d>1000?1000:c+d;}

/* Extra inputs compared with v7: planner travel budget per sample,
   plus a relaxed texture test used only while maintaining lock. */

void seek(U *out,Search *s,const U *in) {
    const U STEP=!in[6]?75:(in[6]>86?86:in[6]);
    U a=in[0],score=in[1],p=in[2];
    /* Keep a settled reference through a dropout or override if the lens
       stayed put. Interrupted sweeps are unsafe to resume. */
    if(in[3] || a==STOCK || (a!=FOLLOW && (s->phase!=LOCK || p!=s->goal)) ||
       a>REACQUIRE || p>1000 || score>51000) {
        s->phase=IDLE; s->low=0; s->peak=0; s->lock_score=0; s->goal=p;
    }
    if(a!=FOLLOW || p>1000 || score>51000) {
        out[0]=p; goto done;
    }
    if(s->phase==LOCK || s->phase==WEAK) {
        if(s->phase==LOCK && !in[7] && score*100<65*s->lock_score) ++s->low;
        else s->low=0;
        if(s->phase==WEAK && score>300) s->phase=IDLE;
        if(s->low>=2) s->phase=IDLE;
        if(s->phase!=IDLE) {out[0]=p; goto done;}
    }
    if(s->phase==IDLE) {
        s->peak=score; s->at=p; s->low=0;
        /* Probe toward the longer side of travel first. If that fails,
           resume the opposite sweep just beyond the original position. */
        s->reverse=p>500; s->origin=p; s->turned=0;
        s->goal=p; s->phase=SWEEP;
#ifdef AF7
        s->center=in[5]; /* Initial wide-gradient energy until refinement. */
#endif
    }
    if(p!=s->goal) goto move; /* no sample while in transit */
#ifdef AF7
    /* Confirm a sharp edge on two settled samples. This avoids driving
       through a clear peak just to measure a drop on its far side. */
    if(in[4]) {
        if(s->phase==RETURN && s->low==3 && score*100>=80*s->peak){
            s->phase=LOCK;s->low=0;s->lock_score=score;
        }else{
            s->phase=RETURN;s->low=3;s->peak=score;
        }
        s->goal=p;s->at=p;goto move;
    }
    if(s->phase==RETURN && s->low==3){
        s->phase=IDLE;s->low=0;s->goal=p;goto move;
    }
#endif
    if(s->phase==RETURN) {
        /* A prior peak is stale if the scene changed while returning. */
        if(score*100<s->peak*65) {
            s->phase=IDLE; s->low=0;
            goto move;
        }
        s->lock_score=score;
        s->phase=score>=300?LOCK:WEAK;
        goto move;
    }
    if(score>s->peak) {s->peak=score;s->at=p;}
    if(s->phase==SWEEP) {
#ifdef AF7
        /* A clear decline while the best sample is still the origin
           warrants testing the other direction even on a weak image.
           Turn once, and preserve the fallback scan for ambiguous data. */
        if(!s->turned && s->at==s->origin && p!=s->origin &&
           (s->reverse?s->origin<1000:s->origin>0) &&
           ((score*100<s->peak*88 && score+20<s->peak) ||
            (s->center>40 && in[5]*4<s->center*3))) {
            s->turned=1;s->reverse=!s->reverse;
            s->goal=s->reverse?down(s->origin,STEP):up(s->origin,STEP);
            goto move;
        }
#endif
        U end=s->reverse?p==0:p==1000;
        U passed=s->peak>900 && score*100<s->peak*65 && p!=s->at;
        /* Limit step size to 90 virtual units to sample narrow peaks. */
        if(!passed && !end) {
            s->goal=s->reverse?down(p,STEP):up(p,STEP);
            goto move;
        }
        U other=s->reverse?s->origin!=1000:s->origin!=0;
        U near_end=s->reverse?s->at<=STEP:s->at>=1000-STEP;
        /* A peak at the starting point has only been tested on one side.
           Before refining it, bracket it from the other direction too. */
        U unbracketed=passed && s->at==s->origin;
        if(!s->turned && other && (unbracketed ||
           (!passed && end && !(near_end && s->peak>1500)))) {
            s->turned=1; s->reverse=!s->reverse;
            s->goal=s->reverse?down(s->origin,STEP):up(s->origin,STEP);
            goto move;
        }
        s->center=s->at; s->goal=up(s->center,45); s->phase=PLUS;
    } else if(s->phase==PLUS) {
        s->goal=down(s->center,45); s->phase=MINUS;
    } else {
        s->goal=s->at; s->phase=RETURN;
    }
move:
    out[0]=s->goal;
done:
    out[1]=s->phase;out[2]=s->peak;out[3]=s->low;
}
