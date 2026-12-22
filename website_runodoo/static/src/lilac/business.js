/* Runodoo Business page: the scroll film, the "make yours" demo, plans and questions. No libraries.
   Lilac is the real picture (lilac.webp) bent by a small WebGL shader; without WebGL the still picture is shown.
   Scenes (t): -2 hosting, -1 Community Plus, 0 sleep, 1 backup, 2 staging twin, 3 connected, 4 your data; `spots` places Lilac. */
{
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)],calm=matchMedia('(prefers-reduced-motion:reduce)');
const cl=(v,a=0,b=1)=>Math.min(b,Math.max(a,v)),sm=(a,b,v)=>{v=cl((v-a)/(b-a));return v*v*(3-2*v)},mix=(a,b,f)=>a+(b-a)*f;

/* ---------- lower sections ---------- */
let li=0;$$('#hi b').forEach(b=>{const w=b.textContent;b.setAttribute('aria-label',w);b.innerHTML=[...w].map(c=>`<i aria-hidden="true" style="--i:${li++}">${c}</i>`).join('')});
$('#big').innerHTML=$('#big').textContent.trim().split(' ').map((w,i)=>`<span style="--i:${i}">${w}</span>`).join(' ');
$$('#rings i').forEach((e,i)=>e.style.setProperty('--i',i));
const FT=['nightly backups','a staging copy','safe updates','e-mail that lands','your own address','help by e-mail'],roll1=$('#roll');
if(calm.matches){roll1.style.height='auto';roll1.textContent='backups, test copies, e-mail and more'}
else{let k=0;roll1.innerHTML=FT.map(x=>`<b>${x}</b>`).join('');setInterval(()=>{k=(k+1)%FT.length;$$('#roll b').forEach(b=>b.style.transform=`translateY(${-k*100}%)`)},1900)}
const APPS=[['Sales','#fff','M4 20V10M12 20V4M20 20v-7'],['Invoicing','#FFD3B8','M6 3h12v18l-3-2-3 2-3-2-3 2zM10 8h4M10 12h4'],['Stock','#9CF0D9','M3 8l9-5 9 5v8l-9 5-9-5zM3 8l9 5 9-5M12 13v8'],['Shop','#F9B7C0','M5 9h14l-1 11H6zM9 9V7a3 3 0 0 1 6 0v2'],['Customers','#fff','M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 20c1-4 4-5 8-5s7 1 8 5'],['Website','#C9BCF6','M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3c4 5 4 13 0 18-4-5-4-13 0-18'],['Staff','#FFD3B8','M4 7h16v13H4zM9 7V4h6v3M4 13h16']];
const tile=([n,c,d])=>`<div class="tile" data-n="${n}" style="background:${c}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${d}"/></svg>${n}</div>`;
$('#chips').innerHTML=APPS.map((a,i)=>`<button type="button" class="o_no_wait_lazy_js" aria-pressed="${i<5}" data-i="${i}">${a[0]}</button>`).join('');
$('#grid').innerHTML=APPS.slice(0,5).map(tile).join('');
$('#chips').onclick=e=>{const b=e.target.closest('button');if(!b)return;const on=b.getAttribute('aria-pressed')!=='true',a=APPS[b.dataset.i];b.setAttribute('aria-pressed',on);
  if(on)$('#grid').insertAdjacentHTML('beforeend',tile(a));else $(`.tile[data-n="${a[0]}"]`)?.remove()};
const slug=()=>{$('#url').textContent=($('#biz').value.toLowerCase().normalize('NFD').replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'')||'your-name')+'.runodoo.online'};$('#biz').oninput=slug;slug();
addEventListener('pointermove',e=>{$('#win').style.setProperty('--ry',mix(-12,4,e.clientX/innerWidth)+'deg');$('#win').style.setProperty('--rx',mix(7,-3,e.clientY/innerHeight)+'deg')});

