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
orbit.enableDamping=true;orbit.minDistance=1.3;orbit.maxDistance=152;orbit.maxPolarAngle=pi*.72;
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
const palette=[0xffac11,0x20e0cc,0xb59aff,0xff7962];
function makeBoat(id,group){
const boat=new T.Group();scene.add(boat);
const amber=palette[group], black=0x17232e, gray=0xd5e3ea,glow=basic(0x73ffed);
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
const d=decal.getContext('2d');d.fillStyle='#132532';d.font='bold 78px monospace';d.fillText('AUV–'+id,42,79);
const ink=new T.CanvasTexture(decal);
part(boat,new T.PlaneGeometry(.395,.078),new T.MeshBasicMaterial({map:ink,transparent:true,depthWrite:false}),-.064,0,.147);
return {boat,rotor};
}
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
const seabed=part(scene,sand,new T.MeshStandardMaterial({vertexColors:true,flatShading:true}),0,-18,0);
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
  for(let j=0;j<(h<2?0:26);j++){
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
const guide=new T.Line(new T.BufferGeometry(),new T.LineDashedMaterial({color:0xffdf98,dashSize:.42,gapSize:.31,transparent:true,opacity:.7,fog:false}));scene.add(guide);
function points(l,pts){l.geometry.dispose();l.geometry=new T.BufferGeometry().setFromPoints(pts)}
function mark(col){
 const m=new T.Group();scene.add(m);
 const mat=basic(col,.83);mat.fog=false;
 for(const r of [.38,.63])part(m,new T.TorusGeometry(r,.023,8,56),mat).rotation.x=pi/2;
 part(m,new T.OctahedronGeometry(.2),mat);return m
}
const goal=mark(0xffbb55),start=mark(0x5cf1ce),pool={},links=[];
const params=['groups','members','hf_rate','lf_rate','hf_range','lf_range','loss','seed'];
const views=['fleet','follow','overview','top'];
let separation=0;
let mode='fleet',data=null,lastVersion=0,statusTimer,previous=null,selected='B1',nodes=[],lastFocus=vec();
const labels=['#ffd687','#7effee','#ddd1ff','#ffac9f'];
const running=()=>['manual','auto','radio'].includes(data?.mode);
const formatTime=t=>String(Math.floor(t/60)).padStart(2,'0')+':'+(Math.floor(t*10)%600/10).toFixed(1).padStart(4,'0');
const leaders=()=>nodes.filter(n=>n.leader);
function link(a,b,lf){
 const color=lf?0xffbe56:0x66fff1;
 const material=lf?new T.LineDashedMaterial({dashSize:.43,gapSize:.21,color}):new T.LineBasicMaterial({color});
 material.transparent=true;material.fog=false;material.opacity=lf?.97:.65;
 const curve=new T.Line(new T.BufferGeometry().setAttribute('position',new T.BufferAttribute(new Float32Array(25*3),3)),material);
 curve.frustumCulled=false;scene.add(curve);
 const mat=basic(color);mat.fog=false;
 const pulse=part(scene,sphere,mat);pulse.scale.setScalar(lf?.116:.07);
 links.push({a,b,lf,curve,pulse,color});
}
function refreshLinks(){
 const cfg=data.mission,now=data.state.t-.01,radio=data.radio;
 for(const {a,b,lf,curve,pulse,color} of links){
  const visible=$(lf?'global':'local').checked;
  const x=a.boat.position,y=b.boat.position,span=x.distanceTo(y);
  const inRange=span<=(lf?cfg.lf_range:cfg.hf_range);
  const height=lf?span*.16:0;
  const attr=curve.geometry.attributes.position;
  function at(v,t){v.lerpVectors(x,y,t);v.y+=4*height*t*(1-t);return v}
  curve.visible=visible;
  if(!visible){pulse.visible=false;continue}
  const v=vec();
  for(let i=0;i<25;i++){at(v,i/24);attr.setXYZ(i,v.x,v.y,v.z)}
  attr.needsUpdate=true;
  if(lf)curve.computeLineDistances();
  curve.material.color.set(inRange?color:0xff7561);
  curve.material.opacity=inRange?(lf?.92:.67):.25;
  // Extend successful reception flashes briefly so short packets remain visible.
  const event=lf?radio.events.find(e=>(e.src===a.id&&e.dst===b.id)||(e.src===b.id&&e.dst===a.id)):radio.inbox[b.id][a.id];
  const progress=event?(now-(lf?event.end:event.time))*(lf?1.45:Math.min(5,cfg.hf_rate)):2;
  pulse.visible=visible&&inRange&&progress>=0&&progress<1&&(!lf||event.result==='ok');
  if(pulse.visible)at(pulse.position,lf&&event.src===b.id?1-progress:progress);
 }
}
function populate(id,rows){$(id).replaceChildren(...rows.map(([value,label])=>new Option(label,value)))}
function destinations(){
 const old=$('to').value;
 populate('to',leaders().filter(n=>n.id!==$('from').value).map(n=>[n.id,n.id+' 旗舰']));
 if(old!==$('from').value&&leaders().some(n=>n.id===old))$('to').value=old
}
$('from').onchange=destinations;
function build(cfg){
 for(const n of Object.values(pool)){n.boat.visible=false;n.path.visible=false;n.tag.hidden=true}
 for(const {curve,pulse} of links.splice(0)){
  scene.remove(curve,pulse);curve.geometry.dispose();curve.material.dispose();pulse.material.dispose()
 }
 nodes=cfg.fleet.map(a=>{
  if(!pool[a.id]){
   const tag=document.createElement('button');
   tag.style.setProperty('--tag',labels[a.group]);tag.className=a.leader?'lead':'';
   tag.onclick=()=>{selectBoat(a.id);setView('follow')};
   $('names').append(tag);
   pool[a.id]={...makeBoat(a.id,a.group),tag,path:line(palette[a.group],.83)};
  }
  const n=Object.assign(pool[a.id],a);
  n.boat.position.copy(pos(data.state.frames[a.id].p));n.boat.visible=true;n.path.visible=true;
  return n
 });
 for(let i=0;i<nodes.length;i++)for(let j=i+1;j<nodes.length;j++){
  const a=nodes[i],b=nodes[j];
  if(a.group===b.group)link(a,b,false);else if(a.leader&&b.leader)link(a,b,true);
 }
 populate('from',leaders().map(n=>[n.id,n.id+' 旗舰']));destinations();
 populate('code',Object.entries(data.radio.book).map(([k,[hz,phrase]])=>[k,k+' · '+(hz/1000).toFixed(1)+' kHz · '+phrase]));$('code').value='04';
 for(const id of ['focus','receiver','sonarBoat'])populate(id,nodes.map(n=>[n.id,n.id+(n.leader?' 旗舰':' 组员')]));
 for(const id of ['from','to','code','send'])$(id).disabled=cfg.groups<2;
 if(!nodes.some(n=>n.id===selected))selected=nodes[0].id;
 selectBoat(selected);
 $('terrain').value=cfg.terrain;$('share').checked=cfg.share;
 for(const name of params)$(name).value=cfg[name];
 for(const key of ['start','target'])cfg[key].forEach((v,i)=>$(key+i).value=v);
 count();
 $('fleetSize').textContent=cfg.groups+' 组 · '+nodes.length+' 艘';
 $('hf').textContent='25 kHz · '+cfg.hf_rate+' 次/秒';
 $('lf').textContent='2–3.4 kHz · '+cfg.lf_rate+' 次/秒';
 $('feedback').textContent=cfg.groups<2?'请在编队设置中增加小组，启用组间通信。':'04 使接收组等待，05 让该组恢复航行。';
 $('feedback').className='';previousReport=0;
 setView(mode);
}
function selectBoat(id){
 selected=id;
 $('sonarBoat').value=$('focus').value=$('receiver').value=id;
 surveyKey='';
 const n=pool[id];goal.position.copy(pos(n.target));start.position.copy(pos(n.start));
 points(guide,[start.position,goal.position]);guide.computeLineDistances()
}
$('focus').onchange=()=>{selectBoat($('focus').value);setView('follow')};
function center(){
 if(mode==='follow')return pool[selected].boat.position.clone();
 let p=vec();for(const n of nodes)p.add(n.boat.position);return p.divideScalar(nodes.length)
}
function setView(id){
 mode=id;
 for(const name of views)$(name).classList.toggle('on',name===id);
 $('viewmode').textContent=$(id).textContent+'视角';
 if(!data)return;
 const cfg=data.mission,a=pos(cfg.start),b=pos(cfg.target);
 const width=(cfg.groups-1)*8.5+(cfg.members>1?5:0);
 let mid=a.clone().add(b).multiplyScalar(.5);
 const zoom=Math.min(150,Math.max(20,(a.distanceTo(b)+width*.6+5)*1.48/Math.min(1,cam.aspect)));
 let delta=id==='top'?vec(0,zoom,.01):vec(.3,.9,1).normalize().multiplyScalar(zoom);
 if(id==='follow'){mid=center();delta=vec(-.96,.99,3.15).multiplyScalar(Math.max(1,.86/cam.aspect))}
 if(id==='fleet'){
   mid=center();const direction=a.clone().sub(b);direction.y=0;
   if(direction.length()<.001)direction.x=-1;
   direction.normalize().applyAxisAngle(vec(0,1,0),.17);
   direction.y=1.06;
   delta=direction.normalize().multiplyScalar(Math.max(cfg.members>3?16:11,(width+4)*1.47/Math.min(1.95,cam.aspect)));
 }
 separation=0;lastFocus.copy(center());orbit.target.copy(mid);cam.position.copy(mid).add(delta);orbit.update();
 start.visible=['top','overview'].includes(mode);goal.visible=guide.visible=$('route').checked;
 fog.density=mode==='follow'?.047:mode==='fleet'?.014:.007;
}
for(const id of views)$(id).onclick=()=>setView(id);
function minimap(){
 const ctx=$('map').getContext('2d'),cfg=data.mission;
 ctx.setTransform(2,0,0,2,0,0);ctx.clearRect(0,0,188,142);
 ctx.fillStyle='#9bd6df';ctx.font='10px monospace';ctx.fillText('N ↑',8,15);
 const scale=Math.min(2.48,...nodes.flatMap(n=>[n.start,n.target,data.state.frames[n.id].p].flatMap(([x,y])=>[89/Math.max(1,Math.abs(x)),66/Math.max(1,Math.abs(y))])));
 ctx.translate(94,71);ctx.scale(scale,-scale);
 ctx.strokeStyle='#81c3cb35';ctx.lineWidth=.22;ctx.beginPath();
 for(let i=-45;i<46;i+=5){ctx.moveTo(i,-45);ctx.lineTo(i,45);ctx.moveTo(-55,i);ctx.lineTo(55,i)}ctx.stroke();
 const dot=([x,y],r,c)=>{ctx.fillStyle=c;ctx.beginPath();ctx.arc(x,y,r,0,2*pi);ctx.fill()};
 if(!reconstruct)for(const [x,y,r] of cfg.reefs)dot([x,y],r,'#67929a80');
 if(reconstruct&&survey?.id===selected){
   for(const [x,y,d] of survey.cells){ctx.fillStyle=d<12?'#ffd371':'#3fadaaaa';ctx.fillRect(x-.25,y-.25,.5,.5)}
 }
 ctx.beginPath();ctx.moveTo(...data.state.frames[selected].p.slice(0,2));
 for(const [x,y] of data.navigation[selected].path)ctx.lineTo(x,y);
 ctx.strokeStyle='#91ffd0';ctx.lineWidth=.7;ctx.stroke();
 dot(cfg.start,1.25,'#5affcd');
 ctx.save();ctx.translate(...cfg.target.slice(0,2));ctx.rotate(pi/4);ctx.fillStyle='#ffbc65';ctx.fillRect(-1.4,-1.4,2.8,2.8);ctx.restore();
 for(const n of nodes){
  const s=data.state.frames[n.id];
  ctx.beginPath();for(const [x,y] of data.trails[n.id])ctx.lineTo(x,y);ctx.strokeStyle=labels[n.group];ctx.lineWidth=.45;ctx.stroke();
  ctx.save();ctx.translate(...s.p.slice(0,2));ctx.rotate(s.yaw);ctx.fillStyle=n.leader?'white':labels[n.group];ctx.beginPath();ctx.moveTo(1.8,0);ctx.lineTo(-1.4,-1.05);ctx.lineTo(-.8,0);ctx.lineTo(-1.4,1.05);ctx.fill();ctx.restore()
 }
}
const reason={ok:'已收',loss:'丢包',range:'超距'};
let lastLog='',previousReport=0;
function updateRadio(r){
 for(const band of ['HF','LF']){
  $(band).textContent=r.stats[band].received;
  $(band[0]+'L').textContent=r.stats[band].lost
 }
 $('pending').textContent=r.queued?'队列 '+r.queued+(running()?' · '+r.next_lf.toFixed(1)+' s':' · 等待启动'):running()?'下次发报 '+r.next_lf.toFixed(1)+' s':'时钟停止';
 const key=data.version+'-'+(r.events[0]?.seq||0);
 if(key!==lastLog){
  lastLog=key;
  $('log').innerHTML=r.events.map(e=>`<div title="${e.hz} Hz · ${e.meters} m · ${Math.round((e.end-e.tx)*1000)} ms"><small>${formatTime(e.end)}</small><b>${e.src} → ${e.dst}</b><span><em>${e.code}</em> ${e.phrase}</span><small class="${e.result==='ok'?'':'fail'}">${reason[e.result]}</small></div>`).join('')||'<div class="empty">启动自动航行或仅通信后显示短码与译文。</div>'
 }
 const e=r.last_manual;
 if(e&&previousReport!==e.seq){
  previousReport=e.seq;clearTimeout(statusTimer);$('status').textContent='';
 }
 if(e&&!r.queued){
  $('feedback').textContent=`${e.src} → ${e.dst} · ${e.code} ${e.phrase} · ${reason[e.result]} · ${Math.round((e.end-e.tx)*1000)} ms`;
  $('feedback').className=e.result==='ok'?'':'fail'
 }
 if($('details').open){
  const id=$('receiver').value;
  $('packets').innerHTML=Object.entries(r.inbox[id]||{}).map(([src,m])=>{
   const fmt=arr=>arr.map(x=>x.toFixed(1)).join(', ');
   return `<div>${src} → ${id} · ${m.size} B · ${m.sonar} 测点 · ${m.time.toFixed(2)} s<br>位置 [${fmt(m.p)}] m<br>速度 [${fmt(m.v)}] m/s<br>航向 ${Math.round(450-m.yaw*180/pi)%360}° · 目标 [${fmt(m.target)}]<br>${m.held?'等待':'可航行'} · 转发短码 ${m.relay||'无'}</div>`
  }).join('')||'尚未收到组内数据。'
 }
}
function update(next){
 data=next;
 const fresh=lastVersion!==data.version;
 if(fresh){lastVersion=data.version;survey=null;reefs(data.mission);build(data.mission)}
 const s=data.state.frames[selected];
 if(fresh||previous!==data.trails.A1.length){
  for(const n of nodes)points(n.path,data.trails[n.id].map(pos));
  previous=data.trails.A1.length
 }
 $('connection').textContent=data.error?'引擎异常':'本机已连接';
 $('mode').textContent=({ready:'待命',auto:'自动航行',manual:'手动操纵',radio:'仅通信',paused:'已暂停',arrived:'已抵达'})[data.mode];
 $('go').textContent=data.mode==='arrived'?'↻　重新航行':data.mode==='paused'?'▶　继续航行':'▶　自动航行';
 $('go').disabled=data.mode==='auto';$('radio').disabled=data.mode==='radio';$('pause').disabled=!running();
 $('depth').textContent=s.p[2].toFixed(2);$('speed').textContent=Math.hypot(...s.v).toFixed(2);
 $('distance').textContent=pos(s.p).distanceTo(goal.position).toFixed(2);
 $('heading').textContent=Math.round(450-s.yaw*180/pi)%360;
 $('marker').textContent=s.p[2].toFixed(1);$('marker').style.top=s.p[2]/18*100+'%';
 $('timer').textContent=formatTime(s.t);
 $('arrivals').textContent=Object.values(data.state.frames).filter(f=>f.arrived).length+' / '+nodes.length+' 艘抵达';
 for(const n of nodes){
  const held=data.radio.held.includes(n.id);
  n.tag.classList.toggle('held',held);
  n.tag.textContent=n.id+(n.leader?' 旗舰':'')+(held?' · 等待':'')
 }
 if(data.error)notice(data.error);
 updateRadio(data.radio);updateSurvey();minimap()
}
const projected=vec();
function animate(t){
 requestAnimationFrame(animate);
 if(!data)return;
 for(const n of nodes){
  const s=data.state.frames[n.id];
  n.boat.position.lerp(pos(s.p),.44);n.boat.rotation.set(s.roll,s.yaw,-s.pitch,'YZX');
  if(running())n.rotor.rotation.x-=Math.hypot(...s.v)*.37
 }
 const range=pool[selected].boat.position.distanceTo(goal.position);
 goal.scale.setScalar(mode==='follow'?Math.min(1,Math.max(.28,range*.55)):1);
 if(mode==='follow'||mode==='fleet'){
  const mid=center(),shift=mid.clone().sub(lastFocus);
  if(mode==='fleet'){
   const first=nodes[0],origin=first.boat.position.clone().sub(pos(first.start));
   let spread=0;
   for(const n of nodes)spread=Math.max(spread,n.boat.position.clone().sub(pos(n.start)).distanceTo(origin));
   const next=separation+.12*(spread-separation);
   cam.position.addScaledVector(cam.position.clone().sub(orbit.target).normalize(),1.46*(next-separation));
   separation=next;
  }
  cam.position.add(shift);orbit.target.add(shift);lastFocus.copy(mid)
 }
 dust.position.y=.16*Math.sin(t/3300);sky.position.copy(cam.position);sky.material.uniforms.t.value=t/1000;
 orbit.update();cam.updateMatrixWorld();refreshLinks();
 const w=view.clientWidth,h=view.clientHeight;
 for(const n of nodes){
  projected.copy(n.boat.position).project(cam);
  n.tag.hidden=projected.z>1||projected.z<0||(mode==='follow'&&n.id!==selected)||(!n.leader&&['overview','top'].includes(mode));
  n.tag.style.transform='translate('+Math.round((1+projected.x)*w/2)+'px,'+Math.round((1-projected.y)*h/2-(mode==='follow'?103:19))+'px) translate(-50%,-100%)'
 }
 renderer.render(scene,cam)
}
function count(){$('total').textContent=Number($('groups').value)*Number($('members').value)+' 艘'}
$('groups').oninput=$('members').oninput=count;
for(const b of document.querySelectorAll('nav button')){
 b.onclick=()=>{
  for(const panel of document.querySelectorAll('.panel'))panel.hidden=panel.id!==b.dataset.tab;
  for(const tab of document.querySelectorAll('nav button'))tab.classList.toggle('active',tab===b)
 }
}
$('radio').onclick=()=>send('radio');
$('send').onclick=async()=>{
 const src=$('from').value,dst=$('to').value,code=$('code').value;
 if(await send('message',{src,dst,code})){
  notice(data.mode==='paused'?'已排队，请恢复航行或选择仅通信':src+' → '+dst+' · '+code+' 已排队')
 }
};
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
 await reset({start:point('start'),target:point('target'),terrain:$('terrain').value,share:$('share').checked,...Object.fromEntries(params.map(k=>[k,+$(k).value]))})};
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
window.onkeydown=e=>{if(['INPUT','SELECT'].includes(e.target.tagName)||e.metaKey||e.ctrlKey||e.altKey)return;key(e.key.toLowerCase(),true)};
window.onkeyup=e=>key(e.key.toLowerCase(),false);window.onblur=()=>{for(const k of held)key(k,false)};
setInterval(()=>{if(held.size)drive()},180);
async function poll(){
 try{const r=await fetch('/state');update(await r.json())}
 catch(e){$('connection').textContent='连接中断';console.error(e)}
 setTimeout(poll,running()?80:260)
}

