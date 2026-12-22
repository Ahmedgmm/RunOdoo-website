/* Runodoo Developer page: one Git line runs under every scene, then "Try a push", prices and questions. No libraries.
   Lilac is the real picture (lilac.webp) bent by a small WebGL shader; without WebGL the still picture is shown. */
{
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)],calm=matchMedia('(prefers-reduced-motion:reduce)').matches,rtl=document.documentElement.dir=='rtl';
const cl=(v,a=0,b=1)=>Math.min(b,Math.max(a,v)),sm=(a,b,v)=>{v=cl((v-a)/(b-a));return v*v*(3-2*v)},mix=(a,b,f)=>a+(b-a)*f,TAU=Math.PI*2;

/* ---------- lower sections ---------- */
$('#h1').innerHTML=$('#h1').textContent.trim().split(' ').map((w,i)=>`<span style="--i:${i}">${w}</span>`).join(' ');
// plans: the server writes the table from the hosting-plan products; here the prices count between month and year
const heads=$$('#plans thead th[scope=col]');
let shown=heads.map(()=>0),pr=0;const price=y=>{const my=++pr,to=heads.map(h=>+((y?h.dataset.year:h.dataset.month)||h.dataset.month||h.dataset.year).replace(/,/g,'')),from=[...shown],t0=performance.now(),b=$$('#plans thead b');
  $$('#plans thead small').forEach((e,i)=>{const d=heads[i].dataset;e.textContent=d.cur+' / '+((y?d.year:!d.month)?'year':'month')});
  const st=n=>{if(my!==pr)return;const u=calm||!from[0]?1:cl((n-t0)/500),f=1-(1-u)**4;b.forEach((e,i)=>{shown[i]=u<1?Math.round(mix(from[i],to[i],f)):to[i];e.textContent=shown[i].toLocaleString('en-US')});if(u<1)requestAnimationFrame(st)};st(t0)};
price(0);$$('.pick input').forEach(i=>i.onchange=()=>price(+i.value));

$('#qs').onclick=e=>{const b=e.target.closest('button');if(b)b.setAttribute('aria-expanded',b.closest('.q').classList.toggle('open'))};

/* the demo push: same order and wording as the real deploy log */
let run=0;const slug=v=>v.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'').slice(0,30).replace(/-$/,'')||'branch';
async function push(fast){const me=++run,v=$('#br').value.trim()||'branch',s=slug(v),up=$('#ver').checked,bad=$('#bad').checked,out=$('#out'),res=$('#res'),esc=x=>x.replace(/[&<>]/g,c=>`&#${c.charCodeAt()};`);
  const L=[`$ git push origin ${v}`,`checked out 4f1c9ae: Add loyalty points`,`addons paths: ['shop_addons'] — 6 modules`,`building odoohost/shop-${s}:4f1c9ae`,up?'!updating: loyalty_points':'!no module version changed — no upgrade needed','started the new container, waiting for health check',...(bad?['!new container unhealthy — keeping the old one']:['traffic switched to the new container',`live at https://shop-${s}.runodoo.online`])];
  out.innerHTML='';res.className='res';res.lastChild.textContent='Building…';
  for(const l of L){if(!fast&&!calm)await new Promise(r=>setTimeout(r,l[0]=='$'?80:430));if(me!==run)return;out.insertAdjacentHTML('beforeend',`<li${l[0]=='!'?' class="hi"':''}>${esc(l.replace(/^!/,''))}</li>`)}
  res.classList.toggle('ok',!bad);res.lastChild.textContent=bad?'Build failed. The last good version is still online.':`shop-${s}.runodoo.online is running`}
$('#push').onclick=()=>push();$('#br').onkeydown=e=>{if(e.key=='Enter')push()};push(true);

/* ---------- Lilac: the real picture, bent by a shader ---------- */
const cv=$('#gl'),gl=cv.getContext('webgl',{premultipliedAlpha:true,alpha:true,antialias:false});let U={},ready=false;
const VS=`attribute vec2 a;uniform vec3 R;uniform vec2 V;varying vec2 vp;void main(){vp=mix(vec2(-190.,60.),vec2(1054.,1130.),a);vec2 s=R.xy+(vp-vec2(432.,996.))*R.z;gl_Position=vec4(s/V*vec2(2.,-2.)+vec2(-1.,1.),0.,1.);}`;
const FS=`precision highp float;varying vec2 vp;uniform sampler2D T;uniform float wave,open,doze,tilt,br,glow,scan,mode,rimA,sh,al,gli,pix,sat;uniform vec2 look,rimD;uniform vec3 tint,rimC,shC;
float hs(vec2 q){return fract(sin(dot(q,vec2(12.9898,78.233)))*43758.5453);}
vec4 tx(vec2 q){vec2 u=q/vec2(864.,1152.);return texture2D(T,u)*step(0.,u.x)*step(u.x,1.)*step(0.,u.y)*step(u.y,1.);}
vec2 rot(vec2 q,vec2 c,float a){q-=c;float s=sin(a),k=cos(a);return c+vec2(k*q.x-s*q.y,s*q.x+k*q.y);}
float left(vec2 q){float x=q.y<541.?206.+(q.y-515.)*.31:q.y<566.?214.+(q.y-541.)*.64:230.+(q.y-566.)*1.25;return q.x-x;}
vec2 eye(vec2 q,vec2 e){vec2 d=q-e;float lim=d.y>0.?31.:38.;float in_=1.-smoothstep(27.,35.,abs(d.x));float y=d.y-doze*5.*(1.-d.x*d.x/600.);
  float k=min(abs(y)/open,max(abs(y),lim));return vec2(q.x,mix(q.y,e.y+sign(y)*k,in_*step(abs(d.y),lim+4.)*step(open,.985)));}
void main(){vec2 p=vp;
  if(mode>1.5){vec2 d=(p-vec2(440.,992.))/vec2(250.,34.);float a=exp(-dot(d,d)*2.6)*sh;gl_FragColor=vec4(shC*a,a);return;}
  p.x+=gli*(hs(vec2(floor(p.y/46.),floor(gli*7.)+scan))-.5)*2.*step(.45,hs(vec2(floor(p.y/46.),gli)));
  float raw=step(.5,mode)*step(p.y,scan);vec2 cell=floor(p/pix);if(raw>.5)p=(cell+.5)*pix;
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
  c.rgb=mix(vec3(dot(c.rgb,vec3(.3,.59,.11))),c.rgb,sat)*tint+rimC*rimA*c.a*(1.-ra);
  c.rgb+=c.a*glow*(ring*vec3(.32,.05,.3)+exp(-max(o-120.,0.)/60.)*(1.-ring)*vec3(.1,.02,.08));
  if(raw>.5){float l=dot(c.rgb,vec3(.3,.59,.11));vec2 g=abs(fract(vp/pix)-.5);float gap=step(max(g.x,g.y),.44);float keep=step(hs(cell),1.15-(scan-vp.y)/620.);
    float k=step(.5,c.a)*gap*keep;c=vec4(floor(l*5.+.5)/5.*vec3(.80,.62,1.),1.)*k;}
  if(mode>.5)c+=vec4(.61,.94,.85,1.)*c.a*exp(-abs(vp.y-scan)/7.);
  gl_FragColor=c*al;}`;