// plans: the server writes the cards from the hosting-plan products; here the price digits roll between month and year
const plans=$$('.plan'),GL='0123456789,.',GW={0:.679,1:.392,2:.59,3:.592,4:.689,5:.595,6:.637,7:.62,8:.66,9:.637};
plans.forEach(el=>{const n=el.querySelector('.num'),a=el.dataset.month||el.dataset.year,b=el.dataset.year||a,L=Math.max(a.length,b.length);
  el.val=[a.padStart(L),b.padStart(L)];n.innerHTML=[...el.val[0]].map((c,k)=>/^\D\D$/.test(c+el.val[1][k])?`<span aria-hidden="true"><i>${c.trim()||el.val[1][k]}</i></span>`:`<span aria-hidden="true"><i>${[...GL].map(d=>`<i>${d}</i>`).join('')}</i></span>`).join('')});
const roll=y=>plans.forEach(el=>{const s=el.val[y],n=el.querySelector('.num'),d=el.dataset;n.setAttribute('aria-label',s.trim());
  [...n.children].forEach((c,k)=>{const h=s[k],reel=c.firstChild.children.length;c.style.width=h==' '?'0':h in GW?GW[h]-.02+'em':'.24em';c.style.overflow=reel||h==' '?'hidden':'';
    if(reel&&h!=' ')c.firstChild.style.transform=`translateY(${-GL.indexOf(h)}em)`});
  el.querySelector('.per').textContent=d.cur+' / '+((y?d.year:!d.month)?'year':'month')});
roll(0);$$('.pick input').forEach(i=>i.onchange=()=>roll(+i.value));
const pick=p=>{if(!p)return;plans.forEach(x=>x.classList.toggle('on',x===p));$('#plans').style.gridTemplateColumns=plans.map(x=>x===p?'1.45fr':'1fr').join(' ')},sel=e=>pick(e.target.closest('.plan'));
pick($('.plan.on')||plans[plans.length>>1]);$('#plans').addEventListener('click',sel);$('#plans').addEventListener('focusin',sel);$('#plans').addEventListener('pointerover',e=>{if(e.pointerType=='mouse')sel(e)});

$('#qs').onclick=e=>{const b=e.target.closest('button');if(b)b.setAttribute('aria-expanded',b.closest('.q').classList.toggle('open'))};
const seen=new IntersectionObserver(es=>es.forEach(e=>e.isIntersecting&&e.target.classList.add('in')),{rootMargin:'0px 0px -8% 0px'});$$('.rise').forEach(e=>seen.observe(e));

/* ---------- film props ---------- */
$('#stars').innerHTML=Array.from({length:46},(_,i)=>`<i class="star" style="left:${(i*61.8)%100}%;top:${(i*37.7)%78}%;scale:${.5+(i*7%10)/9};animation-delay:-${i*.37%2.6}s"></i>`).join('');
const front=$('#front'),back=$('#back'),mk=(c,t)=>{const d=document.createElement('div');d.className=c;d.innerHTML=t;front.append(d);return d};
const wiz=T=>{const u=calm.matches?6:(T*1.15)%8.5;$$('#wl li').forEach((e,k)=>e.classList.toggle('y',u>k+.6))};
const env=Array.from({length:11},(_,i)=>mk('env',`<span>${['Invoice','Quote','Order','Receipt'][i%4]}</span>`));
const REC=['Customers','Invoices','Products','Orders','Stock','Photos','Payments','Suppliers','Files'],rec=REC.map(r=>mk('rec',r));
const tagA=mk('tagx','Your real Odoo'),tagB=mk('tagx','The twin');
env.forEach(e=>back.append(e));[...env,...rec,tagA,tagB].forEach(e=>e.setAttribute('aria-hidden','true'));

