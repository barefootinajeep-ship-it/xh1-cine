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
// Read only the documented Fuji and standard capability fields.
// 0x1008 is restricted to the Fuji preview handle. Never copy object metadata.
typedef struct {uint16_t op;uint32_t param;} Request;
static const Request requests[]={
    {0x1014,0xd207},{0x1015,0xd207},{0x1014,0xd38c},{0x1015,0xd38c},{0x1014,0xd208},
    {0x1014,0xd171},{0x1014,0xd175},{0x1014,0xd209},
    {0x1015,0xd171},{0x1015,0xd175},{0x1015,0xd209},{0x1015,0x5009},
    {0x1015,0x500a},{0x1015,0x5008},{0x1015,0xd206},{0x1015,0xd17c},
    {0x1015,0xd17d},{0x1015,0xd347},{0x1015,0xd174},{0x1015,0xd025},
    {0x1008,0x80000001u},
    {0x1015,0xd171},{0x1015,0xd209},{0x1015,0xd175},
    {0x1014,0x5001}
};
static void query(unsigned idx){
    if(closing || finished)return;
    if(idx>=sizeof(requests)/sizeof(*requests)){finish();return;}
    Request q=requests[idx];
    NSString *op=[NSString stringWithFormat:@"0x%04x",q.op];
    if(![report[@"device_info"][@"operations"] containsObject:op]){finish();return;}
    uint32_t p=q.param;
    const uint8_t packet[]={16,0,0,0,1,0,q.op&255,q.op>>8,idx+1,0,0,0,p&255,(p>>8)&255,(p>>16)&255,p>>24};
    [body requestSendPTPCommand:[NSData dataWithBytes:packet length:sizeof(packet)] outData:nil completion:^(NSData *d,NSData *resp,NSError *e){
        dispatch_async(dispatch_get_main_queue(),^{
            if(closing || finished)return;
            NSMutableDictionary *entry=[@{@"op":op,@"param":[NSString stringWithFormat:@"0x%04x",p]} mutableCopy];
            [report[@"observations"] addObject:entry];
            if(e || resp.length<12){
                entry[@"error"]=e?@(e.code):@"missing response";finish();return;
            }
            const uint8_t *r=resp.bytes;
            unsigned rc=r[6]+256*r[7];
            entry[@"response"]=[NSString stringWithFormat:@"0x%04x",rc];
            if(r[4]!=3 || r[5]!=0){entry[@"error"]=@"invalid response";finish();return;}
            if(rc==0x2001 && q.op==0x1014){
                const uint8_t *b=d.bytes;
                if(d.length<6 || b[0]+256*b[1]!=p || b[4]>1){entry[@"error"]=@"invalid descriptor";finish();return;}
                entry[@"rw"]=@(b[4]);if(d.length<128)entry[@"desc"]=d.description;entry[@"type"]=[NSString stringWithFormat:@"0x%04x",b[2]+256*b[3]];
            }else if(rc==0x2001 && q.op==0x1015){
                entry[@"bytes"]=@(d.length);
                if(d.length<=32)entry[@"data"]=d.description;
                if(d.length==1 || d.length==2 || d.length==4){
                    uint32_t v=0;memcpy(&v,d.bytes,d.length);entry[@"scalar"]=@(v);
                }
            }else if(rc!=0x2001 && rc!=0x200a && rc!=0x2009 && rc!=0x2005 && rc!=0x2002){finish();return;}
            query(idx+1);
        });
    }];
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
            query(0);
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
