"""Independent, clocked virtual lens. No physical IO or camera communication.

Geometry and discrete motion follow OpenFugaku's generic X-mount XF18-55
preset. The linkage to this test machine has not been calibrated on X-H1.
"""
from dataclasses import dataclass
from enum import IntEnum

class Family(IntEnum):
    FEEDBACK=0x21
    FOCUS_STATE=0x23
    SPEED=0x54
    TARGET=0x56
    STOP=0x58

@dataclass(frozen=True)
class Reading:
    ms:int
    position:int

class Axis:
    minimum=0
    maximum=4000
    capacity=40
    def __init__(self,initial=2000):
        if type(initial)!=int or not 0<=initial<=4000:raise ValueError('bad initial position')
        self.origin=self.target=initial
        self.speed=self.capacity
        self.moving_speed=0
        self.last=self.start=0
        self.reported=None
        self.busy_until=0
        self.events=[]
        self.jam=False
        self.fault=None
    def position(self,ms):
        if type(ms)!=int or ms<self.last: raise ValueError('invalid lens clock')
        self.last=ms
        distance=self.target-self.origin
        travel=min(abs(distance),(ms-self.start)*self.moving_speed)
        return self.origin+(travel if distance>0 else -travel)
    def request(self,ms,family,value=0):
        if type(value)!=int or not 0<=value<=65535:raise ValueError('bad lens input')
        family=Family(family)
        pos=self.position(ms)
        if family in (Family.FEEDBACK,Family.FOCUS_STATE):
            observed=pos
            stamp=ms
            if self.fault=='stale':stamp=ms-100
            if self.fault=='invalid':observed=65535
            if self.fault=='disagree' and family==Family.FOCUS_STATE: observed=pos+1 if pos<4000 else pos-1
            self.reported=Reading(stamp,observed)
            answer=observed
        elif family==Family.SPEED:
            self.speed=self.capacity if value in (0,32767) else min(self.capacity,max(1,value//1000))
            answer=value
        else:
            signed=value if value<32768 else value-65536
            self.target=pos if family==Family.STOP else max(0,min(4000,signed))
            self.origin=pos
            self.start=ms
            self.moving_speed=0 if self.jam else self.speed
            remaining=abs(self.target-pos)
            self.busy_until=ms+max(1,(remaining+self.speed-1)//self.speed)
            answer=value
        self.events.append(dict(ms=ms,family=family.name,request=value,reply=answer,position=pos,target=self.target))
        return answer
    def busy(self,ms):
        return self.position(ms)!=self.target or ms<self.busy_until
