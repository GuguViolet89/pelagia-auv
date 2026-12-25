import * as T from './vendor/three.module.js';
import {OrbitControls} from './vendor/OrbitControls.js';
const $=id=>document.getElementById(id), view=$('view'), pi=Math.PI;
const vec=(...a)=>new T.Vector3(...a), pos=([x,y,d])=>vec(x,-d,-y);
const scene=new T.Scene(), cam=new T.PerspectiveCamera(45,1,.035,280);
const renderer=new T.WebGLRenderer({antialias:true,alpha:true});
view.append(renderer.domElement);
renderer.setPixelRatio(Math.min(devicePixelRatio,1.65));
new ResizeObserver(()=>{cam.aspect=view.clientWidth/view.clientHeight;cam.updateProjectionMatrix();renderer.setSize(view.clientWidth,view.clientHeight)}).observe(view);
const orbit=new OrbitControls(cam,renderer.domElement);
orbit.enableDamping=true;orbit.minDistance=1.3;orbit.maxDistance=130;orbit.maxPolarAngle=pi*.72;
const fog=scene.fog=new T.FogExp2(0x09627a,.044);
function part(parent,g,m,x=0,y=0,z=0){
 const o=new T.Mesh(g,typeof m==='object'?m:new T.MeshStandardMaterial({color:m,roughness:.5}));
 o.position.set(x,y,z);parent.add(o);return o;
}
const sphere=new T.SphereGeometry(1,40,24),box=new T.BoxGeometry();
function oval(parent,m,x,y,z,a,b,c){const o=part(parent,sphere,m,x,y,z);o.scale.set(a,b,c);return o}
function block(parent,m,x,y,z,a,b,c){const o=part(parent,box,m,x,y,z);o.scale.set(a,b,c);return o}
function tube(parent,m,x,y,z,r,l,r2=r){
 const o=part(parent,new T.CylinderGeometry(r,r2,l,48),m,x,y,z);o.rotation.z=-pi/2;return o
}
const basic=(color,opacity=1)=>new T.MeshBasicMaterial({color,transparent:opacity<1,opacity,depthWrite:opacity===1});
const sky=part(scene,new T.SphereGeometry(180,48,24),new T.ShaderMaterial({
 side:T.BackSide,depthWrite:false,uniforms:{t:{value:0}},
 vertexShader:'varying vec3 v;void main(){v=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
 fragmentShader:`varying vec3 v;uniform float t;
 void main(){
 vec3 n=normalize(v); float k=smoothstep(-.52,.64,n.y);
 float b=atan(n.z,n.x)+n.y*.18;
 float ray=pow(.52+.48*sin(22.*b+t*.17+sin(b*37.+t*.13)),4.)*.09+.07*sin(8.*b+t*.11);
 vec3 c=mix(vec3(.014,.305,.397),vec3(.015,.54,.67),k);
 c+=vec3(.29,.39,.32)*max(0.,n.y+.19)*(ray*3.5+.82);
 gl_FragColor=vec4(c,1.);}`
}));
scene.add(new T.HemisphereLight(0xd8fdff,0x5490ab,2));
const sun=new T.DirectionalLight(0xfff7da,2.55);sun.position.set(-8,17,5);scene.add(sun);
const boat=new T.Group();scene.add(boat);
const amber=0xffac11, black=0x17232e, gray=0xd5e3ea,glow=basic(0x73ffed);
tube(boat,amber,.025,0,0,.145,1.07);
oval(boat,amber,.56,0,0,.244,.145,.145);
tube(boat,black,-.60,0,0,.145,.19,.064);
for(const x of [-.485,-.36,.415,.508])tube(boat,black,x,0,0,.147,.026);
tube(boat,gray,-.424,0,0,.147,.095);
tube(boat,black,.65,0,0,.137,.044,.143);
oval(boat,black,.72,0,0,.096,.112,.112);
tube(boat,gray,.798,0,0,.054,.028);
tube(boat,0x142639,.815,0,0,.044,.018);
tube(boat,glow,.825,0,0,.026,.002);
for(const sign of [-1,1]){
 block(boat,black,-.585,0,.192*sign,.16,.019,.235).rotation.y=-.3*sign;
 block(boat,amber,-.605,0,.30*sign,.154,.021,.029).rotation.y=-.3*sign;
 block(boat,amber,-.575,.161*sign,0,.15,.18,.024).rotation.z=.34*sign;
 block(boat,black,-.604,.249*sign,0,.15,.028,.025).rotation.z=.34*sign;
 oval(boat,black,.272,0,sign*.141,.076,.067,.016);
 oval(boat,glow,.272,0,sign*.155,.036,.036,.005);
 oval(boat,basic(sign===1?0xff5940:0x45ffd0),-.597,.012,.301*sign,.017,.009,.01);
}
for(const x of [-.245,.245]){
 let ring=part(boat,new T.CylinderGeometry(.072,.072,.018,36),black,x,.14,0);
 part(boat,new T.CylinderGeometry(.048,.048,.019,36),0x475660,x,.142);
 for(let k=-2;k<=2;k++)block(boat,black,x+k*.016,.153,0,.005,.005,.08);
}
block(boat,black,-.065,.158,0,.144,.06,.07);
block(boat,glow,-.065,.19,0,.105,.009,.043);
const rotor=new T.Group();boat.add(rotor);rotor.position.x=-.751;
tube(boat,gray,-.714,0,0,.029,.143);
for(let i=0;i<4;i++){let a=i*pi/2;const blade=oval(rotor,0xb9c6cb,0,.063*Math.cos(a),.063*Math.sin(a),.016,.067,.026);blade.rotation.x=a;blade.rotateY(.46)}
part(boat,new T.TorusGeometry(.139,.011,10,48),black,-.747).rotation.y=pi/2;
const decal=document.createElement('canvas');decal.width=512;decal.height=100;
const d=decal.getContext('2d');d.fillStyle='#132532';d.font='bold 78px monospace';d.fillText('AUV–01',42,79);
const ink=new T.CanvasTexture(decal);
part(boat,new T.PlaneGeometry(.395,.078),new T.MeshBasicMaterial({map:ink,transparent:true,depthWrite:false}),-.064,0,.147);
const light=new T.PointLight(0xafffff,.28,2);light.position.set(.88,0,0);boat.add(light);
let rand=173;
function rng(){rand=(Math.imul(rand,1664525)+1013904223)>>>0;return rand/4294967296}
const particles=new T.BufferGeometry();
particles.setAttribute('position',new T.Float32BufferAttribute(Array.from({length:4500},()=>[rng()*78-39,-rng()*18,rng()*60-30]).flat(),3));
const dust=new T.Points(particles,new T.PointsMaterial({color:0xb2fafa,transparent:true,opacity:.52,size:.026,depthWrite:false}));scene.add(dust);
const sand=new T.PlaneGeometry(320,320,224,224);sand.rotateX(-pi/2);
const verts=sand.attributes.position,colors=[];
for(let i=0;i<verts.count;i++){
 const x=verts.getX(i),z=verts.getZ(i);
 verts.setY(i,.085*Math.sin(x*.9+Math.sin(z*.6))+.04*rng());
 let v=.53+.11*Math.sin(x*.45+Math.cos(z*.68))+.12*rng();
 colors.push(.21*v,.48*v,.51*v)
}
sand.setAttribute('color',new T.Float32BufferAttribute(colors,3));sand.computeVertexNormals();
part(scene,sand,new T.MeshStandardMaterial({vertexColors:true,flatShading:true}),0,-18,0);
const grid=new T.GridHelper(90,45,0x78eae5,0x78eae5);grid.position.y=-17.84;grid.material.transparent=true;grid.material.opacity=.18;scene.add(grid);
const env=new T.Group();scene.add(env);
const reefMat=new T.MeshStandardMaterial({vertexColors:true,flatShading:true,roughness:1});
const rockGeo=new T.DodecahedronGeometry(1,0);
const outcrops=new T.InstancedMesh(rockGeo,new T.MeshStandardMaterial({flatShading:true}),1200);
scene.add(outcrops);
function reefs(cfg){
 let count=0;const rock=new T.Object3D();
 for(const child of [...env.children]){env.remove(child);child.geometry.dispose()}
 rand=cfg.seed+17;
 for(const [x,y,r,h] of cfg.reefs){
  const geo=new T.CylinderGeometry(r*.92,r,h,22,16),p=geo.attributes.position,colors=[];
  for(let i=0;i<p.count;i++){
   let a=p.getX(i),b=p.getY(i),c=p.getZ(i),u=b/h+.5,
       f=.93+.04*Math.sin(7*a+5*b+3*c)+.05*Math.sin(a-c+b*3)-.12*u**4;
   p.setXYZ(i,a*f,b-u**5*.28*(1+Math.cos(a*2+c)),c*f);
   const k=.42+.24*Math.sin(1.3*b)+.15*rng()+b/h*.46;
   colors.push(.14*k+.04*u**5,.27*k+.10*u**5,.32*k+.024*u**5);
  }
  geo.setAttribute('color',new T.Float32BufferAttribute(colors,3));geo.computeVertexNormals();
  part(env,geo,reefMat,x,h/2-18,-y);
  for(let j=0;j<26;j++){
    let a=rng()*2*pi,d=r*(.32+.46*rng()),size=r*(.08+.16*rng());
    rock.position.set(x+d*Math.cos(a),h-18-.18,-y+d*Math.sin(a));
    rock.scale.set(size*1.3,size*(.5+rng()),size);
    rock.rotation.set(rng(),a,rng());rock.updateMatrix();
    outcrops.setMatrixAt(count,rock.matrix);
    outcrops.setColorAt(count++,new T.Color().setHSL(.41+.12*rng(),.35,.14+rng()*.14));
  }
 }
 outcrops.count=count;outcrops.instanceMatrix.needsUpdate=true;outcrops.instanceColor.needsUpdate=true;outcrops.computeBoundingSphere()
}
function line(color,opacity=1){
 const l=new T.Line(new T.BufferGeometry(),new T.LineBasicMaterial({color,transparent:true,opacity,fog:false}));
 scene.add(l);return l
}
const path=line(0x56ffda),guide=new T.Line(new T.BufferGeometry(),new T.LineDashedMaterial({color:0xffdf98,dashSize:.42,gapSize:.31,transparent:true,opacity:.7,fog:false}));scene.add(guide);
function points(l,pts){l.geometry.dispose();l.geometry=new T.BufferGeometry().setFromPoints(pts)}
function mark(col){
 let m=new T.Group();scene.add(m);
 const mat=basic(col,.83);mat.fog=false;
 for(const r of [.38,.63])part(m,new T.TorusGeometry(r,.023,8,56),mat).rotation.x=pi/2;
 part(m,new T.OctahedronGeometry(.2),mat);return m
}
const goal=mark(0xffbb55),start=mark(0x5cf1ce);
let mode='follow',data=null,lastVersion=0,statusTimer,previous=null;
function setView(id){
 mode=id;
 for(const name of ['follow','overview','top'])$(name).classList.toggle('on',name===id);
 $('viewmode').textContent=$(id).textContent+'视角';
 if(!data)return;
 const a=pos(data.mission.start),b=pos(data.mission.target);
 let center=a.clone().add(b).multiplyScalar(.5);
 let zoom=Math.max(15,a.distanceTo(b)*1.66/Math.min(1,cam.aspect));
 let delta=id==='top'?vec(0,zoom,.01):vec(.3,.75,1).normalize().multiplyScalar(zoom);
 if(id==='follow'){center=boat.position.clone();delta=vec(-.96,.99,3.15).multiplyScalar(Math.max(1,.86/cam.aspect))}
 orbit.target.copy(center);cam.position.copy(center).add(delta);orbit.update();
 start.visible=id!=='follow';fog.density=id==='follow'?.047:.009;
}
for(const id of ['follow','overview','top'])$(id).onclick=()=>setView(id);
function minimap(){
 const ctx=$('map').getContext('2d'),cfg=data.mission;
 ctx.setTransform(2,0,0,2,0,0);ctx.clearRect(0,0,188,142);
 ctx.fillStyle='#9bd6df';ctx.font='10px monospace';ctx.fillText('N ↑',8,15);
 ctx.translate(94,71);ctx.scale(2.56,-2.56);
 ctx.strokeStyle='#81c3cb35';ctx.lineWidth=.22;ctx.beginPath();
 for(let i=-35;i<36;i+=5){ctx.moveTo(i,-30);ctx.lineTo(i,30);ctx.moveTo(-40,i);ctx.lineTo(40,i)}ctx.stroke();
 const dot=([x,y],r,c)=>{ctx.fillStyle=c;ctx.beginPath();ctx.arc(x,y,r,0,2*pi);ctx.fill()};
 for(const [x,y,r] of cfg.reefs)dot([x,y],r,'#67929a80');
 ctx.lineWidth=.52;ctx.beginPath();ctx.moveTo(...cfg.start.slice(0,2));ctx.lineTo(...cfg.target.slice(0,2));ctx.setLineDash([1,1]);ctx.strokeStyle='#ffcc79';ctx.stroke();ctx.setLineDash([]);
 ctx.beginPath();for(const [x,y] of data.trail)ctx.lineTo(x,y);ctx.strokeStyle='#5affcd';ctx.lineWidth=.86;ctx.stroke();
 dot(cfg.start,1.25,'#5affcd');
 ctx.save();ctx.translate(...cfg.target.slice(0,2));ctx.rotate(pi/4);ctx.fillStyle='#ffbc65';ctx.fillRect(-1.4,-1.4,2.8,2.8);ctx.restore();
 ctx.translate(...data.state.p.slice(0,2));ctx.rotate(data.state.yaw);ctx.fillStyle='white';ctx.beginPath();ctx.moveTo(2.8,0);ctx.lineTo(-2,-1.86);ctx.lineTo(-1,0);ctx.lineTo(-2,1.86);ctx.fill()
}
function update(next){
 data=next;const s=data.state,cfg=data.mission;
 const fresh=lastVersion!==data.version;
 if(fresh){
  lastVersion=data.version;reefs(cfg);
  boat.position.copy(pos(s.p));goal.position.copy(pos(cfg.target));start.position.copy(pos(cfg.start));
  points(guide,[start.position,goal.position]);guide.computeLineDistances();
  for(const key of ['start','target'])cfg[key].forEach((v,i)=>$(key+i).value=v);
  $('seed').value=cfg.seed;setView(mode)
 }
 if(fresh || previous!==data.trail.length){
  points(path,data.trail.map(pos));previous=data.trail.length;
 }
 $('connection').textContent=data.error?'引擎异常':'本机已连接';
 $('mode').textContent=({ready:'待命',auto:'自动航行',manual:'手动操纵',paused:'已暂停',arrived:'已抵达'})[data.mode];
 $('go').textContent=data.mode==='arrived'?'↻　重新航行':data.mode==='paused'?'▶　继续自动航行':'▶　自动航行';
 $('go').disabled=data.mode==='auto';
 $('pause').disabled=!['auto','manual'].includes(data.mode);
 $('depth').textContent=s.p[2].toFixed(2);$('speed').textContent=Math.hypot(...s.v).toFixed(2);
 $('distance').textContent=pos(s.p).distanceTo(goal.position).toFixed(2);
 $('heading').textContent=Math.round(450-s.yaw*180/pi)%360;
 $('marker').textContent=s.p[2].toFixed(1);$('marker').style.top=s.p[2]/18*100+'%';
 $('timer').textContent=String(Math.floor(s.t/60)).padStart(2,'0')+':'+(Math.floor(s.t*10)%600/10).toFixed(1).padStart(4,'0');
 if(data.error)notice(data.error);
 minimap()
}
function animate(t){
 requestAnimationFrame(animate);
 if(!data)return;
 const range=pos(data.state.p).distanceTo(goal.position);
 goal.scale.setScalar(mode==='follow'?Math.min(1,Math.max(.28,range*.55)):1);
 const shift=pos(data.state.p).sub(boat.position).multiplyScalar(.42);
 boat.position.add(shift);
 if(mode==='follow'){cam.position.add(shift);orbit.target.add(shift)}
 const s=data.state;boat.rotation.set(s.roll,s.yaw,-s.pitch,'YZX');rotor.rotation.x-=Math.hypot(...s.v)*.37;
 dust.position.y=.16*Math.sin(t/3300);sky.position.copy(cam.position);sky.material.uniforms.t.value=t/1000;
 orbit.update();renderer.render(scene,cam)
}
function notice(msg){$('status').textContent=msg;clearTimeout(statusTimer);statusTimer=setTimeout(()=>$('status').textContent='',4000)}
async function send(cmd,body={}){
 try{
 const r=await fetch('/command',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({cmd,...body})});
 const res=await r.json();if(res.error)throw Error(res.error);return true
 }catch(e){notice(e.message);return false}
}
for(let i=0;i<=18;i++)$('ticks').insertAdjacentHTML('beforeend','<div>'+(i%2?'':i)+'</div>');
for(const key of ['start','target']){
 $('coords').insertAdjacentHTML('beforeend','<label for="'+key+'0">'+(key==='start'?'起点':'目标')+'</label>');
 for(let i=0;i<3;i++){
 const n=document.createElement('input');n.type='number';n.id=key+i;n.required=true;n.min=[-30,-23,1][i];n.max=[30,23,16][i];n.step='any';n.setAttribute('aria-label',key+' '+['X','Y','深度'][i]);$('coords').append(n)
 }}
