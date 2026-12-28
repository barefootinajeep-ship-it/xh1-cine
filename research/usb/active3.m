// Temporary Fuji USB priority. Restore in finally. No object deletes.
#import <Foundation/Foundation.h>
#import <ImageCaptureCore/ImageCaptureCore.h>
static BOOL pending=NO;
static BOOL finished=NO,started=NO,opened=NO,closing=NO;
static NSMutableDictionary *report;
static ICCameraDevice *body;
static void finish(void){
 if(closing)return;
 closing=YES;
 if(opened){
   [body requestCloseSessionWithOptions:nil completion:^(NSError *e){
     dispatch_async(dispatch_get_main_queue(),^{report[@"closed"]=@(!e);finished=YES;});
   }];
 }else finished=YES;
}
static BOOL extract(NSData *d){
 // USB PTP DeviceInfo. Skip vendor description, read five AUINT16 arrays,
 // decode manufacturer, model and version only. Skip serial.
 if(d.length<9)return NO;
 const unsigned char *b=d.bytes;
 size_t p=9+2*(size_t)b[8]+2;
 NSMutableDictionary *out=[NSMutableDictionary dictionary];
 for (NSString *field in @[@"operations",@"events",@"properties",@"capture_formats",@"image_formats"]){
    if(p+4>d.length)return NO;
    uint32_t n=0;memcpy(&n,b+p,4);p+=4;
    if(n>4096 || 2*n>d.length-p)return NO;
    NSMutableArray *a=[NSMutableArray array];
    for(uint32_t i=0;i<n;i++,p+=2)[a addObject:[NSString stringWithFormat:@"0x%04x",b[p]+256*b[p+1]]];
    out[field]=a;
 }
 if(![out[@"operations"] containsObject:@"0x1001"])return NO;
 for (NSString *key in @[@"manufacturer",@"model",@"version"]){
   if(p>=d.length)break;
   unsigned n=b[p++];if(p+n*2>d.length)break;
   if(n)out[key]=[[NSString alloc]initWithBytes:b+p length:(n-1)*2 encoding:NSUTF16LittleEndianStringEncoding]?:@"";
   p+=2*n;
 }
 report[@"device_info"]=out;
 return YES;
}
#import <ImageIO/ImageIO.h>
#import <CommonCrypto/CommonDigest.h>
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
            unsigned char hash[32];CC_SHA256(last.bytes,(CC_LONG)last.length,hash);
            NSMutableString *hex=[NSMutableString string];
            for(int k=0;k<32;k++)[hex appendFormat:@"%02x",hash[k]];
            report[@"previewSHA256"]=hex;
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
@interface Reader:NSObject<ICDeviceBrowserDelegate>
@end
@implementation Reader
-(void)deviceBrowser:(ICDeviceBrowser*)b didAddDevice:(ICDevice*)d moreComing:(BOOL)more{
 if(started || ![d isKindOfClass:ICCameraDevice.class] || d.usbVendorID!=0x04cb || d.usbProductID!=0x02d7)return;
 started=YES;
 body=(ICCameraDevice*)d;
 report[@"usb"]=@"04cb:02d7";
 report[@"capabilities"]=d.capabilities?:@[];
 [body requestOpenSessionWithOptions:nil completion:^(NSError* e){
    dispatch_async(dispatch_get_main_queue(),^{
      if(e){report[@"session_error"]=@(e.code);finish();return;}
      opened=YES;
      report[@"capabilities"]=body.capabilities?:@[];
      if(![body.capabilities containsObject:ICCameraDeviceCanAcceptPTPCommands]){finish();return;}
      const uint8_t getInfo[]={12,0,0,0,1,0,1,16,0,0,0,0};
      [body requestSendPTPCommand:[NSData dataWithBytes:getInfo length:12] outData:nil completion:^(NSData *data,NSData *resp,NSError *err){
        dispatch_async(dispatch_get_main_queue(),^{
          if(err)report[@"query_error"]=@(err.code);
          else{
             if(resp.length>=8){const uint8_t *r=resp.bytes;report[@"response"]=@(r[6]+256*r[7]);}
             report[@"parsed"]=@(extract(data));
          }
          if([report[@"response"] intValue]==0x2001 && [report[@"parsed"] boolValue] &&
             [report[@"device_info"][@"operations"] containsObject:@"0x1014"]){
            report[@"observations"]=[NSMutableArray array];
            dispatch_after(dispatch_time(DISPATCH_TIME_NOW,900000000),dispatch_get_main_queue(),^{if(!closing)pending=YES;});
          }else finish();
        });
      }];
    });
 }];
}
-(void)deviceBrowser:(ICDeviceBrowser*)b didRemoveDevice:(ICDevice*)d moreGoing:(BOOL)more{
 if(d==body){report[@"removed"]=@YES;finished=YES;}
}
@end
int main(void){@autoreleasepool{
 report=[NSMutableDictionary dictionary];
 ICDeviceBrowser *browser=[ICDeviceBrowser new];
 __attribute__((objc_precise_lifetime)) Reader *reader=[Reader new];
 browser.delegate=reader;
 browser.browsedDeviceTypeMask=ICDeviceTypeMaskCamera|ICDeviceLocationTypeMaskLocal;
 [browser start];
 NSDate *limit=[NSDate dateWithTimeIntervalSinceNow:35];
 while(!finished && limit.timeIntervalSinceNow>0){waitms(20);if(pending){pending=NO;query(0);}}
 if(!finished){report[@"timeout"]=@YES;finish();[[NSRunLoop mainRunLoop]runUntilDate:[NSDate dateWithTimeIntervalSinceNow:2]];}
 [browser stop];
 NSData *json=[NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted error:nil];
 fwrite(json.bytes,1,json.length,stdout);puts("");
 return report[@"device_info"]?0:2;
}}
