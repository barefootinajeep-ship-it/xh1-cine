from pathlib import Path
s=Path('stream.m').read_text().replace('unsigned n=(op==0x101c)?2:1;', '''if(op==0x100b && (prop!=0x80000001u||value!=0))return 0;
 unsigned n=(op==0x101c||op==0x100b)?2:1;''')
assert 'op==0x100b &&' in s
s=s.replace('        [rows addObject:row];','''        [rows addObject:row];
        // Fuji preview handshake, only after decoding an active VGA preview.
        if(failed||[row[@"w"] intValue]!=640||[row[@"h"] intValue]!=480)break;
        unsigned ackPreview=sendPTP(0x100b,0x80000001u,0);
        row[@"release"]=@(ackPreview);
        if(ackPreview!=0x2001)break;''')
s=s.replace('@"0x1009",@"0x1016"', '@"0x1009",@"0x100b",@"0x1016"')
Path('refresh.m').write_text(s)