if(gl){
  const P=gl.createProgram();for(const[t,s]of[[gl.VERTEX_SHADER,VS],[gl.FRAGMENT_SHADER,FS]]){const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))console.error(gl.getShaderInfoLog(o));gl.attachShader(P,o)}
  gl.linkProgram(P);gl.useProgram(P);gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([0,0,1,0,0,1,1,1]),gl.STATIC_DRAW);
  gl.enableVertexAttribArray(gl.getAttribLocation(P,'a'));gl.vertexAttribPointer(gl.getAttribLocation(P,'a'),2,gl.FLOAT,false,0,0);
  for(const n of 'R V wave open doze tilt br glow scan mode rimA sh al gli pix sat look rimD tint rimC shC'.split(' '))U[n]=gl.getUniformLocation(P,n);
  gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
  $('#fall').decode().then(()=>{gl.bindTexture(gl.TEXTURE_2D,gl.createTexture());gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,true);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,$('#fall'));
    for(const[k,v]of[[gl.TEXTURE_MIN_FILTER,gl.LINEAR],[gl.TEXTURE_MAG_FILTER,gl.LINEAR],[gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE],[gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE]])gl.texParameteri(gl.TEXTURE_2D,k,v);ready=true});
}else $('#fall').style.display='block';

/* ---------- stage set-up ---------- */
const stage=$('#stage'),film=$('#film'),end=$('#end'),says=$$('.say'),N=says.length-1,g=$('#bg').getContext('2d'),FLIP=[3,8];
//  background, line colour, [u, lift, size] desktop, the same on phones. u and size are parts of the picture area beside (or above) the text.
const SC=[
 ['#1C0C20','#DCC0F0',[.42,0,.86],[.40,0,.98]],
 ['#2B1B5A','#C9BCF6',[.80,0,.44],[.80,0,.50]],
 ['#120718','#9CF0D9',[.52,0,.92],[.50,0,1]],
 ['#9CF0D9','#2B1220',[.78,0,.62],[.76,0,.72]],
 ['#151A4A','#C9BCF6',[.30,0,.61],[.26,0,.80]],
 ['#0F2742','#8FC9E8',[.52,-.50,1.0],[.5,-.46,1.0]],
 ['#063B3C','#9CF0D9',[.52,.21,.50],[.5,.20,.52]],
 ['#3A1248','#F9B7C0',[.52,.22,.48],[.5,.22,.50]],
 ['#DCC0F0','#2B1220',[.5,0,.50],[.5,0,.60]],
 ['#241519','#FFD3B8',[.52,.36,.56],[.5,.36,.60]]];
