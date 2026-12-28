static int duration=5;
static unsigned char previous[160*120];
static BOOL havePrev=NO;
static NSMutableDictionary *measure(NSData *data){
 if(data.length<4||data.length>16000000)return nil;
 CGImageSourceRef src=CGImageSourceCreateWithData((__bridge CFDataRef)data,NULL);
 if(!src)return nil;
 CGImageRef img=CGImageSourceCreateImageAtIndex(src,0,NULL);CFRelease(src);
 if(!img)return nil;
 int w=(int)CGImageGetWidth(img),h=(int)CGImageGetHeight(img);
 if(w<320||h<240||w>4096||h>4096){CGImageRelease(img);return nil;}
 unsigned char *px=calloc(w*h,1);
 CGColorSpaceRef cs=CGColorSpaceCreateDeviceGray();
 CGContextRef context=CGBitmapContextCreate(px,w,h,8,w,cs,kCGImageAlphaNone);
 CGColorSpaceRelease(cs);
 if(!context){free(px);CGImageRelease(img);return nil;}
 CGContextDrawImage(context,CGRectMake(0,0,w,h),img);
 CGContextRelease(context);CGImageRelease(img);
 double fine=0,wide=0,mu=0,sq=0,delta=0;int k=0;
 for(int y=h/2-60;y<h/2+60;y++)for(int x=w/2-80;x<w/2+80;x++){
    unsigned char *a=px+y*w+x;
    int v=a[0],dx=v-a[1],dy=v-a[w],bx=v-a[4],by=v-a[w*4];
    fine+=dx*dx+dy*dy;wide+=bx*bx+by*by;
    mu+=v;sq+=v*v;delta+=abs(v-previous[k]);previous[k++]=v;
 }
 unsigned char hash[32];CC_SHA256(px,w*h,hash);free(px);
 uint64_t tag;memcpy(&tag,hash,8);mu/=k;
 NSMutableDictionary *row=[@{@"w":@(w),@"h":@(h),@"bytes":@(data.length),@"pixel_id":[NSString stringWithFormat:@"%016llx",tag],@"mean":@(mu),@"contrast":@(sqrt(fmax(0,sq/k-mu*mu))),@"edge":@(sqrt(fine/k)),@"ratio":@(fine/(wide+1)),@"difference":@(havePrev?delta/k:0)} mutableCopy];
 havePrev=YES;
 return row;
}
static void live(void){
 NSMutableArray *rows=[NSMutableArray array]; report[@"frames"]=rows;
 double origin=now();report[@"origin"]=@(origin);
 for(int tr=0;tr<4&&!failed;tr++){
    unsigned rc=sendPTP(0x101c,0,0);
    if(rc==0x2019){waitms(250);continue;}
    if(rc!=0x2001)return;
    @try{
      waitms(250);
      double t=now();
      for(int j=0;now()-t<duration&&!failed&&!finished&&j<duration*18;j++)@autoreleasepool{
        double start=now();
        unsigned ack=sendPTP(0x1008,0x80000001,0);
        if(ack==0x2009||ack==0x2019){waitms(70);continue;}
        if(ack!=0x2001)break;
        if(sendPTP(0x1009,0x80000001,0)!=0x2001)break;
        double frame=now(); NSData *jpeg=last;
        int pos=get(0xd171); double posT=now();
        int status=get(0xd209);double afT=now();
        int mode=get(0x500a);
        NSMutableDictionary *row=measure(jpeg);
        if(!row)break;
        row[@"frame_ms"]=@((frame-origin)*1000);
        row[@"focus_ms"]=@((posT-origin)*1000);
        row[@"af_ms"]=@((afT-origin)*1000);
        row[@"focus"]=pos<0?[NSNull null]:@((int16_t)pos);
        row[@"status"]=@(status);row[@"mode"]=@(mode);
        [rows addObject:row];
        int pause=85-(int)((now()-start)*1000);if(pause>0)waitms(pause);
      }
    }@finally{
      report[@"terminated"]=@(sendPTP(0x1018,openid,0)==0x2001);
    }
    break;
 }
}
