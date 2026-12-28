#import <AVFoundation/AVFoundation.h>
int main(){@autoreleasepool{
  unsigned hits=0;
  for (AVCaptureDevice *dev in [AVCaptureDevice devicesWithMediaType:AVMediaTypeVideo]){
    NSString *s=[NSString stringWithFormat:@"%@ %@",dev.localizedName,dev.manufacturer];
    if([s localizedCaseInsensitiveContainsString:@"fuji"]||[s localizedCaseInsensitiveContainsString:@"X-H1"]){hits++;}
  }
  printf("FUJI video inputs: %u\n",hits);
}return 0;}