const hex=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)),BG=SC.map(s=>hex(s[0])),LC=SC.map(s=>hex(s[1])),rgb=c=>`rgb(${c.map(Math.round)})`;
$('#rail').innerHTML=says.map((s,i)=>`<a href="#top" data-i="${i}" aria-label="${s.dataset.n}"><i></i><span>${s.dataset.n}</span></a>`).join('');
const span=N+.75;$('#rail').onclick=e=>{const a=e.target.closest('a');if(!a)return;e.preventDefault();scrollTo({top:film.getBoundingClientRect().top+scrollY+(film.offsetHeight-stage.clientHeight)*a.dataset.i/span,behavior:'instant'})};
const mk=(c,t)=>{const d=document.createElement('div');d.className=c;d.innerHTML=t;d.setAttribute('aria-hidden','true');stage.insertBefore(d,$('#rail'));return d};
const tg=(k,c)=>Array.from({length:k},()=>mk('tag '+(c||''),''));
const tPush=tg(3),tSwap=tg(2),tErr=tg(3,'r'),tSt=tg(2),tFil=tg(1),tBack=tg(1,'m'),tWall=tg(4),tSrv=tg(1);
const MODS=[['Assets','om_account_asset'],['Budgets','om_account_budget'],['Follow-up','om_account_followup'],['Bill scanning','om_account_bill_ocr'],['Fiscal years','om_fiscal_year'],['Bank matching','om_account_reconcile'],['Repeat payments','om_recurring_payments'],['PDF reports','accounting_pdf_reports'],['Dashboards','om_spreadsheet_account'],['Daily reports','om_account_daily_reports'],['Cash forecast','om_account_cash_forecast'],['Currency rates','om_currency_rate_update']].map(m=>mk('mod',`${m[0]}<code>${m[1]}</code>`));
const CMD='git push -u origin feature/loyalty';
const LOG=['INFO shop odoo.modules.loading: 84 modules loaded','INFO shop werkzeug: "GET /web HTTP/1.1" 200','INFO shop odoo.addons.base.models.ir_cron: job done','ERROR shop odoo.http: KeyError: \'loyalty_id\'','INFO shop werkzeug: "GET /shop HTTP/1.1" 200','WARNING shop odoo.models: field has no label','INFO shop werkzeug: "POST /web/dataset/call_kw" 200','INFO shop odoo.addons.mail: mail sent','ERROR shop odoo.sql_db: bad query on loyalty_card','INFO shop werkzeug: "GET /odoo/sales HTTP/1.1" 200','INFO shop odoo.registry: registry loaded'];

let W,H,m,RG=[],cur=0,mx=0,my=0,lx=0,ly=0,hopV=0,hop=0,sq=0,sqv=0,nextB=2,bT=9,last=0,host=stage,box={x:0,y:0,s:1},born=performance.now(),dpr=1;
const size=()=>{W=host.clientWidth;H=host.clientHeight;m=W<861;dpr=Math.min(devicePixelRatio||1,2);cv.width=W*dpr;cv.height=H*dpr;if(gl)gl.viewport(0,0,cv.width,cv.height);
  if(host===stage){const c=$('#bg');c.width=W*dpr;c.height=H*dpr;RG=says.map(s=>m?{x:14,w:W-28,y:84,b:Math.max(230,s.offsetTop-26)}:{x:W*.475,w:W*.525-46,y:H*.115,b:H*.93});RG.forEach(r=>r.h=r.b-r.y)}};
addEventListener('resize',size);size();document.fonts.ready.then(size);
addEventListener('pointermove',e=>{mx=e.clientX/innerWidth*2-1;my=e.clientY/innerHeight*2-1});
addEventListener('pointerdown',e=>{const r=host.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top;if(!calm&&Math.abs(x-box.x)<250*box.s&&y<box.y&&y>box.y-820*box.s&&!e.target.closest('a,button')){hopV=9;sqv=-.06}});
const show=(e,o)=>{e.style.opacity=o;e.style.visibility=o<.01?'hidden':'visible'};
let OFF=0,CUT=1e9;const cutX=(e,l,w)=>{if(CUT<1e8&&(rtl?l<W-CUT:l+w>CUT)){const c=rtl?W-CUT-l:l+w-CUT;e.style.clipPath=c>=w?'inset(50%)':rtl?`inset(0 0 0 ${c}px)`:`inset(0 ${c}px 0 0)`}else if(e.style.clipPath)e.style.clipPath=''};const put=(e,x,y,ax=.5,s=1,r=0)=>{const w=e.offsetWidth;let X=x-w*ax-OFF;X=Math.max(6,Math.min(X,W-w-6))+OFF;cutX(e,X,w);e.style.transform=`translate(${X.toFixed(1)}px,${y.toFixed(1)}px) scale(${s.toFixed(3)}) rotate(${r.toFixed(1)}deg)`};
const txt=(e,t,c)=>{if(e.textContent!==t)e.textContent=t;if(c!=null&&e.className!=='tag '+c)e.className='tag '+c};
const BASE={wave:0,open:1,doze:0,look:[0,0],tilt:0,br:0,glow:0,scan:0,mode:0,rimA:0,rimD:[14,-12],rimC:[1,.86,.95],tint:[1,1,1],sh:.42,shC:[.02,0,.04],al:1,gli:0,pix:40,sat:1};
const lil=(x,y,s,o)=>{if(!ready)return;gl.uniform2f(U.V,W,H);gl.uniform3f(U.R,x,y,s);const a={...BASE,...o};for(const k in a){const v=a[k];v.length==2?gl.uniform2fv(U[k],v):v.length==3?gl.uniform3fv(U[k],v):gl.uniform1f(U[k],v)}gl.drawArrays(gl.TRIANGLE_STRIP,0,4)};
/* canvas helpers */
const ln=(w,c,a=1)=>{g.lineWidth=w;g.strokeStyle=c;g.globalAlpha=a};
const ringAt=(x,y,r,c,a=1,t=.34)=>{g.globalAlpha=a;g.lineWidth=r*t*2;g.strokeStyle=c;g.beginPath();g.arc(x,y,Math.max(.1,r*(1-t)),0,TAU);g.stroke()};
const bz=(p,u)=>{const v=1-u,a=v*v*v,b=3*v*v*u,c=3*v*u*u,d=u*u*u;return[a*p[0]+b*p[2]+c*p[4]+d*p[6],a*p[1]+b*p[3]+c*p[5]+d*p[7]]};
const cur_=(p,k=1)=>{g.beginPath();g.moveTo(p[0],p[1]);if(k>=1)g.bezierCurveTo(...p.slice(2));else for(let i=1;i<=26;i++)g.lineTo(...bz(p,k*i/26));g.stroke()};