// Measured terrain is built exclusively from this receiver's /survey response.
let survey=null,reconstruct=false,surveyKey='',loading=false;
const planLines={},activePoints=new T.Group();scene.add(activePoints);
const mint=basic(0xa2ffbc);mint.fog=false;

const beams=new T.LineSegments(new T.BufferGeometry(),new T.LineBasicMaterial({color:0x63faff,transparent:true,opacity:.20,depthWrite:false}));
const samples=new T.Points(new T.BufferGeometry(),new T.PointsMaterial({size:.105,color:0x90fff6,transparent:true,opacity:.86,fog:false}));
const cloud=new T.Points(new T.BufferGeometry(),new T.PointsMaterial({size:.215,vertexColors:true,fog:false}));
const surface=new T.Mesh(new T.BufferGeometry(),new T.MeshBasicMaterial({vertexColors:true,side:T.DoubleSide,transparent:true,opacity:.86,fog:false}));
scene.add(beams,samples,cloud,surface);
cloud.visible=surface.visible=false;
const ramps=[0xff8640,0xffe586,0x43edd0,0x31aff2,0x2665be].map(c=>new T.Color(c));
function depthColor(z){
 const t=Math.min(3.999,Math.max(0,z/18*4)),i=Math.floor(t);return ramps[i].clone().lerp(ramps[i+1],t-i)
}
function layers(on){
 reconstruct=on;
 $('recon').classList.toggle('active',on);$('scene').classList.toggle('active',!on);
 $('scale').hidden=!on;
 env.visible=outcrops.visible=seabed.visible=sky.visible=dust.visible=grid.visible=!on;
 scene.background=on?new T.Color(0x03131f):null;
 cloud.visible=surface.visible=on;
 if(on&&mode==='follow')setView('fleet');
 if(data)minimap()
}
$('scene').onclick=()=>layers(false);$('recon').onclick=()=>layers(true);
$('sonarBoat').onchange=()=>{selectBoat($('sonarBoat').value);setView(mode);updateSurvey()};
function replaceGeo(obj,positions,colors){
 obj.geometry.dispose();const g=obj.geometry=new T.BufferGeometry();
 g.setAttribute('position',new T.Float32BufferAttribute(positions,3));
 if(colors)g.setAttribute('color',new T.Float32BufferAttribute(colors,3))
}
function terrain(m){
 const xyz=[],rgb=[],verts=[],cols=[],faces=[],index=new Map();
 const key=(x,y)=>x*10000+y;
 for(const [x,y,d] of m.voxels){xyz.push(x/2,-d/2,-y/2);rgb.push(...depthColor(d/2).toArray())}
 for(const [x,y,d,peer] of m.cells){
  const c=depthColor(d).toArray();
  index.set(key(x,y),verts.length/3);verts.push(x,-d,-y);cols.push(...c);
  if(peer){xyz.push(x,-d,-y);rgb.push(...c)}
 }
 // Triangulate only contiguous samples. No mesh is drawn across blind spots or cliffs.
 function triangle(a,b,c){
  if(a===undefined||b===undefined||c===undefined)return;
  const h=[verts[a*3+1],verts[b*3+1],verts[c*3+1]];
  if(Math.max(...h)-Math.min(...h)<1.1)faces.push(a,b,c)
 }
 for(const [x,y] of m.cells){
  const a=index.get(key(x,y)),b=index.get(key(x+.5,y)),c=index.get(key(x,y+.5)),d=index.get(key(x+.5,y+.5));
  triangle(a,b,c);triangle(b,d,c)
 }
 replaceGeo(cloud,xyz,rgb);replaceGeo(surface,verts,cols);surface.geometry.setIndex(faces);
 const rays=[],hits=[],origin=pos(m.origin).toArray();
 for(let j=0;j<m.echo.length;j++){
  const p=pos(m.echo[j]).toArray();hits.push(...p);
  if(!(j%Math.max(1,Math.floor(m.echo.length/65))))rays.push(...origin,...p)
 }
 replaceGeo(beams,rays);replaceGeo(samples,hits);
}
function scope(m){
 const ctx=$('scope').getContext('2d');ctx.setTransform(2,0,0,2,0,0);ctx.clearRect(0,0,340,215);
 ctx.save();ctx.translate(170,108);
 const bg=ctx.createRadialGradient(0,0,0,0,0,94);bg.addColorStop(0,'#134443');bg.addColorStop(1,'#092529');
 ctx.fillStyle=bg;ctx.beginPath();ctx.arc(0,0,94,0,2*pi);ctx.fill();
 ctx.lineWidth=.7;ctx.strokeStyle='#326469';
 for(let r=23.5;r<=94;r+=23.5){ctx.beginPath();ctx.arc(0,0,r,0,pi*2);ctx.stroke()}
 for(let i=0;i<36;i++){
  const a=i*pi/18;
  ctx.beginPath();ctx.moveTo((i%3?90:0)*Math.cos(a),(i%3?90:0)*Math.sin(a));
  ctx.lineTo(94*Math.cos(a),94*Math.sin(a));ctx.stroke()
 }
 const [x,y,z]=m.origin;
 for(const [a,b,d] of m.echo){
  ctx.fillStyle=d<z+1.5?'#ffbd62':d<16?'#75ffd4':'#369fac';ctx.fillRect((a-x)*5.875-1,(y-b)*5.875-1,2,2)
 }
 ctx.fillStyle='#e2fcff';ctx.font='10px ui-monospace,monospace';ctx.fillText('N',-3,-97);ctx.fillText('E',99,3);
 ctx.fillStyle='#89b6b9';ctx.fillText('16 m',-127,3);ctx.fillText('8 m',-64,3);
 const f=data.state.frames[selected];
 ctx.save();ctx.rotate(-f.yaw);ctx.beginPath();ctx.moveTo(8,0);ctx.lineTo(-6,-5);ctx.lineTo(-3,0);ctx.lineTo(-6,5);ctx.fillStyle='white';ctx.fill();ctx.restore();
 ctx.restore();ctx.font='11px ui-monospace,monospace';ctx.fillStyle='#80e8da';ctx.fillText('#'+String(m.pings).padStart(3,'0'),12,19);
 ctx.fillStyle='#a5c8d1';ctx.fillText(z.toFixed(1)+' m',282,19);ctx.fillStyle='#ffbd62';ctx.fillText('● 浅部',11,201);
 ctx.fillStyle='#59d1d1';ctx.fillText('● 深部',289,201);
}
async function fetchMap(k){
 loading=true;
 try{
  const r=await fetch('/survey/'+selected);if(!r.ok)throw Error('无法读取回波');
  const m=await r.json();
  if(m.id===selected&&m.version===data.version){
   survey=m;surveyKey=k;terrain(m);scope(m)
  }
 }catch(e){notice(e.message)}finally{loading=false}
}
function updateSurvey(){
 const nav=data.navigation[selected],key=[data.version,selected,nav.pings,nav.cells].join('/');
 if(surveyKey!==key&&!loading)fetchMap(key);
 $('cloud').href='/survey/'+selected+'.ply';$('bathy').href='/survey/'+selected+'.csv';
 $('nHits').textContent=nav.hits+' / 2520 束';
 $('nLocal').textContent=nav.local;$('nPeer').textContent='+'+nav.shared;$('area').textContent=(nav.cells/4).toFixed(1);
 $('planState').textContent=nav.blocked?'未找到通路':data.radio.held.includes(selected)?'等待指令':nav.yielding?'让行中':data.state.frames[selected].arrived?'已抵达':nav.path.length>1?'绕行 · '+(nav.path.length-1)+' 个航点':'直达';
 $('replans').textContent='重规划 '+Math.max(nav.plans-1,0)+' 次';
 const plot=$('route').checked;
 guide.visible=plot;goal.visible=plot;
 for(const l of Object.values(planLines))l.visible=false;
 for(const n of nodes){
  if(!plot||(n.id!==selected&&!$('ally').checked))continue;
  const l=planLines[n.id]??=line(0xa2ffbc);
  l.material.opacity=n.id===selected?1:.34;
  l.visible=true;
  points(l,[pos(data.state.frames[n.id].p),...data.navigation[n.id].path.map(pos)])
 }
 const path=nav.path.slice(0,-1);
 while(activePoints.children.length<path.length){
  const marker=new T.Mesh(sphere,mint);marker.scale.setScalar(.145);activePoints.add(marker)
 }
 activePoints.children.forEach((obj,i)=>{obj.visible=plot&&i<path.length;if(obj.visible)obj.position.copy(pos(path[i]))});
 beams.visible=$('beam').checked;samples.visible=beams.visible||reconstruct;
}
poll();requestAnimationFrame(animate)
