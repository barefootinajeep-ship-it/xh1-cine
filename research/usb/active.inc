#import <ImageIO/ImageIO.h>
static unsigned txid=1,openid=0;
static NSData *last;
static BOOL failed=NO;
static double now(void){return NSProcessInfo.processInfo.systemUptime;}
static void waitms(int ms){[[NSRunLoop mainRunLoop]runUntilDate:[NSDate dateWithTimeIntervalSinceNow:ms/1000.]];}
static unsigned sendPTP(unsigned op,unsigned prop,unsigned value){
 unsigned n=(op==0x101c||op==0x100e)?2:1;
 uint32_t p[]={12+n*4,1+(op<<16),txid++,prop,0};
 uint16_t w=value;
 NSData* payload=op==0x1016?[NSData dataWithBytes:&w length:2]:nil;
 __block BOOL done=NO;__block unsigned rc=0;
 last=nil;
 double start=now();
 [body requestSendPTPCommand:[NSData dataWithBytes:p length:p[0]] outData:payload completion:^(NSData*d,NSData*r,NSError*e){
   dispatch_async(dispatch_get_main_queue(),^{
      if(done)return;
      if(!e&&r.length>=12){const uint8_t *b=r.bytes;if(b[4]==3&&b[5]==0){
         rc=b[6]+256*b[7];if(op==0x101c&&rc==0x2001)memcpy(&openid,b+8,4);
      }}
      last=d;done=YES;
   });
 }];
 while(!done&&now()-start<2.5&&!finished)waitms(4);
 done=YES;
 NSMutableDictionary *entry=[@{@"op":@(op),@"parameter":@(prop),@"response":@(rc),@"length":@(last.length),@"time":@(now())} mutableCopy];
 if(op==0x1015&&last.length==2){uint16_t v;memcpy(&v,last.bytes,2);entry[@"read"]=@(v);}
 if(op==0x1016)entry[@"set"]=@(value);
 [report[@"observations"] addObject:entry];
 if(!rc)failed=YES;
 return rc;
}
static int get(unsigned k){
 if(sendPTP(0x1015,k,0)!=0x2001||last.length!=2)return -1;
 uint16_t v;memcpy(&v,last.bytes,2);return v;
}
static BOOL set(unsigned k,unsigned val){return sendPTP(0x1016,k,val)==0x2001;}
static void live(void){
 for(int i=0;i<4;i++){
    unsigned rc=sendPTP(0x101c,0,0);
    if(rc==0x2019){waitms(350);continue;}
    if(rc!=0x2001)return;
    @try{
      for(int j=0;j<10;j++){
        waitms(150);
        unsigned ack=sendPTP(0x1008,0x80000001,0);
        if(ack==0x2009||ack==0x2019)continue;
        if(ack!=0x2001)break;
        if(sendPTP(0x1009,0x80000001,0)==0x2001&&last.length>4&&last.length<16000000){
            CGImageSourceRef src=CGImageSourceCreateWithData((__bridge CFDataRef)last,NULL);
            if(src){CGImageRef img=CGImageSourceCreateImageAtIndex(src,0,(__bridge CFDictionaryRef)@{(__bridge NSString*)kCGImageSourceShouldCacheImmediately:@YES});
            if(img){report[@"size"]=@[@(CGImageGetWidth(img)),@(CGImageGetHeight(img))];CGImageRelease(img);}
            CFRelease(src);}
        }
        break;
      }
      if(!failed){get(0xd171);get(0xd209);}
    }@finally{
      report[@"terminated"]=@(sendPTP(0x1018,openid,0)==0x2001);
    }
    break;
 }
}
static void query(unsigned unused){
 NSArray *ops=report[@"device_info"][@"operations"];
 for(NSString *s in @[@"0x101c",@"0x1018",@"0x1008",@"0x1009",@"0x1016"])if(![ops containsObject:s]){report[@"missing"]=s;finish();return;}
 if(![report[@"device_info"][@"model"] isEqual:@"X-H1"]){finish();return;}
 int priority=get(0xd207);
 report[@"initialPriority"]=@(priority);
 if(priority!=1||get(0xd38c)!=1){finish();return;}
 @try{
    if(set(0xd207,2)&&get(0xd207)==2){
      waitms(300);
      get(0x500a);get(0xd209);get(0xd171);
      live();
    }
 }@finally{
    set(0xd207,priority);
    report[@"finalPriority"]=@(get(0xd207));
    finish();
 }
}