/* ---------- director ---------- */
function frame(now){
  requestAnimationFrame(frame);const dt=Math.min(.05,(now-last)/1000||.016);last=now;const T=calm?0:now/1000;
  const er=end.getBoundingClientRect(),fr=film.getBoundingClientRect(),atEnd=er.top<innerHeight&&er.bottom>0,on=fr.bottom>0,want=atEnd&&!on?end:stage;
  if(want!==host){host=want;host.append(cv);host.append($('#fall'));size()}
  if(!on&&!atEnd)return;if(W!==host.clientWidth||H!==host.clientHeight)size();
  lx=mix(lx,mx,1-Math.exp(-dt*6));ly=mix(ly,my,1-Math.exp(-dt*6));
  hopV-=dt*32;hop=Math.max(0,hop+hopV*dt*60);if(hop<=0){if(hopV<-3)sqv=-.05;hopV=0}sqv+=(-sq*160-sqv*9)*dt;sq=cl(sq+sqv*dt*12,-.12,.12);
  if(T>nextB){bT=0;nextB=T+2.2+Math.random()*3}bT+=dt;const bl=calm?1:Math.max(.13,1-Math.sin(cl(bT/.2)*Math.PI));
  const wv=calm?0:(Math.sin(T*7)*.13-.02)*cl(Math.sin(T*.9)*2+.6);
  const base={wave:wv,open:bl,look:[lx*17,ly*11],tilt:Math.sin(T*1.1)*.022+lx*.035,br:Math.sin(T*2.2)*.007+sq};
  if(gl){gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT)}
  const still=(x,y,s)=>{if(!gl)$('#fall').style.transform=`translate(${x-432*s}px,${y-996*s}px) scale(${s})`};
  if(host===end){const s=(m?.52:.80)*H/816,x=W*(rtl?1-(m?.5:.74):(m?.5:.74)),y=H*(m?.74:.97)+(calm?0:sm(.1,.7,er.top/innerHeight)*H*.6)-hop;box={x,y,s};lil(x,y,s,{mode:2,sh:.3});lil(x,y,s,base);still(x,y,s);return}

  const goal=cl(-fr.top/Math.max(1,fr.height-stage.clientHeight))*span;cur=calm?(goal>N+.45?goal:Math.round(goal)):Math.abs(goal-cur)>2?goal:mix(cur,goal,1-Math.exp(-dt*9));
  const t=cl(cur,0,N),i=Math.min(N-1,Math.floor(t)),f=sm(.3,.7,t-i),D=rtl?-1:1,near=Math.round(t);
  const wf=sm(.2,.8,t-i),off=n=>(n==i?0:n==i+1?1-wf:9)*W*D,edge=(1-wf)*W,X=(n,u)=>{const r=RG[n],x=r.x+u*r.w;return(rtl?W-x:x)+off(n)},Y=(n,v)=>RG[n].b-v*RG[n].h,wt=n=>n==i?+(wf<1):n==i+1?+(wf>0):0,soft=n=>n==i?1-f:n==i+1?f:0;
  const spot=n=>{const q=SC[n][m?3:2],r=RG[n];return{x:r.x+q[0]*r.w,y:r.b-q[1]*r.h,s:q[2]*Math.min(r.h,r.w*1.18)/816}},a=spot(i),b=spot(i+1);
  const jump=calm?0:Math.sin(f*Math.PI)*H*(m?.05:.15),it=calm?1:cl((now-born-200)/900),intro=1-(1-it)**3;
  const s=mix(a.s,b.s,f),x0=mix(a.x,b.x,f)-(1-intro)*W*.6,x=rtl?W-x0:x0,gy=mix(RG[i].b,RG[i+1].b,f),y=mix(a.y,b.y,f)-jump-hop;box={x,y,s};
  const bg=BG[wf>.5?i+1:i],lc='';stage.style.backgroundColor=rgb(bg);
  const lite=FLIP.includes(near);$('#rail').style.color=lite?'#2B1220':'#FBF1F6';
  $$('#rail a').forEach((e,k)=>k==near?e.setAttribute('aria-current','true'):e.removeAttribute('aria-current'));
  says.forEach((e,k)=>{const o=k==i?-wf*W*D:off(k);show(e,wt(k));const x0=e.offsetLeft,w=e.offsetWidth,L=Math.max(0,o-x0),R=Math.max(0,x0+w-o-W);e.style.clipPath=L||R?`inset(-40px ${R?R+'px':'-40px'} -40px ${L?L+'px':'-40px'})`:'none'});
  g.setTransform(dpr,0,0,dpr,0,0);g.clearRect(0,0,W,H);g.lineCap='round';g.lineJoin='round';
  const TW=m?8:12,k1=wt(1),k2=wt(2),k3=wt(3),k4=wt(4),k5=wt(5),k6=wt(6),k7=wt(7),k8=wt(8),k9=wt(9),k0=wt(0);
  const L=u=>u*.95; // the staging column, drawn first
  /* each scene is a panel; the line runs under all of them, one commit after another */
  const gap=m?150:260,ly_=gy+TW*.5+2;
  for(const n of [i,i+1]){if(!wt(n))continue;const o=n==i?-wf*W*D:off(n),bc=rgb(BG[n]),c=rgb(LC[n]);g.save();g.beginPath();g.rect(o-.5,0,W+1,H);g.clip();g.globalAlpha=1;g.fillStyle=bc;g.fillRect(o-1,0,W+2,H);
    if(n==4){const x1=X(4,.55),w=W*1.2;g.fillStyle='#B3143F';if(m)g.fillRect(rtl?x1-w:x1,0,w,ly_);else g.fillRect(rtl?x1-w:x1,0,w,H)}
    ln(TW,c);g.beginPath();g.moveTo(-20,ly_);g.lineTo(W+20,ly_);g.stroke();
    for(let q=-1;q<W/gap+2;q++){const cx=off(n)+q*gap*D+(rtl?W:0),rr=m?10:15;g.fillStyle=n==4&&!m&&cx>X(4,.55)?'#B3143F':bc;g.beginPath();g.arc(cx,ly_,rr,0,TAU);g.fill();ringAt(cx,ly_,rr,c,1,.3)}g.restore()}
  const lcn=n=>rgb(LC[n]),pan=n=>{OFF=off(n);CUT=n==i&&wf>0?edge:1e9;const o=n==i?-wf*W*D:OFF;g.restore();g.save();g.beginPath();g.rect(o,0,W,H);g.clip();if(gl){gl.enable(gl.SCISSOR_TEST);const l=Math.max(0,o),w=Math.max(0,Math.min(W,o+W)-l);gl.scissor(l*dpr,0,w*dpr,H*dpr)}};g.save();
  const ox=x,oy=y-224*s;

  /* 0 lanes grow out of the O */
  if(k0>.01){pan(0);const n=6;for(let q=0;q<n;q++){const ey=RG[0].y+RG[0].h*(m?[.0,.14,.30,.46,.62,.8]:[-.06,.12,.30,.48,.66,.84])[q],ex=X(0,1.35),gx=mix(ox,ex,.45),p=[ox,oy,gx,oy,ox+(ex-ox)*.12,ey,X(0,.92),ey],gr=calm?1:cl((now-born-500-q*110)/900)*1,w=(m?13:26);
      ln(w,'#4B2558',k0);cur_(p,gr);if(gr>=1){g.beginPath();g.moveTo(p[6],p[7]);g.lineTo(ex+W*.4*D,ey);g.stroke()}
      const u=calm?.8:(T*.28+q*.37)%1.6;if(gr>=1&&u<1){const c=bz(p,u);ringAt(c[0],c[1],w*.62,q%2?'#9CF0D9':'#DCC0F0',k0*sm(0,.12,u)*(1-sm(.93,1,u)))}
      if(gr>=1)ringAt(p[6]-(m?0:20)*D,p[7],w*1.05,u>.95?(q%2?'#9CF0D9':'#DCC0F0'):'#7A4A8C',k0)}}

  /* 1 one Odoo per branch */
  const typed=calm?1:sm(.72,1.0,t),cN=Math.round(typed*CMD.length);if(k1>.01){pan(1);const h='<b>$</b> '+CMD.slice(0,cN)+'<i></i>';if($('#cmd').dataset.n!=cN){$('#cmd').dataset.n=cN;$('#cmd').innerHTML=h;$('#cmd').style.minWidth=`calc(${CMD.length+3}ch + 36px)`}
    const r=RG[1],P=m?[[.20,.16],[.50,.08]]:[[.18,.56],[.49,.28]],nm=m?['main','staging','feature/loyalty']:['shop-main.runodoo.online','shop-staging.runodoo.online','shop-feature-loyalty.runodoo.online'];
    P.forEach((q,z)=>{const px=X(1,q[0]),py=Y(1,q[1]),st=X(1,-.12+z*.16),mid=(st+px)/2;ln(TW,lcn(1),k1);cur_([st,gy+TW*.5,mid,gy+TW*.5,mid-30*D,py+TW*.5,px-(m?14:60)*D,py+TW*.5]);g.beginPath();g.moveTo(px-(m?14:60)*D,py+TW*.5);g.lineTo(px+W*1.2*D,py+TW*.5);g.stroke();
      const ss=spot(1).s*(m?.9:1),pp=calm?1:cl((t-.62-z*.05)/.12),up=1-(1-pp)**3+Math.sin(pp*Math.PI)*.16;if(pp>0){lil(px,py,ss*up,{mode:2,sh:.3*k1,al:k1});lil(px,py,ss*up,{...base,al:k1,tint:z?[1,.93,.86]:[.86,1.02,.98],wave:calm?0:Math.sin(T*6+z*2)*.11*cl(Math.sin(T*.8+z*2.4)*2),open:calm?1:Math.max(.13,1-Math.sin(cl(((T+z*1.3)%3.4)/.2)*Math.PI))})}
      show(tPush[z],k1*pp);txt(tPush[z],nm[z]);put(tPush[z],px,py+TW+(m?3:12))});
    show(tPush[2],k1*sm(.75,1,t<1?typed:1));txt(tPush[2],nm[2],'m');put(tPush[2],X(1,.80),m?Y(1,.60):gy+TW+10)}
  else tPush.forEach(e=>show(e,0));

  /* 2 built from blocks, row by row */
  const bp=calm?1:sm(1.74,2.26,t),dis=sm(1.36,1.62,t),scan=t<1.68&&!calm?mix(120,1010,dis):mix(1010,120,bp);$$('#steps li').forEach((e,k)=>e.classList.toggle('y',bp>(k+.6)/6.6));
  if(k2>.01){pan(2);const sy=y-(996-scan)*s;if(bp<1&&bp>0){ln(3,'#9CF0D9',k2*.9);g.beginPath();g.moveTo(X(2,-.02),sy);g.lineTo(X(2,1.05),sy);g.stroke()}
    const bs=40*s;g.save();g.beginPath();g.rect(rtl?0:X(2,-.03),0,RG[2].w*1.2,H);g.clip();for(let q=0;q<46;q++){const u=(T*.32+q*.137)%1,cx=x+((q*97)%820-410)*s,cy=mix(RG[2].y-120,sy,u*u);if(bp<1&&cy<sy){g.globalAlpha=k2*.9*sm(0,.2,u);g.fillStyle=['#DCC0F0','#7F5BA8','#4B3370'][q%3];g.fillRect(cx-bs/2,cy,bs*.88,bs*.88)}}g.restore()}

  /* 3 old and new side by side, visitors move over */
  const cy3=calm?4.2:(T%8),ok3=cy3>2.8&&cy3<7.4,go=sm(2.8,3.3,cy3)*(1-sm(7.4,7.9,cy3)),old=1-sm(4.4,5.2,cy3)*(1-sm(7.4,7.9,cy3));
  if(k3>.01){pan(3);const px=X(3,.24),py=Y(3,0),tx_=X(3,.51),ss=spot(3).s,ty=RG[3].y-(m?10:30),nx=X(3,SC[3][m?3:2][0]);
    const pA=[tx_,-10,tx_,py-RG[3].h*.86,px,py-RG[3].h*.96,px,py-800*ss],pB=[tx_,-10,tx_,py-RG[3].h*.86,nx,py-RG[3].h*.96,nx,py-800*ss];
    ln(m?14:26,'#6FD3B9',k3*mix(1,.35,go));cur_(pA);ln(m?14:26,'#6FD3B9',k3*mix(.35,1,go));cur_(pB);
    for(let q=0;q<9;q++){const u=(T*.42+q/9)%1,c=bz(go>.5?pB:pA,u);ringAt(c[0],c[1],m?6:11,'#2B1220',k3*sm(0,.08,u)*(1-sm(.9,1,u)),.3)}
    lil(px,py,ss,{mode:2,sh:.25*k3*old,al:1});lil(px,py+(1-old)*30,ss*mix(.9,1,old),{...base,al:k3*mix(0,1,old),sat:.25,wave:0,tint:[.82,.86,.9]});
    show(tSwap[0],k3*old);txt(tSwap[0],go>.5?'old version':m?'old: serving':'old version: serving','');put(tSwap[0],px,py+TW+10);show(tSwap[1],k3);txt(tSwap[1],ok3?(m?'new: live':'new version: live'):(m?'new: checking…':'new version: health check…'),ok3?'l':'');put(tSwap[1],nx,py+TW+10);
    if(m){put(tSwap[0],px,py-330*ss,.5);put(tSwap[1],nx,py-330*ss,.5)}}
  else tSwap.forEach(e=>show(e,0));

  /* 4 production sleeps, staging breaks */
  if(k4>.01){pan(4);const px=X(4,m?.77:.80),py=Y(4,0),ss=spot(4).s,beat=calm?0:(T*1.4)%2.2,gg=calm?26:beat<.5?(30+60*Math.random()):0;
    lil(px,py,ss,{mode:2,sh:.35*k4});lil(px,py,ss,{...base,al:k4,gli:gg,scan:calm?3:Math.floor(T*18)%50,tilt:gg?.09*Math.sin(T*40):base.tilt,look:[gg?-14:0,6],tint:[1,.86,.9]});
    const er_=["KeyError: 'loyalty_id'",'column does not exist','upgrade failed'];tErr.forEach((e,k)=>{const o=calm?1:sm(k*.9,k*.9+.15,T%5.5)*(1-sm(4.9,5.3,T%5.5));show(e,k4*o*(m&&(k==1||RG[4].h<230)&&k?0:1));txt(e,er_[k]);put(e,px+(m?[-6,0,8][k]:[-34,46,-10][k]),py-ss*816-(m?18:46)+(m?[0,0,1][k]*ss*816*.62:[0,.20,.60][k]*RG[4].h),.5,.85+.15*o,calm?0:[-3,2,-2][k])});
    const zx=X(4,SC[4][m?3:2][0]);for(let q=0;q<3;q++){const u=calm?.3+q*.25:(T*.25+q/3)%1;g.globalAlpha=k4*sm(0,.2,u)*(1-sm(.7,1,u));g.fillStyle='#C9BCF6';g.font=`700 ${(m?14:26)+u*(m?16:34)}px Montserrat`;g.fillText('z',zx+(150+u*110)*a.s*1.0,py-(690+u*170)*ss)}
    show(tSt[0],k4);txt(tSt[0],m?'production':'production: running');put(tSt[0],zx,py+TW+10);show(tSt[1],k4);txt(tSt[1],m?'staging':'staging: a copy');put(tSt[1],px,py+TW+10);
    if(m){put(tSt[0],zx,py-60);put(tSt[1],px,py-60)}}
  else{tErr.forEach(e=>show(e,0));tSt.forEach(e=>show(e,0))}

  /* 5 the log wall; the filter keeps two lines */
  if(k5>.01){pan(5);const r=RG[5],lh=m?21:34,fs=m?11.5:18,cyc=calm?6:(T%10),q=cl((cyc-2.6)/.9)*(1-sm(9.4,9.8,cyc)),w='ERROR'.slice(0,Math.round(q*5)),flt=sm(3.4,4,cyc)*(1-sm(9.4,9.8,cyc)),top=r.y+(m?34:52),bot=y-816*s-(m?2:8),scr=T*lh*1.6;
    g.save();g.beginPath();g.rect(X(5,-.02)-(rtl?r.w*1.05:0),top-10,r.w*1.1,m?Math.max(20,gy-top+10):H);g.clip();g.font=`600 ${fs}px UMono, monospace`;g.textBaseline='middle';let hit=0;const rows=Math.ceil((r.b-top)/lh)+1,x5=X(5,0),first=Math.floor(scr/lh);
    for(let z=0;z<rows;z++){const id=first+z,l=LOG[((id%LOG.length)+LOG.length)%LOG.length],err=l[0]=='E',yy=top+14+z*lh-scr%lh;
      if(!err||flt<1){g.globalAlpha=k5*(err?1-flt:mix(l[0]=='W'?.9:.62,0,flt));g.fillStyle=err?'#FF9AA8':l[0]=='W'?'#FFD3B8':'#A9D3EC';g.fillText(l,x5,yy)}}
    if(flt>0)LOG.filter(l=>l[0]=='E').concat('ERROR shop odoo.http: TypeError in loyalty_points').slice(0,m?2:3).forEach((l,z)=>{const yy=top+18+z*(lh*1.5),fw=(g.measureText(l).width+24);g.globalAlpha=k5*flt;g.fillStyle='#F9B7C0';g.fillRect(rtl?x5-fw+8:x5-8,yy-lh*.6,fw,lh*1.2);g.fillStyle='#2B1220';g.fillText(l,x5+4,yy)});g.restore();
    show(tFil[0],k5);txt(tFil[0],'Filter: '+w+(calm||T%1<.5?'_':' '),'m');put(tFil[0],x5-8*D,r.y-(m?4:6),rtl?1:0);base.look=[mix(Math.sin(T*2.2)*17,-6,flt),-13];base.wave=0;if(soft(5)<.5)base.look=[lx*17,ly*11]}
  else show(tFil[0],0);

  /* 6 a dial of commits turning back, with echoes */
  if(k6>.01){pan(6);const cx=X(6,.52),cy=Y(6,.45),R=Math.min(RG[6].h*.49,RG[6].w*.47),n=12,st=calm?0:T*.55,ph=Math.floor(st)+sm(.25,.75,st%1),an=-ph*TAU/n;
    ln(m?10:20,'#0C5A58',k6);g.beginPath();g.arc(cx,cy,R*.9,0,TAU);g.stroke();
    ln(m?10:20,'#9CF0D9',k6);g.beginPath();g.arc(cx,cy,R*.9,-Math.PI/2,-Math.PI/2+TAU*(.12+.25*sm(.25,.75,st%1)*(1-sm(.75,1,st%1))));g.stroke();
    for(let q=0;q<n;q++){const A=an+q*TAU/n-Math.PI/2,px=cx+Math.cos(A)*R*.9,py=cy+Math.sin(A)*R*.9,up=Math.cos(A+Math.PI/2)>.93;g.globalAlpha=k6;g.fillStyle='#063B3C';g.beginPath();g.arc(px,py,m?11:22,0,TAU);g.fill();ringAt(px,py,(up?1.25:1)*(m?9:18),up?'#fff':q%4==0?'#FFD3B8':'#9CF0D9',k6,.3)}
    if(soft(6)>.9&&!calm)for(let q=3;q>0;q--)lil(x+q*(m?16:38)*D*(.6+.4*Math.sin(T*.8)),y,s,{...base,al:.13*(4-q)*k6,sat:.2,tint:[.6,1,.95]});
    show(tBack[0],k6);txt(tBack[0],['back to b81e0d2','back to last night','back to 9ac47f1'][Math.abs(Math.round(ph))%3]);put(tBack[0],cx,y+(m?4:16))}
  else show(tBack[0],0);

  /* 7 four square walls, strangers bounce off */
  if(k7>.01){pan(7);const cx=X(7,.52),cy=Y(7,.46),R=Math.min(RG[7].h*.5,RG[7].w*.47),C=['#F9B7C0','#DCC0F0','#C9BCF6','#9CF0D9'],nm=['fixed limits','database login','private network','gVisor sandbox'];
    for(let q=3;q>=0;q--){const h=R*(.55+q*.15)*(calm?1:cl((t-6.55-q*.05)/.2)),bw=m?4:7;g.save();g.translate(cx,cy);g.globalAlpha=k7;g.fillStyle=['#5E2371','#54206A','#4A1A5E','#421653'][q];g.fillRect(-h,-h,h*2,h*2);ln(bw,C[q],k7);g.lineJoin='miter';g.strokeRect(-h,-h,h*2,h*2);g.restore();
      show(tWall[q],m?0:k7*cl((t-6.8)/.1));txt(tWall[q],nm[q]);tWall[q].style.background=C[q];tWall[q].style.color='#2B1220';tWall[q].style.padding='5px 10px';put(tWall[q],cx+(q%2?1:-1)*h,cy-h-bw/2,q%2?1:0)}
    g.save();g.beginPath();g.rect(rtl?X(7,.99)-9:X(7,-.03),0,RG[7].w*1.02,RG[7].b+16);g.clip();for(let q=0;q<14;q++){const A=q*2.4+.3,u=calm?.5:(T*.5+q*.217)%1,d=R*(1+.0)*(1+.03)+Math.abs(u-.5)*2*R*.9,ux=Math.cos(A),uy=Math.sin(A),mxx=Math.max(Math.abs(ux),Math.abs(uy)),px=cx+ux/mxx*d,py=cy+uy/mxx*d,z=m?7:13;g.globalAlpha=k7*(1-Math.abs(u-.5)*1.7);g.fillStyle='#FF8A6B';g.save();g.translate(px,py);g.rotate(u*6+q);g.fillRect(-z/2,-z/2,z,z);g.restore();if(Math.abs(u-.5)<.06){ln(3,'#fff',k7*.9);g.beginPath();g.arc(px,py,z*1.4,0,TAU);g.stroke()}}g.restore()}
  else tWall.forEach(e=>show(e,0));

  /* 8 a doorway built of modules */
  if(k8>.01){pan(8);const r=RG[8],gapb=m?4:7,bw=m?r.w*.27:Math.min(212,r.w*.32),rows=m?4:5,bh=(r.h*(m?.92:.86))/(m?5:6)-gapb;
    MODS.forEach((e,k)=>{let cx,row;if(k<10){row=Math.floor(k/2);cx=k%2?.98:.02}else{row=5;cx=k%2?.755:.245}if(m){if(k<8){row=Math.floor(k/2)}else if(k<10){row=4;cx=k%2?.755:.245}else{show(e,0);return}}
      const p=calm?1:cl((t-7.55-k*.022)/.17),dr=p*p,bn=p>=1?0:0,X8=r.x+cx*r.w,xx=(rtl?W-X8:X8)+off(8),yy=r.b-(row+1)*(bh+gapb)-(1-dr)*H*1.1-bn;
      e.style.width=bw+'px';e.style.height=bh+'px';show(e,k8);const ax=cx<.1?0:cx>.9?1:.5;cutX(e,xx-bw*(rtl?1-ax:ax),bw);e.style.transform=`translate(${(xx-bw*(rtl?1-ax:ax)).toFixed(1)}px,${yy.toFixed(1)}px) rotate(${((1-dr)*(k%2?24:-24)).toFixed(1)}deg)`})}
  else MODS.forEach(e=>show(e,0));

  /* 9 on top of your own machine */
  if(k9>.01){pan(9);const r=RG[9],w=Math.min(r.w*.92,r.h*1.05),cx=X(9,.52),tp=Y(9,.36),h=r.b-tp,nU=3,uh=h/nU,rise=calm?0:(1-sm(8.5,8.85,t))*H*.5;
    for(let q=0;q<nU;q++){const yy=tp+q*uh+rise;g.globalAlpha=k9;g.fillStyle=['#FFD3B8','#F4BD9C','#E5A683'][q];g.fillRect(cx-w/2,yy+2,w,uh-4);for(let z=0;z<(m?5:7);z++){const lit=calm||Math.sin(T*(3+z*.7)+q*2+z)>-.2;ringAt(cx-w/2+uh*.5+z*uh*.62,yy+uh/2,uh*.2,lit?'#7A2E6B':'#C98B69',k9,.32)}g.globalAlpha=k9;g.fillStyle='#2B1220';for(let z=0;z<6;z++)g.fillRect(cx+w/2-uh*.4-z*uh*.16,yy+uh*.26,uh*.07,uh*.48)}
    const p=[X(9,.96),-10,X(9,.96),r.y+r.h*.3,X(9,.98),tp-h*.1,cx+w*.42*D,tp+rise];ln(m?8:14,'#7A4A3E',k9);cur_(p);for(let q=0;q<5;q++){const c=bz(p,(T*.4+q/5)%1);ringAt(c[0],c[1],m?6:11,'#9CF0D9',k9,.32)}
    show(tSrv[0],k9);txt(tSrv[0],'over SSH','m');put(tSrv[0],X(9,.93),r.y+r.h*.10,rtl?0:1)}
  else show(tSrv[0],0);

  g.restore();if(gl)gl.disable(gl.SCISSOR_TEST);
  /* Lilac */
  const slp=soft(4),o={...base};
  o.tilt+=Math.sin(f*Math.PI)*.16*D*Math.sign(goal-cur||1);o.br+=Math.sin(f*Math.PI)*.03;
  if(slp>.01){o.wave=mix(o.wave,-.17,slp);o.open=Math.max(.13,Math.min(o.open,1-slp));o.doze=slp;o.look=o.look.map(v=>v*(1-slp));o.tilt=mix(o.tilt,.10+Math.sin(T*1.2)*.012,slp);o.tint=[mix(1,.74,slp),mix(1,.70,slp),mix(1,.92,slp)]}
  if(!calm&&t>1.36&&t<2.45&&bp<1){o.mode=1;o.scan=scan;if(scan>540){o.open=1}}
  if(soft(3)>.6&&!ok3)o.wave=0;o.glow=soft(0)*.25+soft(7)*(.2+.2*Math.sin(T*4))+sm(N,N+.5,cur)*.8;
  const fly=Math.max(soft(6),soft(7));if(fly>0&&!calm)o.br+=0;const yy=y+(calm?0:Math.sin(T*1.6)*7*fly)-(k9>.01&&!calm&&t>8.5?-(1-sm(8.5,8.85,t))*0:0);
  if(fly<.5&&soft(5)<.5)lil(x,yy,s,{mode:2,sh:.42*(1-jump/(H*.2)),al:1});const cut=m&&yy>gy+6&&gl;if(cut){gl.enable(gl.SCISSOR_TEST);gl.scissor(0,(H-gy-2)*dpr,W*dpr,gy*dpr+2)}lil(x,yy,s,o);if(cut)gl.disable(gl.SCISSOR_TEST);still(x,yy,s);
  const ir=sm(N+.22,N+.75,cur);$('#iris').style.transform=`translate(${ox}px,${oy}px) scale(${ir*ir*Math.hypot(W,H)*2.1/100})`;
  g.globalAlpha=1;
}
requestAnimationFrame(frame);
}
