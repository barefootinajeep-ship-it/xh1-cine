from pathlib import Path
s=Path('../usb/active3.m').read_text()
s=s[:s.index('static void live')]+Path('stream.inc').read_text()+s[s.index('static void query'):]
s=s.replace('int main(void){@autoreleasepool{','int main(int argc,char**argv){@autoreleasepool{if(argc==2)duration=MIN(50,MAX(2,atoi(argv[1])));').replace('SinceNow:35','SinceNow:duration+35').replace('op==0x101c||op==0x100e','op==0x101c')
s=s.replace('NSData *json=[NSJSONSerialization','[report removeObjectForKey:@"observations"];NSData *json=[NSJSONSerialization').replace('NSJSONWritingPrettyPrinted','0')
Path('stream.m').write_text(s)
