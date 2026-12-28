#import <AVFoundation/AVFoundation.h>
int main(int argc,char **argv){ @autoreleasepool {
 AVURLAsset *a=[AVURLAsset URLAssetWithURL:[NSURL fileURLWithPath:@(argv[1])] options:nil];
 AVAssetTrack *t=[a tracksWithMediaType:AVMediaTypeVideo].firstObject;
 if(!t||CMFormatDescriptionGetMediaSubType((__bridge CMFormatDescriptionRef)t.formatDescriptions.firstObject)!=kCMVideoCodecType_H264)return 1;
 NSError *e=nil;
 AVAssetReader *r=[[AVAssetReader alloc]initWithAsset:a error:&e];
 AVAssetReaderTrackOutput *o=[[AVAssetReaderTrackOutput alloc]initWithTrack:t outputSettings:@{(id)kCVPixelBufferPixelFormatTypeKey:@(kCVPixelFormatType_32BGRA)}];
 [r addOutput:o]; [r startReading];
 int count=0;
 CMSampleBufferRef s;
 while((s=[o copyNextSampleBuffer])){
 CVPixelBufferRef p=CMSampleBufferGetImageBuffer(s);
 if(!p || CVPixelBufferGetWidth(p)!=3824 || CVPixelBufferGetHeight(p)!=1600 || CMTimeCompare(CMSampleBufferGetPresentationTimeStamp(s),CMTimeMake(count,24)))return 2;
 CVPixelBufferLockBaseAddress(p,kCVPixelBufferLock_ReadOnly);
 unsigned char *row=(unsigned char*)CVPixelBufferGetBaseAddress(p)+800*CVPixelBufferGetBytesPerRow(p);
 int found=0;
 for(int x=0;x<239;x++){
   unsigned char *q=row+(x*16+8)*4;
   if(q[2]>210 && q[2]-q[0]>100){ if(x!=60+count)return 5; found++; }
 }
 CVPixelBufferUnlockBaseAddress(p,kCVPixelBufferLock_ReadOnly);
 if(found!=1){printf("Unexpected marker at %d count %d\n",count,found);return 6;}
 count++;CFRelease(s);
 }
 printf("AVFoundation %d frames, %.3f fps, %.3f seconds, status %ld\n",count,t.nominalFrameRate,CMTimeGetSeconds(a.duration),(long)r.status);
 if(r.error)NSLog(@"%@",r.error);
 return !(count==120 && r.status==AVAssetReaderStatusCompleted);
}}
