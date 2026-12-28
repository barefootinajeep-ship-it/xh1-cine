"""Generate a controlled 24.000p variant of the existing 2.15 offline test.
The different programs share the Movie Mode row. No change to camera startup.
"""
from pathlib import Path
import sys
here=Path(__file__).resolve().parent
r=here.parent/'r6'
def load(name):return (r/name).read_text()
def put(name,s): (here/name).write_text(s)
def between(s,start,stop):
    assert s.count(start)==1 and s.count(stop)==1
    a=s.index(start)
    b=s.index(stop,a)
    return s[:a]+s[b:]
def replace(s,old,new):
    assert s.count(old)==1,old
    return s.replace(old,new)
def create():
    # Keep native DCI 24/50 carrier ID 14. Leave both the numeric rate badge
    # and the rate glyph stock. Hide the separate parent badge for this row.
    a=load('application.py')
    a=a.replace("import sensor\n","")
    a='\n'.join(v for v in a.splitlines() if not v.strip().startswith("'live_rate':") )+'\n'
    a=a.replace('59.94P','24P')
    a=replace(a,'(sensor.TABLE, sensor.TABLE + sensor.ROW * sensor.COUNT),','(0x1c2e608, 0x1c2e608+28*71),')
    a=replace(a,'(sensor.SENSOR, sensor.SENSOR + 26*1152),','(0x1cf9690, 0x1cf9690+26*1152),')
    a=replace(a,' + sensor.changes(image)','')
    a=replace(a,'    result = apply(image, edits)','''    result = apply(image, edits)
    # Prohibit all R6 sensor and rate changes, including timing helper indirections.
    for a, z in ((0x1a71000,0x1a85000),(0x1d027c0,0x1d03000),(0x1cf385c,0x1cf385c+118*56),
            (0x18d5000,0x18dca10),(0x18dca24,0x18e2000),(0x1925960,0x1925964),
            (0x1925a40,0x1925a44),(0x30dbe00,0x30dbe38),(0x2a00170,0x2a00174),
            (0x157ac48,0x157ac54)):
        need(result[a:z]==image[a:z],f'changed stock timing or badge at {a:#x}')''')
    put('application.py',a)
    x=load('movie_ui.S')
    x=between(x,'    blo 1f\n    cmp r2,#12','    state r1\n    ldr r1,[r1]')
    x=replace(x,'    cmp r2,#4\n    state r1','    cmp r2,#4\n    bne 1f\n    state r1')
    x=between(x,'    movwne r0,#0xf7c','1:\n    msr APSR_nzcvq,ip')
    x=x[:x.index('/* The LCD combines')].rstrip()+'\n'
    put('movie_ui.S',x)
    put('badges.py',load('badges.py').replace('FORMAT, RATE = 0xff000bbc, 0xff000838','FORMAT = 0xff000bbc'))
    # Only expose new sensor DMA origin in the matched custom row. Slot 36
    # reads 2976 active lines, following 40 leading rows. 728 = 40 + 688.
    x=load('scope.S')
    x=between(x,'/* Finish the normal','/* Width and height')
    x=x[:x.index('/* Run the frame counter')].rstrip()+'\n'
    x=replace(x,'parameter frame_period,   r0,24,60\nparameter timecode,       r3,24,60\n','')
    x=replace(x,'parameter sensor_width,','parameter sensor_top,     r3,0,728\nparameter sensor_width,')
    put('scope.S',x)
    x=load('mode_data.py')
    x=replace(x,'len(data)==38','len(data)==32')
    x=replace(x," 'frame_period':0x18de29c,'tc_counter':0x18d52d8,'timecode':0x18e03a4,"," 'sensor_top':0x1a50c00,")
    x=between(x,'special.update({','special.update(calls)').replace('special.update(calls)','calls={}')
    x=x.replace(",'orig_save = 0xcea81c;','orig_resume = 0xcea82c;'",'')
    x=replace(x,'    timing=bytearray(b[0x1cf385c:0x1cf3894])','''    timing=struct.unpack_from('<5I2B3H',b,0x1c2e608+36*28)
    need(timing==(1728,3750,3750,800,24000,2,1,104,40,670),'expected 24p line timing')
    need(timing[1]-timing[7]-timing[9]==2976,'DCI active lines')
    need(timing[8]+(2976-1600)//2==728,'DCI top')''')
    x=between(x,'        elif 0x1cf385c<=addr','    # The native geometry')
    x=x.replace('    blobs.append((0x30dbe00,timing))\n','')
    put('mode_data.py',x.replace('Based on Cine12-R4.', 'Cine R7 24p timing control.'))
    f=[v for v in load('movie.fields').splitlines() if not v.startswith(('018d52d8','018de29c','018e03a4','01cf38','032'))]
    f.append('01a50c00 matched 0030a0e3 d83200e3')
    put('movie.fields','\n'.join(sorted(f))+'\n')
    a=load('check_arm.py')
    a=replace(a,'{4:0, 8:0xff000838, 12:0xf7c}', '{4:0}')
    a=between(a,'    for status, mode, speed, fps, key in product','    return totals')
    a=replace(a,'from recorder_tests import arithmetic, counter, selector','from recorder_tests import arithmetic')
    a=replace(a,'isolation=selector(image, app), timecode=counter(image, app)',"isolation=check_native(image,app)")
    a=replace(a,'def main(base, overlay):',"""def check_native(image,app):
    ranges=[(0x1cf385c,0x1cf385c+118*56),(0x18d5100,0x18dca10),
            (0x18dca24,0x18e2000),(0x1a71000,0x1a85000),(0x1cf9690,0x1cf9690+26*1152),
            (0x1c2e608,0x1c2e608+28*71),(0x1bc2880,0x1bc2b00),(0x1bc5048,0x1bc5198),
            (0x1bd7850,0x1bd7f98),(0x1925960,0x1925964),(0x1925a40,0x1925a44),
            (0x2a00170,0x2a00174),(0x157ac48,0x157ac54),(0,0x40000)]
    for a,z in ranges:
        need(image[a:z]==app[a:z],f'changed native bytes {a:#x}')
    return dict(exact_ranges=len(ranges),exact_bytes=sum(z-a for a,z in ranges))
def main(base, overlay):""")
    put('check_arm.py',a)
    x=load('recorder_tests.py').split('def selector(stock, app):')[0]
    put('recorder_tests.py',x)
if __name__=='__main__':create()
