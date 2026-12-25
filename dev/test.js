/* Checks for localhost:8774/#debug. look(): is he drawn exactly like the original? sim(): can a simple bot beat each night? */
window.look=async()=>{const im=new Image;im.src='dev/original.svg';await im.decode();
 const mk=()=>{const c=document.createElement('canvas');c.width=c.height=400;return c.getContext('2d')},a=mk(),b=mk();
 a.drawImage(im,0,0);b.scale(4,4);b.translate(60,95);__h.panda(b);
 const x=a.getImageData(0,0,400,400).data,y=b.getImageData(0,0,400,400).data;let bad=0,ink=0;
 for(let i=0;i<x.length;i+=4){if(x[i+3])ink++;if([0,1,2,3].reduce((s,k)=>s+Math.abs(x[i+k]-y[i+k]),0)>60)bad++}return{drawn:ink,different:bad}};
window.sim=(n,o={})=>{const H=__h;H.state='sim';const G=H.G=H.night(n),p=G.p,I=H.I,D=1/60,r=o.r||380,stop=()=>{I.l=I.r=I.u=I.d=0};let goal=0,spot=0;
 const as=f=>{H.state='play';const v=f();H.state='sim';return v};
 const go=(x,f)=>{stop();if(p.climb){I[goal>p.climb.f?'u':'d']=1;return}
  if(p.f!==f){const up=f>p.f,l=G.lad.filter(l=>l.f===(up?p.f:p.f-1)).sort((a,b)=>Math.abs(a.x-p.x)-Math.abs(b.x-p.x))[0];
   if(Math.abs(l.x-p.x)<12){I[up?'u':'d']=1;goal=up?l.f+1:l.f}else I[l.x>p.x?'r':'l']=1}
  else if(Math.abs(x-p.x)>8)I[x>p.x?'r':'l']=1};
 while(!G.end){
  const th=G.guards.map(q=>({q,d:Math.abs(q.x-p.x),near:Math.abs(q.y-p.y)<90})).filter(t=>t.near).sort((a,b)=>a.d-b.d)[0];
  const facing=th&&(Math.sign(p.x-th.q.x)===th.q.dir||th.q.st==='chase');if(G.guards.some(q=>q.st==='chase'))spot++;
  if(o.reckless||p.grab||!th&&!p.hid){}
  else if(p.hid){stop();if(!th||th.d>430||(!facing&&th.d>200))as(H.act);H.step(D);continue}
  else if(facing&&th.d<r&&!p.climb){const h=G.hide.filter(h=>h.f===p.f&&(Math.sign(h.x-p.x)!==Math.sign(th.q.x-p.x)||Math.abs(h.x-p.x)<60)).sort((a,b)=>Math.abs(a.x-p.x)-Math.abs(b.x-p.x))[0];
   const w=as(H.what);if(w&&w[0]==='Hide'){stop();as(H.act)}else if(h)go(h.x,h.f);else go(p.x+(p.x>th.q.x?200:-200),p.f);H.step(D);continue}
  const cost=s=>Math.abs(s.x-p.x)+Math.abs(s.f-p.f)*500,s=G.pts>=G.need?null:G.snacks.slice().sort((a,b)=>cost(a)-cost(b))[0];
  if(s){if(!p.grab&&!p.climb&&s.f===p.f&&Math.abs(s.x-p.x)<15){stop();as(H.act)}else go(s.x,s.f)}
  else{go(H.EXIT,0);const w=as(H.what);if(w&&w[0]==='Leave')as(H.act)}
  H.step(D)}
 stop();return{end:G.end,left:Math.round(G.time),spot}};
window.table=(o,k=50)=>[1,2,3,4,5,7,9].map(n=>{const c={night:n,win:0,caught:0,dawn:0};let l=0;for(let i=0;i<k;i++){const r=sim(n,o);c[r.end]++;if(r.end==='win')l+=r.left}c.secondsLeft=Math.round(l/(c.win||1));return JSON.stringify(c)}).join('\n');