/* ---------- Lilac: the real picture, bent by a shader ---------- */
const cv=$('#gl'),gl=cv.getContext('webgl',{premultipliedAlpha:true,alpha:true,antialias:false});let U={},ready=false;
const VS=`attribute vec2 a;uniform vec4 R;uniform vec2 V;varying vec2 p;void main(){p=mix(vec2(-90.,60.),vec2(954.,1130.),a);vec2 s=vec2(R.x+(p.x-432.)*R.z*R.w,R.y+(p.y-996.)*R.z);gl_Position=vec4(s/V*vec2(2.,-2.)+vec2(-1.,1.),0.,1.);}`;
const FS=`precision highp float;varying vec2 p;uniform sampler2D T;uniform float wave,open,doze,tilt,br,glow,scan,mode,rimA,sh;uniform vec2 look,rimD;uniform vec3 tint,rimC,shC;
vec4 tx(vec2 q){vec2 u=q/vec2(864.,1152.);return texture2D(T,u)*step(0.,u.x)*step(u.x,1.)*step(0.,u.y)*step(u.y,1.);}
vec2 rot(vec2 q,vec2 c,float a){q-=c;float s=sin(a),k=cos(a);return c+vec2(k*q.x-s*q.y,s*q.x+k*q.y);}
float left(vec2 q){float x=q.y<541.?206.+(q.y-515.)*.31:q.y<566.?214.+(q.y-541.)*.64:230.+(q.y-566.)*1.25;return q.x-x;}
vec2 eye(vec2 q,vec2 e){vec2 d=q-e;float lim=d.y>0.?31.:38.;float in_=1.-smoothstep(27.,35.,abs(d.x));float y=d.y-doze*5.*(1.-d.x*d.x/600.);
  float k=min(abs(y)/open,max(abs(y),lim));return vec2(q.x,mix(q.y,e.y+sign(y)*k,in_*step(abs(d.y),lim+4.)*step(open,.985)));}
void main(){
  if(mode>1.5){vec2 d=(p-vec2(440.,992.))/vec2(250.,34.);float a=exp(-dot(d,d)*2.6)*sh;gl_FragColor=vec4(shC*a,a);return;}
  vec2 b=vec2(432.+(p.x-432.)/(1.-br*.7),996.-(996.-p.y)/(1.+br));
  vec2 r=rot(b,vec2(250.,642.),-wave);
  float am=(1.-smoothstep(-1.5,1.5,left(r)))*(1.-smoothstep(238.,262.,r.x))*(1.-smoothstep(688.,704.,r.y));
  vec4 arm=tx(r)*am;
  float hw=smoothstep(690.,540.,b.y);vec2 q=rot(b,vec2(432.,640.),-tilt*hw);q.x-=look.x*.35*hw;
  float f=length((q-vec2(432.,465.))/vec2(205.,165.));q-=look*(1.-smoothstep(.15,1.,f));
  q=q.x<432.?eye(q,vec2(340.,465.)):eye(q,vec2(524.,465.));
  float bm=(1.-smoothstep(-1.5,1.5,left(q)))*(1.-smoothstep(224.,242.,q.x))*(1.-smoothstep(688.,704.,q.y));
  vec4 c=tx(q)*(1.-bm);c=arm+c*(1.-arm.a);
  float ra=max((tx(q+rimD*1.2).a+tx(q+rimD).a+tx(q+rimD*.8).a+tx(q+rimD*.6).a+tx(q+rimD*.45).a+tx(q+rimD*.3).a+tx(q+rimD*.15).a)/7.,arm.a*(tx(r+rimD).a+tx(r+rimD*.5).a)*.5);
  float o=length(q-vec2(431.,772.));float ring=smoothstep(58.,68.,o)*(1.-smoothstep(114.,126.,o));
  c.rgb=c.rgb*tint+rimC*rimA*c.a*(1.-ra);
  c.rgb+=c.a*glow*(ring*vec3(.32,.05,.3)+exp(-max(o-120.,0.)/60.)*(1.-ring)*vec3(.1,.02,.08));
  if(mode>.5){float l=dot(c.rgb,vec3(.3,.59,.11));float un=smoothstep(scan-6.,scan+6.,p.y);vec3 g=(l*.75+.25*c.a)*vec3(.80,.66,1.);float st=.55+.25*step(.5,fract(p.y/16.));
    vec4 raw=vec4(g*st,c.a*st);c=mix(c,raw,1.-un);c+=vec4(.61,.94,.85,1.)*c.a*exp(-abs(p.y-scan)/7.);}
  gl_FragColor=c;}`;
