// Temporary Fuji live preview. Includes initiate and terminate open capture. No file writes or delete commands.
#import <Foundation/Foundation.h>
#import <ImageCaptureCore/ImageCaptureCore.h>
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
static void focus(unsigned i){
 if(!active||closing)return;
 static uint32_t fields[]={0xd171,0xd209,0x500a,0xd347};
 uint32_t p[]={16,0x10150001,commandID++,fields[i%4]};
 [body requestSendPTPCommand:[NSData dataWithBytes:p length:16] outData:nil completion:^(NSData *d,NSData *resp,NSError*e){
 dispatch_async(dispatch_get_main_queue(),^{
 if(!active||closing)return;
 const uint8_t *r=resp.bytes;
 unsigned rc=resp.length>=12?r[6]+256*r[7]:0;
 [report[@"observations"] addObject:@{@"property":@(fields[i%4]),@"response":@(rc),@"data":d.length<=24&&d?d.description:@"none"}];
 if(!rc||i==11){stopPreview();return;}
 dispatch_after(dispatch_time(DISPATCH_TIME_NOW,50000000),dispatch_get_main_queue(),^{focus(i+1);});
 });
 }];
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
      focus(0);
   });
 });
}
static void query(unsigned unused){
 NSArray *ops=report[@"device_info"][@"operations"];
 for(NSString *s in @[@"0x101c",@"0x1018",@"0x1008",@"0x1009"])if(![ops containsObject:s]){report[@"missing"]=s;finish();return;}
 if(![report[@"device_info"][@"model"] isEqual:@"X-H1"]){finish();return;}
 sendCmd(0x101c,^(unsigned rc,NSData *d,uint32_t tx){
    if(rc==0x2019 && unused<4){
      dispatch_after(dispatch_time(DISPATCH_TIME_NOW,600000000),dispatch_get_main_queue(),^{if(!closing)query(unused+1);});return;
    }
    if(rc!=0x2001){finish();return;}
    tid=tx;active=YES;
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW,350000000),dispatch_get_main_queue(),^{retrieve();});
 });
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
            dispatch_after(dispatch_time(DISPATCH_TIME_NOW,900000000),dispatch_get_main_queue(),^{if(!closing)query(0);});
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
 NSDate *limit=[NSDate dateWithTimeIntervalSinceNow:12];
 while(!finished && limit.timeIntervalSinceNow>0)
    [[NSRunLoop mainRunLoop]runUntilDate:[NSDate dateWithTimeIntervalSinceNow:0.1]];
 if(!finished){report[@"timeout"]=@YES;stopPreview();[[NSRunLoop mainRunLoop]runUntilDate:[NSDate dateWithTimeIntervalSinceNow:2]];}
 [browser stop];
 NSData *json=[NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted error:nil];
 fwrite(json.bytes,1,json.length,stdout);puts("");
 return report[@"device_info"]?0:2;
}}
