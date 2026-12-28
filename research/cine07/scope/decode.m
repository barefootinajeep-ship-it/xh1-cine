#import <AVFoundation/AVFoundation.h>
int main(int argc,char **argv){ @autoreleasepool {
 AVURLAsset *a=[AVURLAsset URLAssetWithURL:[NSURL fileURLWithPath:@(argv[1])] options:nil];
 AVAssetTrack *t=[a tracksWithMediaType:AVMediaTypeVideo].firstObject;
 if(!t||CMFormatDescriptionGetMediaSubType((__bridge CMFormatDescriptionRef)t.formatDescriptions.firstObject)!=kCMVideoCodecType_H264)return 1;
 NSError *e=nil;
 AVAssetReader *r=[[AVAssetReader alloc]initWithAsset:a error:&e];
 AVAssetReaderTrackOutput *o=[[AVAssetReaderTrackOutput alloc]initWithTrack:t outputSettings:@{(id)kCVPixelBufferPixelFormatTypeKey:@(kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange)}];
 [r addOutput:o]; [r startReading];
 NSData *src=[NSData dataWithContentsOfFile:@"reserve"];
 if(src.length!=16777216)return 10;
 const unsigned char *raw=src.bytes;
 int count=0;
 CMSampleBufferRef s;
 while((s=[o copyNextSampleBuffer])){
 CVPixelBufferRef p=CMSampleBufferGetImageBuffer(s);
 if(!p || CVPixelBufferGetWidth(p)!=3824 || CVPixelBufferGetHeight(p)!=1600 || CMTimeCompare(CMSampleBufferGetPresentationTimeStamp(s),CMTimeMake(count,24)))return 2;
 CVPixelBufferLockBaseAddress(p,kCVPixelBufferLock_ReadOnly);
 int mast=1232+count*4;
 for(int plane=0;plane<2;plane++){
   unsigned char *first=CVPixelBufferGetBaseAddressOfPlane(p,plane);
   size_t stride=CVPixelBufferGetBytesPerRowOfPlane(p,plane);
   int scale=plane?2:1;
   for(int y=0;y<1600/scale;y++){
     const unsigned char *expected=raw+(plane?4096*2160:0)+(280/scale+y)*4096+136;
     unsigned char *row=first+y*stride;
     int onBoat=(y*scale>=1088 && y*scale<1264);
     if(onBoat){
       if(memcmp(row,expected,mast-80)||memcmp(row+mast+80,expected+mast+80,3824-mast-80))return 7;
       if(!plane && y==1128 && (row[mast]!=25 || row[mast-10]!=223 || row[mast+8]!=174))return 8;
     }else if(memcmp(row,expected,3824)){printf("Mismatch %d %d %d\n",count,plane,y);return 9;}
   }
 }
 CVPixelBufferUnlockBaseAddress(p,kCVPixelBufferLock_ReadOnly);
 count++;CFRelease(s);
 }
 printf("AVFoundation %d frames, %.3f fps, %.3f seconds, status %ld\n",count,t.nominalFrameRate,CMTimeGetSeconds(a.duration),(long)r.status);
 if(r.error)NSLog(@"%@",r.error);
 return !(count==120 && r.status==AVAssetReaderStatusCompleted);
}}
