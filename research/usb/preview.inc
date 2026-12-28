#import <ImageIO/ImageIO.h>
static int commandID=1,attempt=0;
static BOOL active=NO;
static uint32_t tid=0;
typedef void (^Reply)(unsigned,NSData*,uint32_t);
static void sendCmd(uint16_t op, Reply reply){
 uint32_t p[5]={0};
 unsigned n=op==0x101c?2:1;
 p[0]=12+4*n;p[1]=1+((uint32_t)op<<16);p[2]=commandID++;
 p[3]=op==0x101c?0:op==0x1018?tid:0x80000001u;
 [body requestSendPTPCommand:[NSData dataWithBytes:p length:p[0]] outData:nil completion:^(NSData *d,NSData *resp,NSError *e){
 dispatch_async(dispatch_get_main_queue(),^{
    if(closing)return;
    uint32_t id=0;unsigned rc=0;
    if(resp.length>=12){
        const unsigned char *r=resp.bytes;
        if(r[4]==3 && !r[5]){rc=r[6]+256*r[7];memcpy(&id,r+8,4);}
    }
    [report[@"observations"] addObject:@{@"op":@(op),@"response":@(rc),@"bytes":@(d.length),@"error":@(e.code)}];
    reply(rc,d,id);
 });
 }];
}
static void stopPreview(void){
 if(!active){finish();return;}
 active=NO;
 sendCmd(0x1018,^(unsigned rc, NSData*d,uint32_t tx){
    report[@"terminated"]=@(rc==0x2001);finish();
 });
}
static void retrieve(void){
 if(!active||closing)return;
 sendCmd(0x1008,^(unsigned rc,NSData *d,uint32_t tx){
   if(!active)return;
   if((rc==0x2009||rc==0x2019) && ++attempt<10){
      dispatch_after(dispatch_time(DISPATCH_TIME_NOW,200000000),dispatch_get_main_queue(),^{retrieve();});return;}
   if(rc!=0x2001){stopPreview();return;}
   sendCmd(0x1009,^(unsigned r,NSData *data,uint32_t idx){
      if(r==0x2001 && data.length>4 && data.length<16000000){
         CGImageSourceRef source=CGImageSourceCreateWithData((__bridge CFDataRef)data,NULL);
         if(source){
            CGImageRef im=CGImageSourceCreateImageAtIndex(source,0,(__bridge CFDictionaryRef)@{(__bridge NSString*)kCGImageSourceShouldCacheImmediately:@YES});
            if(im){report[@"size"]=@[@(CGImageGetWidth(im)),@(CGImageGetHeight(im))];CGImageRelease(im);}
            CFRelease(source);
         }
      }
      stopPreview();
   });
 });
}
static void query(unsigned unused){
 NSArray *ops=report[@"device_info"][@"operations"];
 for(NSString *s in @[@"0x101c",@"0x1018",@"0x1008",@"0x1009"])if(![ops containsObject:s]){report[@"missing"]=s;finish();return;}
 if(![report[@"device_info"][@"model"] isEqual:@"X-H1"]){finish();return;}
 sendCmd(0x101c,^(unsigned rc,NSData *d,uint32_t tx){
    if(rc!=0x2001){finish();return;}
    tid=tx;active=YES;
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW,350000000),dispatch_get_main_queue(),^{retrieve();});
 });
}
