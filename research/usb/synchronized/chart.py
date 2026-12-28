import json,sys
from pathlib import Path
p=Path(sys.argv[1])
rows=json.loads(p.read_text())['frames']
start=rows[0]['frame_ms']
data=[[round((r['frame_ms']-start)/1000,3),round(r['edge'],3),round(r['difference'],3),r['focus'],r['status'],round(r['af_ms']-r['frame_ms'],1)] for r in rows]
page="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>X-H1 • USB preview</title>
<style>body{background:#10181b;color:#f6f3ec;font:16px/1.55 system-ui;margin:5vw auto;width:min(95%,1050px)}h1{font:normal 36px Georgia;margin:10px 0}small,output{color:#87d8ce;font:14px monospace}p{color:#bfcbcf;max-width:83ch}canvas,input{display:block;width:100%;accent-color:#87d8ce}canvas{height:450px;touch-action:pan-y}output{display:block;min-height:42px}input{margin:20px 0}</style>
<small>FUJIFILM X-H1 &nbsp; / &nbsp; USB PREVIEW</small><h1>Focus and image detail over time</h1>
<p id="intro"></p><canvas id="plot"></canvas><input type="range" aria-label="Frame" id="bar" min="0" value="0"><output id="info"></output>
<p>Edge strength and frame change use the center 160 × 120 pixels. Motion, lighting and texture can change both. The signed focus value has no verified distance scale. AF status is a raw camera code. The time axis starts when the Mac received the first frame.</p>
<script>
const data=DATA, end=data.at(-1)[0], plot=document.getElementById('plot'), bar=document.getElementById('bar'), c=plot.getContext('2d');
bar.max=data.length-1;
intro.textContent=data.length+' samples over '+end.toFixed(1)+' s at '+((data.length-1)/end).toFixed(1)+' fps. Move the slider or point to a frame to compare readings.';
function draw(){
 const w=plot.clientWidth, h=450, g=window.devicePixelRatio||1;plot.width=w*g;plot.height=h*g;c.scale(g,g);
 const x=t=>40+(w-55)*t/end;
 const current=data[+bar.value];
 c.font='13px system-ui';
 ['Edge strength','Frame change','Focus value','AF status'].forEach((s,i)=>{
 let top=27+i*103,A=data.map(d=>d[i+1]),hi=Math.max(1,...A),lo=Math.min(0,...A);if(i==3)hi=4;
 c.fillStyle='#e7eee9';c.fillText(s+'   '+current[i+1],4,top-9);
 c.strokeStyle='#36474b';c.fillStyle='#91a9ae';
 for(let k of [lo,hi]){let y=top+67*(hi-k)/(hi-lo);c.beginPath();c.moveTo(40,y);c.lineTo(w-15,y);c.stroke();c.fillText(k.toFixed(0),2,y+4)}
 c.beginPath();c.strokeStyle=['#82ded0','#f9ca82','#98b8ff','#faa0a0'][i];c.lineWidth=1.35;
 data.forEach((d,n)=>{let y=top+67*(hi-d[i+1])/(hi-lo);if(n&&i>=2)c.lineTo(x(d[0]),top+67*(hi-data[n-1][i+1])/(hi-lo));c.lineTo(x(d[0]),y)});c.stroke();
 });
 for(let j=0;j<6;j++){let t=end*j/5;c.fillText(t.toFixed(1)+'s',x(t)-15,435)}
 c.beginPath();c.strokeStyle='#fff';c.moveTo(x(current[0]),0);c.lineTo(x(current[0]),410);c.stroke();
 info.textContent='Frame '+(+bar.value+1)+'  /  '+current[0].toFixed(3)+' s  /  AF reply +'+current[5]+' ms';
}
plot.onpointermove=e=>{let t=(e.offsetX-40)/(plot.clientWidth-55)*end;bar.value=data.reduce((n,d,i)=>Math.abs(t-d[0])<Math.abs(t-data[n][0])?i:n,0);draw()};bar.oninput=draw;window.onresize=draw;draw();
</script></html>"""
p.with_suffix('.html').write_text(page.replace('DATA',json.dumps(data)))