$('shuffle').onclick=()=>$('seed').value=Math.floor(Math.random()*1000000);
async function reset(cfg){
 $('apply').disabled=true;$('reset').disabled=true;
 const ok=await send('reset',cfg);$('apply').disabled=false;$('reset').disabled=false;return ok
}
$('mission').onsubmit=async e=>{e.preventDefault();let point=k=>[0,1,2].map(i=>+$(k+i).value);
 await reset({start:point('start'),target:point('target'),seed:+$('seed').value})};
$('reset').onclick=()=>reset(data.mission);
$('go').onclick=async()=>{if(data.mode==='arrived'&&!await reset(data.mission))return;send('auto')};
$('pause').onclick=()=>send('pause');
const names={w:'前进',a:'左转',q:'上浮',s:'后退',d:'右转',e:'下潜'},held=new Set();
function drive(){
 const axis=(a,b)=>Number(held.has(a))-Number(held.has(b));
 send('manual',{axes:[axis('w','s'),axis('a','d'),axis('e','q')]});
}
function key(k,on){
 if(!Object.hasOwn(names,k)||on===held.has(k))return;
 if(on)held.add(k);else held.delete(k);
 $('btn'+k).classList.toggle('engaged',on);drive()
}
for(const [k,name] of Object.entries(names)){
 const b=document.createElement('button');b.id='btn'+k;b.innerHTML='<kbd>'+k.toUpperCase()+'</kbd>'+name;
 b.onpointerdown=e=>{b.setPointerCapture(e.pointerId);key(k,true)};b.onlostpointercapture=()=>key(k,false);$('keys').append(b)
}
window.onkeydown=e=>{if(e.target.tagName==='INPUT'||e.metaKey||e.ctrlKey||e.altKey)return;key(e.key.toLowerCase(),true)};
window.onkeyup=e=>key(e.key.toLowerCase(),false);window.onblur=()=>{for(const k of held)key(k,false)};
setInterval(()=>{if(held.size)drive()},180);
async function poll(){
 try{const r=await fetch('/state');update(await r.json())}
 catch(e){$('connection').textContent='连接中断';console.error(e)}
 setTimeout(poll,data&&['manual','auto'].includes(data.mode)?55:230)
}
poll();requestAnimationFrame(animate)
