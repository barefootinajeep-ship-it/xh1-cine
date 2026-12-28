#import <AVFoundation/AVFoundation.h>
#include <zlib.h>
#include <unistd.h>
int main(int argc,char **argv){@autoreleasepool {
 if(argc!=3)return 1;
 FILE *f=fopen(argv[1],"rb");if(!f)return 2;
 NSError *e=nil;
 NSURL *url=[NSURL fileURLWithPath:@(argv[2])];
 AVAssetWriter *w=[[AVAssetWriter alloc]initWithURL:url fileType:AVFileTypeQuickTimeMovie error:&e];
 if(!w){NSLog(@"%@",e);return 3;}
 NSDictionary *settings=@{AVVideoCodecKey:AVVideoCodecTypeH264,AVVideoWidthKey:@3824,AVVideoHeightKey:@1600,AVVideoCompressionPropertiesKey:@{AVVideoAverageBitRateKey:@9000000,AVVideoMaxKeyFrameIntervalKey:@24,AVVideoAllowFrameReorderingKey:@NO,AVVideoProfileLevelKey:AVVideoProfileLevelH264HighAutoLevel}};
 AVAssetWriterInput *in=[AVAssetWriterInput assetWriterInputWithMediaType:AVMediaTypeVideo outputSettings:settings];
 AVAssetWriterInputPixelBufferAdaptor *a=[AVAssetWriterInputPixelBufferAdaptor assetWriterInputPixelBufferAdaptorWithAssetWriterInput:in sourcePixelBufferAttributes:@{(id)kCVPixelBufferPixelFormatTypeKey:@(kCVPixelFormatType_420YpCbCr8BiPlanarFullRange),(id)kCVPixelBufferWidthKey:@3824,(id)kCVPixelBufferHeightKey:@1600}];
 [w addInput:in];if(![w startWriting]){NSLog(@"%@",w.error);return 4;}
 [w startSessionAtSourceTime:kCMTimeZero];
 unsigned char *raw=malloc(9177600),*z=malloc(9177600);
 for(int i=0;i<120;i++){@autoreleasepool{
 unsigned len=0;uLongf size=9177600;
 if(!fread(&len,4,1,f)||len>9177600||fread(z,1,len,f)!=len||uncompress(raw,&size,z,len)||size!=9177600)return 5;
 int polls=0;
 while(!in.readyForMoreMediaData){if(++polls>5000||w.error){NSLog(@"%@",w.error);return 6;}usleep(2000);}
 CVPixelBufferRef p=NULL;
 if(CVPixelBufferPoolCreatePixelBuffer(NULL,a.pixelBufferPool,&p)!=0)return 7;
 CVPixelBufferLockBaseAddress(p,0);
 for(int j=0;j<2;j++){
 unsigned char *base=CVPixelBufferGetBaseAddressOfPlane(p,j);
 size_t stride=CVPixelBufferGetBytesPerRowOfPlane(p,j);
 for(int y=0;y<(1600>>j);y++)memcpy(base+y*stride,raw+(1600*j+y)*3824,3824);
 }
 CVPixelBufferUnlockBaseAddress(p,0);
 BOOL ok=[a appendPixelBuffer:p withPresentationTime:CMTimeMake(i,24)];
 CVPixelBufferRelease(p);if(!ok){NSLog(@"%@",w.error);return 8;}
 }}
 [in markAsFinished];[w endSessionAtSourceTime:CMTimeMake(120,24)];
 dispatch_semaphore_t s=dispatch_semaphore_create(0);
 [w finishWritingWithCompletionHandler:^{dispatch_semaphore_signal(s);}];
 dispatch_semaphore_wait(s,dispatch_time(DISPATCH_TIME_NOW,30*NSEC_PER_SEC));
 if(w.status!=AVAssetWriterStatusCompleted){NSLog(@"%@",w.error);return 9;}
 printf("H.264 export complete\n");return 0;
}}