if(gl){
  const P=gl.createProgram();for(const[t,s]of[[gl.VERTEX_SHADER,VS],[gl.FRAGMENT_SHADER,FS]]){const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))console.error(gl.getShaderInfoLog(o));gl.attachShader(P,o)}
  gl.linkProgram(P);gl.useProgram(P);gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([0,0,1,0,0,1,1,1]),gl.STATIC_DRAW);
  gl.enableVertexAttribArray(gl.getAttribLocation(P,'a'));gl.vertexAttribPointer(gl.getAttribLocation(P,'a'),2,gl.FLOAT,false,0,0);
  for(const n of 'R V wave open doze tilt br glow scan mode rimA sh look rimD tint rimC shC'.split(' '))U[n]=gl.getUniformLocation(P,n);
  gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
  const im=$('#fall'),up=()=>{gl.bindTexture(gl.TEXTURE_2D,gl.createTexture());gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,true);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,im);
    for(const[k,v]of[[gl.TEXTURE_MIN_FILTER,gl.LINEAR],[gl.TEXTURE_MAG_FILTER,gl.LINEAR],[gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE],[gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE]])gl.texParameteri(gl.TEXTURE_2D,k,v);ready=true};
  im.decode().then(up);
}else $('#fall').style.display='block';

/* ---------- director ---------- */
const BG=[[220,192,240],[156,240,217],[157,134,226],[33,16,48],[255,211,184],[249,183,192],[201,188,246]],SH=[[.45,.22,.5],[.1,.4,.4],[.25,.12,.5],[.03,0,.08],[.55,.25,.15],[.55,.15,.25],[.3,.2,.55]];
const col=(A,t)=>{const i=Math.min(3,Math.floor(t)),f=sm(.32,.68,t-i);return A[i+2].map((v,k)=>mix(v,A[i+3][k],f))};
const stage=$('#stage'),film=$('#film'),end=$('#end'),layers=$$('[data-s]');let W,H,cur=-2,mx=0,my=0,lx=0,ly=0,hopV=0,hop=0,sq=0,sqv=0,nextB=2,bT=9,last=0,host=stage,box={x:0,y:0,s:1},born=performance.now();
const size=()=>{W=host.clientWidth;H=host.clientHeight;const d=Math.min(devicePixelRatio||1,2);cv.width=W*d;cv.height=H*d;if(gl)gl.viewport(0,0,cv.width,cv.height)};
addEventListener('resize',size);size();
addEventListener('pointermove',e=>{mx=e.clientX/innerWidth*2-1;my=e.clientY/innerHeight*2-1});
addEventListener('pointerdown',e=>{const r=host.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top;if(Math.abs(x-box.x)<250*box.s&&y<box.y&&y>box.y-820*box.s&&!e.target.closest('a,button')){hopV=9;sqv=-.06}});
const spots=()=>{const m=W<861;return m?[[.5,.70,.265],[.21,.51,.285],[.5,.86,.56],[.6,.54,.38],[.29,.53,.30],[.6,.47,.32],[.5,.53,.36]]:[[.5,.965,.56],[.855,.965,.60],[.528,.965,.70],[.77,.97,.78],[.6,.93,.56],[.73,.96,.72],[.72,.96,.72]]};
const show=(e,o)=>{e.style.opacity=o;e.style.visibility=o<.01?'hidden':'visible'};
const put=(e,x,y,s,r=0)=>e.style.transform=`translate(${x.toFixed(1)}px,${y.toFixed(1)}px) scale(${s.toFixed(3)}) rotate(${r.toFixed(1)}deg)`;
const draw=(x,y,s,o)=>{gl.uniform2f(U.V,W,H);gl.uniform4f(U.R,x,y,s,1);for(const k in o){const v=o[k];v.length==2?gl.uniform2fv(U[k],v):v.length==3?gl.uniform3fv(U[k],v):gl.uniform1f(U[k],v)}gl.drawArrays(gl.TRIANGLE_STRIP,0,4)};
function frame(now){
  requestAnimationFrame(frame);const dt=Math.min(.05,(now-last)/1000||.016);last=now;const T=calm.matches?0:now/1000;
  const er=end.getBoundingClientRect(),fr=film.getBoundingClientRect(),atEnd=er.top<innerHeight,on=fr.bottom>0;
  const want=atEnd&&!on?end:stage;if(want!==host){host=want;host.append(cv);host.append($('#fall'));size()}
  if(!on&&!atEnd)return;
  if(W!==host.clientWidth||H!==host.clientHeight)size();
  const vh=stage.clientHeight,goal=cl(-fr.top/Math.max(1,fr.height-vh))*7.05-2;cur=calm.matches?(goal>4.5?goal:Math.round(goal)):Math.abs(goal-cur)>2?goal:mix(cur,goal,1-Math.exp(-dt*9));
  const t=cl(cur,-2,4),i=Math.min(3,Math.floor(t)),f=sm(.3,.7,t-i),A=spots(),a=A[i+2],b=A[i+3];
  let nx=mx,ny=my;if(t>2.5&&t<3.5){nx=Math.sin(T*1.3)*.8;ny=-.6}lx=mix(lx,nx,1-Math.exp(-dt*6));ly=mix(ly,ny,1-Math.exp(-dt*6));
  hopV-=dt*32;hop=Math.max(0,hop+hopV*dt*60);if(hop<=0){if(hopV<-3)sqv=-.05;hopV=0}sqv+=(-sq*160-sqv*9)*dt;sq=cl(sq+sqv*dt*12,-.12,.12);
  const sleep=host===end?0:sm(.62,.86,t)*(1-sm(1.32,1.5,t));
  if(T>nextB){bT=0;nextB=T+2.2+Math.random()*3}bT+=dt;const bl=calm.matches?1:1-Math.sin(cl(bT/.2)*Math.PI);
  const open=Math.max(.13,Math.min(1-sleep,bl));
  let wv=calm.matches?0:(Math.sin(T*7)*.13-.02)*cl(Math.sin(T*.9)*2+.6)*(1-sleep)-sleep*.17;
  const base={wave:wv,open,doze:sleep,look:[lx*17*(1-sleep),ly*11*(1-sleep)],tilt:(Math.sin(T*1.1)*.022+lx*.035)*(1-sleep)+sleep*(.10+Math.sin(T*1.2)*.012),br:Math.sin(T*(sleep>.5?1.2:2.2))*mix(.007,.014,sleep)+sq,glow:0,scan:0,mode:0,rimA:0,rimD:[0,0],rimC:[1,.9,.8],tint:[1,1,1],sh:.42,shC:[.5,.25,.3]};
  if(gl){gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT)}
  if(host===end){
    const m=W<861,k=sm(1,.25,er.top/innerHeight),s=(m?.56:.98)*H/816,x=W*(m?.5:.72),y=H*(m?.87:1.30)+(1-k)*H*.6-hop;box={x,y,s};
    if(ready)draw(x,y,s,base);else if(!gl)$('#fall').style.transform=`translate(${x-432*s}px,${y-996*s}px) scale(${s})`;return}
  const s=mix(a[2],b[2],f)*(W<861?H:Math.min(H,W*.78))/816,jump=calm.matches?0:Math.sin(f*Math.PI)*H*(W<861?.05:.13),intro=calm.matches?1:1-Math.pow(1-cl((now-born-250)/900),3),over=calm.matches?0:Math.sin(cl((now-born-250)/1300)*Math.PI*2)*.05*(1-cl((now-born-250)/1300));
  const x=mix(a[0],b[0],f)*W+(t<.4?lx*-10:0),y=mix(a[1],b[1],f)*H-jump-hop+(1-intro)*H*.8;box={x,y,s};
  base.tilt+=Math.sin(f*Math.PI)*(b[0]-a[0])*.35;base.br+=over+Math.sin(f*Math.PI)*.03;
  const C=col(BG,t),nt=sm(.36,.66,t)*(1-sm(1.34,1.64,t));stage.style.backgroundColor=`rgb(${C.map(Math.round)})`;
  base.shC=col(SH,t);base.sh=.42*(1-jump/(H*.2));base.tint=[mix(1,.60,nt),mix(1,.52,nt),mix(1,.80,nt)];base.rimA=nt*.55;base.rimD=[16,-13];base.rimC=[1,.88,.7];
  const w3=sm(2.55,2.85,t)*(1-sm(3.2,3.5,t)),w2=sm(1.6,1.85,t)*(1-sm(2.25,2.5,t)),w4=sm(3.55,3.9,t);
  base.glow=w3*(.32+.22*Math.sin(T*6))+w4*.35+sm(4,4.5,cur);
  const m=W<861,tw=sm(1.62,1.95,t)*(1-sm(2.2,2.45,t)),scan=mix(1040,120,sm(1.82,2.22,t)),bx=x+tw*W*(m?.42:.235),done=scan<170;
  if(ready){draw(x,y,s,{...base,mode:2});
    if(tw>.01){draw(bx,y,s,{...base,mode:2,sh:.42*tw});draw(bx,y,s,{...base,mode:1,scan:done?-60:scan,wave:done?base.wave:0,open:1,look:[-14,0]})}
    draw(x,y,s,base)}
  else if(!gl)$('#fall').style.transform=`translate(${x-432*s}px,${y-996*s}px) scale(${s})`;
  layers.forEach(l=>{const d=t-l.dataset.s,o=1-sm(.34,.49,Math.abs(d));show(l,o);if(!calm.matches&&l.classList.contains('say'))l.style.transform=`translateY(${(-d*46).toFixed(2)}vh)`});
  if(t<.6&&!calm.matches){const h=$('#hi').children,d=Math.abs(t)*70,o=(t+2)*62;h[0].style.transform=`translate(${-d-lx*.6}vw,${ly*6}px)`;h[1].style.transform=`translate(${d-lx*.6}vw,${ly*6}px)`;
    $('#big').style.transform=`translate(${-lx*8}px,${-(t+2)*70}vh)`;$('#ce').style.transform=`translate(${-o-lx*.5}vw,${ly*-8+Math.sin(T*1.3)*7}px)`;$('#ee').style.transform=`translate(${o-lx*.5}vw,${ly*-8+Math.sin(T*1.3+2)*7}px)`}
  if(t>-1.6&&t<-.4)wiz(T);
  if(t<-1)$('#rings').style.transform=`translate(${x}px,${y-224*s}px)`;
  const mins=Math.round(sm(.45,.95,t)*360),hh=(22+Math.floor(mins/60))%24;$('#clock').textContent=String(hh).padStart(2,'0')+':'+String(mins%60).padStart(2,'0');
  const top=y-820*s-24;[[tagA,x],[tagB,bx]].forEach(([e,X],k)=>{show(e,w2*(k?sm(.7,1,tw):1));put(e,X-e.offsetWidth/2,top-(m?14:20),1)});
  tagB.textContent=done?'It works. Go live?':'Staging: the twin';tagB.classList.toggle('ok',done);
  const ox=x,oy=y-224*s;env.forEach((e,k)=>{const u=(T*.2+k/env.length+.03)%1,g=1-Math.pow(1-u,1.7),an=(m?-168+(k*47)%156:-122+(k*47)%128)*Math.PI/180,R=Math.max(W*.5,H*.75);
    show(e,w3*sm(0,.06,u)*(1-sm(.86,1,u)));put(e,ox+Math.cos(an)*R*g,oy+Math.sin(an)*R*g*.86-Math.sin(g*Math.PI)*H*.05,.15+g*1.15,Math.sin(k*9+u*5)*22)});
  rec.forEach((e,k)=>{const an=T*.45+t*2.6+k/rec.length*Math.PI*2,z=Math.sin(an),rx=Math.min(W*(m?.40:.225),420),par=z>0?front:back;if(e.parentNode!==par)par.append(e);
    const q=.76+.3*z;show(e,w4*mix(.75,1,z*.5+.5));e.style.zIndex=1;put(e,x+Math.cos(an)*rx*w4-e.offsetWidth/2,y-330*s+z*H*(m?.07:.10)+Math.cos(an)*H*-.05-20,q*w4)});
  const ir=sm(4.35,5,cur);$('#iris').style.transform=`translate(${ox}px,${oy}px) scale(${ir*ir*Math.hypot(W,H)*2.1/100})`;
  if(calm.matches===false&&t-i>.29&&t-i<.31)hopV=0;
}
requestAnimationFrame(frame);
}
