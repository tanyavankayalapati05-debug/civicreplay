import * as T from './three.module.min.js';
const host=document.querySelector('#art'),stage=document.querySelector('#stage'),ctrl=document.querySelector('#controls');
const canvas=document.createElement('canvas');
const renderer=new T.WebGLRenderer({canvas,antialias:false,powerPreference:'low-power'});
const out=new T.WebGLRenderTarget(2,2,{samples:2});
const quadScene=new T.Scene(),ortho=new T.OrthographicCamera(-1,1,1,-1,0,1);
const uniforms={tex:{value:out.texture},time:{value:0},shore:{value:.2},theme:{value:0}};
const water=new T.ShaderMaterial({uniforms,vertexShader:`
varying vec2 p;
void main(){p=uv;gl_Position=vec4(position.xy,0.,1.);}`,
fragmentShader:`
varying vec2 p;
uniform sampler2D tex;
uniform float time,shore,theme;
float hash(vec2 a){return fract(sin(dot(a,vec2(12.123,78.399)))*4337.176);}
float noise(vec2 a){
vec2 i=floor(a),f=fract(a);f=f*f*(3.-2.*f);
return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);}
void main(){
vec3 col=texture2D(tex,p).rgb;
float h=shore-p.y;
if(h>0.){
float wave=noise(vec2(p.x*90.+time*1.3,p.y*530.-time*3.))-.5;
float ripple=noise(vec2(p.x*18.-time*.35,p.y*240.+time*1.2))-.5;
vec2 q=vec2(p.x+(ripple+wave)*.014,shore+h*1.55+(.01+.21*h)*(wave+ripple));
col=texture2D(tex,q).rgb*vec3(.63,.74,.87)+mix(vec3(.05,.15,.28),vec3(.018,.07,.18),theme);
col+=vec3(.37,.62,.78)*smoothstep(.45,.83,wave+ripple);
col+=vec3(1.,.58,.2)*exp(-pow(abs(p.x-.69)*17.,2.))*max(0.,wave+.22)*.44*(1.-theme);
}
col+=.0015*(hash(gl_FragCoord.xy)-.5);
gl_FragColor=vec4(col,1.);
#include <colorspace_fragment>
}`});
quadScene.add(new T.Mesh(new T.PlaneGeometry(2,2),water));
const camera=new T.PerspectiveCamera(28,2,.2,420);
const boxGeo=new T.BoxGeometry(),sphereGeo=new T.SphereGeometry(1,32,20);
let scene,train,city,t=0,playing=!matchMedia('(prefers-reduced-motion: reduce)').matches,visible=true,prev=0,aspect;
function build(key){
 if(scene){
 const mats=new Set();
 scene.traverse(o=>{if(o.geometry&&o.geometry!==boxGeo&&o.geometry!==sphereGeo)o.geometry.dispose();if(o.material)mats.add(o.material)});
 mats.forEach(m=>{m.map?.dispose();m.dispose()});
 }
 city=key;const d=key==='dallas';uniforms.theme.value=d?0:1;
 scene=new T.Scene();scene.fog=new T.FogExp2(d?0xffcca4:0x9eacff,.0039);
 let seed=d?70:177;
 const rand=()=>((seed=seed*16807%2147483647)/2147483647);
 const mats=new Map();
 function mat(color){
 if(typeof color==='object')return color;
 if(!mats.has(color))mats.set(color,color[0]==='!'?new T.MeshBasicMaterial({color:color.slice(1)}):new T.MeshStandardMaterial({color,roughness:.65}));
 return mats.get(color);
 }
 function mesh(g,c,x,y,z,w,h,b,group=scene){
 const obj=new T.Mesh(g,mat(c));obj.position.set(x,y,z);obj.scale.set(w,h,b);group.add(obj);return obj;
 }
 const box=(x,y,z,w,h,b,c,parent)=>mesh(boxGeo,c,x,y,z,w,h,b,parent);
 function beam(x,y,x2,y2,z,r,c,parent){const o=box((x+x2)/2,(y+y2)/2,z,Math.hypot(x-x2,y-y2),r,r,c,parent);o.rotation.z=Math.atan2(y2-y,x2-x);return o}
 function cylinder(x,y,z,r,h,c,rt=r){return mesh(new T.CylinderGeometry(rt,r,h,32),c,x,y,z,1,1,1)}
 scene.add(new T.HemisphereLight(d?0xfff4e2:0xe8f7ff,0x899ecf,1.65));
 const light=new T.DirectionalLight(d?0xffdda6:0xcaecff,2.5);light.position.set(d?70:-80,65,23);scene.add(light);
 const sky=new T.ShaderMaterial({depthWrite:false,depthTest:false,uniforms:{kind:{value:d?0:1},ratio:{value:aspect||2},clock:uniforms.time},vertexShader:water.vertexShader,fragmentShader:`
 varying vec2 p;uniform float kind,ratio,clock;
 float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*4375.5453);}
 float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
 return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);}
 void main(){
 vec3 top=mix(vec3(.055,.29,.88),vec3(.012,.031,.36),kind),mid=mix(vec3(.57,.76,1.),vec3(.11,.37,1.),kind);
 vec3 col=mix(mid,top,smoothstep(.46,1.12,p.y));
 vec3 warm=mix(vec3(1.,.32,.06),vec3(.96,.43,.63),kind);
 col=mix(col,warm,1.-smoothstep(.30,.71,p.y));
 vec2 a=vec2(p.x*ratio*3.+clock*.024,p.y*13.);
 float cloud=n(a)*.52+n(a*2.1)*.24+n(a*4.3)*.14+n(a*9.)*.1;
 col=mix(col,mix(vec3(1.,.84,.74),vec3(.74,.7,1.),kind),smoothstep(.49,.8,cloud)*.75);
 float s=length((p-vec2(mix(.69,.84,kind),mix(.586,.77,kind)))*vec2(ratio,1.));
 col+=mix(vec3(1.,.55,.12),vec3(.2,.35,.75),kind)*exp(-s*8.);
 float r=mix(.068,.036,kind);
 col=mix(col,mix(vec3(1.,.98,.71),vec3(.98,1.,1.),kind),1.-smoothstep(r,r+.002,s));
 gl_FragColor=vec4(col,1.);}`});
 const skyMesh=new T.Mesh(new T.PlaneGeometry(2,2),sky);skyMesh.frustumCulled=false;skyMesh.renderOrder=-100;scene.add(skyMesh);scene.userData.sky=sky;
 function tower(x,z,w,h,b,tint=0){
 const glass=new T.ShaderMaterial({uniforms:{dim:{value:new T.Vector3(w,h,b)},offset:{value:rand()*41},kind:{value:d?0:1},tone:{value:tint}},vertexShader:`
 varying vec3 n,world;varying vec2 p;
 void main(){p=uv;world=(modelMatrix*vec4(position,1.)).xyz;n=normalize(mat3(modelMatrix)*normal);gl_Position=projectionMatrix*viewMatrix*vec4(world,1.);}`,
 fragmentShader:`
 varying vec3 n,world;varying vec2 p;uniform vec3 dim;uniform float offset,kind,tone;
 float hash(vec2 a){return fract(sin(dot(a,vec2(73.2,98.4)))*4248.75);}
 void main(){
 vec2 grid=p*vec2(floor((abs(n.x)>.6?dim.z:dim.x)*2.2),ceil(dim.y*1.21));
 vec2 cell=floor(grid),q=fract(grid);
 float id=hash(cell+offset);
 vec3 base=mix(vec3(.016,.062,.165),vec3(.12,.43,.69),tone);
 float shine=pow(abs(dot(normalize(cameraPosition-world),n)),4.);
 vec3 col=mix(base,vec3(.29,.65,1.),shine*.58)*(.36+p.y*.68);
 col*=.66+.44*hash(vec2(cell.x,offset));
 if(n.x>.3&&kind<.5)col=mix(col,vec3(1.,.39,.13),.6*p.y+.08);
 if(n.x<-.3&&kind>.5)col=mix(col,vec3(.45,.56,1.),.59*p.y);
 if(id<.06+kind*.19)col=mix(vec3(.95,.48,.13),vec3(1.,.94,.69),hash(cell-offset));
 if(q.x<.12||q.y<.24)col=base*.42;
 if(abs(n.y)>.8)col=vec3(.23,.32,.45);
 if(p.x<.014||p.x>.986||p.y>.992)col+=vec3(.1,.16,.2);
 float fog=smoothstep(80.,195.,length(cameraPosition-world));
 col=mix(col,mix(vec3(1.,.67,.42),vec3(.37,.57,1.),kind),fog*.94);
 gl_FragColor=vec4(col,1.);}`});
 const o=box(x,h/2,z,w,h,b,glass);o.rotation.y=(rand()-.5)*.78;return o;
 }
 for(let row=0;row<3;row++)for(let i=-17;i<18;i++){
 const x=i*6+rand()*3;
 tower(x,-65+row*18+rand()*7,4+rand()*6,6+rand()*(row===0?25:21),6,rand());
 }
 for(let i=-13;i<=13;i++)tower(i*6.5,-11-rand()*7,4+rand()*4,5+rand()*13,6,rand());
 const white='!#fff5dc',ice='!#b9faff',blue='#20529e',red='!#ff634a';
 if(d){
 tower(-38,-5,7,23,7,.76);
 tower(-27,-1,6,19,6,.2);
 const bank=tower(2,-2,8,40,7,.08);bank.rotation.y=-.34;
 for(const x of [-.5,.5])box(x,0,.501,.012,1,.015,ice,bank);
 box(0,.5,.505,1,.006,.01,ice,bank);
 tower(2,-2,6,41,5,.16).rotation.y=-.34;
 tower(12,-8,7,29,6,.85);
 tower(21,-4,6,22,6,.1);
 tower(33,-5,8,27,6,.39);
 tower(40,-3,6,19,6,.68);
 for(let i=0;i<6;i++)tower(29+i*1.13,4,1.16,22+i*1.5,5,.74).rotation.y=0;
 const x=-13,z=10;
 for(let i=-1;i<=1;i++)cylinder(x+i*.69,12,z,.38,24,'#c5bdb7');
 cylinder(x,22.8,z,2.3,1.25,'#284886',2.95);
 cylinder(x,24,z,3,1.2,'#24508b');
 cylinder(x,23.53,z,3.08,.17,white);
 mesh(sphereGeo,'#315689',x,26.25,z,3.3,3.3,3.3);
 const lattice=new T.LineSegments(new T.WireframeGeometry(new T.IcosahedronGeometry(3.41,3)),new T.LineBasicMaterial({color:0xffebad}));
 lattice.position.set(x,26.25,z);scene.add(lattice);
 const pts=new T.Points(new T.IcosahedronGeometry(3.46,3),new T.PointsMaterial({color:0xffffff,size:.21}));pts.position.copy(lattice.position);scene.add(pts);
 }else{
 for(let i=-1;i<=1;i++)for(let j=0;j<2;j++)tower(-6+i*3.1,-1+j*3.1,3.1,[[32,24],[43,36],[40,29]][i+1][j],3.1,.01).rotation.y=0;
 for(const [x,y] of [[-6,43],[-2.9,40]]){cylinder(x,y+2.8,-1,.19,5.6,'#b6e1ff',.055);cylinder(x,y+5.65,-1,.088,.24,red)}
 tower(-23,-2,6,28,7,.19);tower(-33,2,5,25,5,.56);
 tower(9,2,5.4,29,6,.42);tower(9,2,3.8,35,4,.7);cylinder(9,37,2,.12,6,white);
 for(const x of [15,20]){
 cylinder(x,10,7,2.24,20,blue);
 for(let k=0;k<24;k++)cylinder(x,1+k*.84,7,2.5,.2,'#efdebc');
 }
 tower(28,-4,7,33,7,0).rotation.y=0;
 for(let i=0;i<4;i++)for(let j of [-1,1])beam(28-3.45*j,5+i*7,28+3.45*j,12+i*7,-.37,.28,'#162952');
 for(const x of [25.5,30.5])cylinder(x,35.6,-4,.12,5.2,ice);
 tower(38,-4,7,22,6,.48);
 }
 for(let i=-14;i<15;i++)tower(i*4.5,14+rand()*3,3+rand()*2,2+rand()*6,4,rand());
 box(0,.15,16,180,1,8,'#163d71');
 for(let i=0;i<135;i++){
 const r=.5+rand()*1.3;
 mesh(sphereGeo,d?'#246981':'#2b567b',-64+i*.96,1.25,19,r,r*.98,r);
 }
 const z=32,steel=d?'#33527d':'#993949',rail=d?'#ecded1':'#c73b38';
 box(0,3,z,160,1.1,3,steel);
 for(let i=-7;i<=7;i++){
 const x=i*11;box(x,1.3,z,1.2,4,2.5,'#4b6485');
 box(x,2.25,z,2,.52,2.8,'#8392a4');box(x,3.45,z+1.54,10.9,.11,.2,white);
 }
 for(let i=-65;i<66;i++)box(i,2.9,z+1.53,.13,.9,.2,rail);
 box(0,3.73,z,160,.24,1.8,'#163665');
 if(d){
 const curve=new T.CatmullRomCurve3(Array.from({length:41},(_,j)=>new T.Vector3(-31.5+j*.65,3.4+13.4*(1-((j-20)/20)**2),30)));
 mesh(new T.TubeGeometry(curve,48,.36,10,false),'#ffebd2',0,0,0,1,1,1);
 for(let j=0;j<18;j++)beam(-38+j*2.25,3.4,-23+j*.53,15+1.6*Math.sin(j/17*Math.PI),30,.081,white);
 }else{
 for(let i=-6;i<6;i++){
 const x=i*11;
 beam(x,3.6,x+5.5,6.9,30,.32,rail);beam(x+5.5,6.9,x+11,3.6,30,.32,rail);
 box(x+5.5,6.88,30,10.95,.36,.55,rail);
 }
 }
 train=new T.Group();scene.add(train);
 for(let i=-1;i<=1;i++){
 const x=i*12.52;
 box(x,5.22,0,12.33,2.37,2.42,d?'#fff4da':'#c1d6f3',train);
 box(x,6.45,0,11.85,.22,2.15,'#b2bcc9',train);
 box(x,4.48,1.223,12.28,.27,.05,d?'!#ffad11':'!#2378ee',train);
 box(x,4.28,1.223,12.28,.15,.05,d?'!#1251be':red,train);
 box(x,5.58,1.23,12.24,1.08,.04,'#10254a',train);
 for(let j=0;j<11;j++){
 const dx=x-5.48+j*1.09;
 if(j===2||j===8){
 box(dx,5.16,1.27,1,2.02,.05,steel,train);
 box(dx,5.6,1.31,.72,.81,.04,ice,train);box(dx,5.16,1.35,.065,2,.04,'#194267',train);
 }else box(dx,5.6,1.28,.86,.76,.07,j%4===0?'!#fff3ba':d?'!#82cef5':'!#ffe0ad',train);
 }
 for(let s of [-1,1]){
 box(x+s*4,4.02,0,2.23,.49,1.92,'#132f52',train);
 box(x+s*6.19,5.51,0,.1,1.28,2.26,'#203657',train);
 box(x+s*6.25,4.61,.8,.1,.23,.42,s===(d?1:-1)?white:red,train);
 box(x+s*3,6.7,0,3,.27,1.56,'#74849b',train);
 }
 }
 for(let i=-6;i<=6;i++){
 const x=i*12;box(x,5.74,z+1.65,.1,4.55,.11,'#455978');beam(x,7.94,x+.84,8.35,z+1.65,.11,steel);
 box(x+1.15,8.35,z+1.65,.78,.14,.16,white);
 }
}
function resize(){
 const w=stage.clientWidth,h=stage.clientHeight;if(!h)return;
 aspect=w/h;
 const scale=Math.min(3840/w,2160/h,Math.max(1.6,devicePixelRatio));
 const W=Math.round(w*scale),H=Math.round(h*scale);out.samples=W*H>3200000?0:2;
 renderer.setSize(W,H,false);out.setSize(W,H);camera.aspect=aspect;
 camera.fov=aspect<1.55?36:aspect>2.6?32:33;camera.updateProjectionMatrix();
}
function draw(){
 if(!scene||!aspect)return;
 const d=city==='dallas',a=Math.sin(t*.125);
 const x=d?9:-9;
 camera.position.set(x+a*6,10.4+Math.sin(t*.18)*.85,105+Math.cos(t*.125)*3);
 camera.lookAt(aspect>2.25?-10:0,d?17:20.8,0);
 camera.updateMatrixWorld();
 const q=new T.Vector3(0,0,32).project(camera);uniforms.shore.value=(q.y+1)/2;
 const distance=23*aspect+26;
 train.position.set((d?1:-1)*(((t*7.9+distance*.98)%(distance*2))-distance),0,32);
 uniforms.time.value=t;scene.userData.sky.uniforms.ratio.value=aspect;
 renderer.setRenderTarget(out);renderer.render(scene,camera);renderer.setRenderTarget(null);renderer.render(quadScene,ortho);
}
const play=document.querySelector('#motion'),full=document.querySelector('#full');
function buttons(){
 play.textContent=playing?'Pause':'Play';
 full.textContent=document.fullscreenElement||stage.classList.contains('big')?'Exit':'Full screen';
}
play.onclick=()=>{playing=!playing;buttons()};
full.onclick=async()=>{
 if(document.fullscreenElement)await document.exitFullscreen();
 else if(stage.classList.contains('big'))stage.classList.remove('big');
 else try{await stage.requestFullscreen()}catch{stage.classList.add('big')}
 buttons();
};
document.addEventListener('fullscreenchange',buttons);
document.addEventListener('keydown',e=>{if(e.key==='Escape'){stage.classList.remove('big');buttons()}});
function select(){
 const key=document.body.dataset.city;
 if(key===city)return;
 t=0;build(key);resize();draw();host.replaceChildren(canvas);ctrl.hidden=false;buttons();
}
new MutationObserver(select).observe(document.body,{attributes:true,attributeFilter:['data-city']});
new ResizeObserver(()=>{resize();draw()}).observe(stage);
new IntersectionObserver(([entry])=>visible=entry.isIntersecting).observe(stage);
canvas.addEventListener('webglcontextlost',()=>{playing=false;ctrl.hidden=true;host.textContent='3D graphics paused. Refresh to retry.'},{once:true});
select();
function frame(ms){
 requestAnimationFrame(frame);
 if(!playing||!visible||document.hidden){prev=ms;return}
 if(ms-prev<30)return;
 t+=Math.min(.12,(ms-prev)/1000);prev=ms;draw();
}
requestAnimationFrame(frame);
