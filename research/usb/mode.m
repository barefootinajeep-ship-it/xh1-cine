// Fixed, read-only GetDeviceInfo, property checks and Fuji preview availability only.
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
            finish();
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
 if(!finished){report[@"timeout"]=@YES;finish();[[NSRunLoop mainRunLoop]runUntilDate:[NSDate dateWithTimeIntervalSinceNow:2]];}
 [browser stop];
 NSData *json=[NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted error:nil];
 fwrite(json.bytes,1,json.length,stdout);puts("");
 return report[@"device_info"]?0:2;
}}
