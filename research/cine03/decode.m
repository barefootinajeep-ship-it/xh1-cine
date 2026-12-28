#import <AVFoundation/AVFoundation.h>
int main(int argc,char **argv){ @autoreleasepool {
 AVURLAsset *a=[AVURLAsset URLAssetWithURL:[NSURL fileURLWithPath:@(argv[1])] options:nil];
 AVAssetTrack *t=[a tracksWithMediaType:AVMediaTypeVideo].firstObject;
 if(!t)return 1;
 NSError *e=nil;
 AVAssetReader *r=[[AVAssetReader alloc]initWithAsset:a error:&e];
 AVAssetReaderTrackOutput *o=[[AVAssetReaderTrackOutput alloc]initWithTrack:t outputSettings:@{(id)kCVPixelBufferPixelFormatTypeKey:@(kCVPixelFormatType_32BGRA)}];
 [r addOutput:o]; [r startReading];
 int count=0;
 CMSampleBufferRef s;
 while((s=[o copyNextSampleBuffer])){
 CVPixelBufferRef p=CMSampleBufferGetImageBuffer(s);
 if(!p || CVPixelBufferGetWidth(p)!=956 || CVPixelBufferGetHeight(p)!=400 || CMTimeCompare(CMSampleBufferGetPresentationTimeStamp(s),CMTimeMake(count,24)))return 2;
 count++;CFRelease(s);
 }
 printf("AVFoundation %d frames, %.3f fps, %.3f seconds, status %ld\n",count,t.nominalFrameRate,CMTimeGetSeconds(a.duration),(long)r.status);
 if(r.error)NSLog(@"%@",r.error);
 return !(count==120 && r.status==AVAssetReaderStatusCompleted);
}}
