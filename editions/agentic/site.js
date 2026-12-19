// Isometric site key. Paths illustrate connections, never measured flow.
(() => {
  const canvas=document.querySelector('#city'), ctx=canvas.getContext('2d');
  const ink='#8a6a3e', gold='#ebbd76', mint='#87d7b5';
  const at=(x,y,z=0)=>[(x-y)*.865,(x+y)*.46-z];
  function path(points,fill,stroke,width=1,close=true){
    ctx.beginPath();
    points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));
    if(close)ctx.closePath();
    if(fill){ctx.fillStyle=fill;ctx.fill()}
    if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=width;ctx.stroke()}
  }
  const line=(a,b,c,w)=>path([a,b],null,c,w,false);
  function block(x,y,w,d,h,z=0,top='#52432f',edge=ink){
    const pt=(a,b,k)=>at(x+a,y+b,z+k);
    path([pt(0,d,0),pt(w,d,0),pt(w,d,h),pt(0,d,h)],'#332e26',edge);
    path([pt(w,d,0),pt(w,0,0),pt(w,0,h),pt(w,d,h)],'#252420',edge);
    path([pt(0,0,h),pt(w,0,h),pt(w,d,h),pt(0,d,h)],top,edge);
  }
  function building(x,y,w,d,h,roof=true){
    block(x,y,w,d,h,1,'#60513b','#bf965c');
    for(let z=h-5;z>=6;z-=9){
      for(let i=4;i<w-2;i+=7)line(at(x+i,y+d,z),at(x+i+3.5,y+d,z),((i+z)%3)?'#c6995e':'#665638',3);
      for(let i=4;i<d-2;i+=7)line(at(x+w,y+i,z),at(x+w,y+i+3.5,z),((i+z)%4)?'#876538':'#ffd480',3);
    }
    block(x+3,y+3,w-6,d-6,2,1+h,'#413b2e','#9b8154');
    if(roof)solar(x+6,y+6,w-12,d-12,h+4);
  }
  function solar(x,y,w,d,z=2){
    block(x,y,w,d,1,z,'#1c3837','#8bb3a2');
    for(let i=1;i<5;i++)line(at(x+i*w/5,y,z+1),at(x+i*w/5,y+d,z+1),'#628477',.8);
    for(let i=1;i<3;i++)line(at(x,y+i*d/3,z+1),at(x+w,y+i*d/3,z+1),'#7c988b',.8);
  }
  function tree(x,y,h){
    line(at(x,y),at(x,y,h),'#b19767',1.6);
    for(let i=0;i<2;i++){
      let z=5+i*5,r=h*.31-i;
      path([at(x-r,y,z),at(x,y-r,z),at(x+r,y,z),at(x,y+r,z)],'#293e33','#7d9f78',.9);
      path([at(x-r,y,z),at(x,y+r,z),at(x,y,h+i*4)],'#3a503f','#7d9f78',.9);
      path([at(x,y+r,z),at(x+r,y,z),at(x,y,h+i*4)],'#273c32','#7d9f78',.9);
    }
  }
  function draw(){
    const w=canvas.clientWidth,h=canvas.clientHeight,ratio=Math.min(devicePixelRatio,2);
    if(!w||!h)return;
    canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio);
    const small=w<490;
    let k=Math.min(w*(small?.78:.53)/355,h*(small?.71:.95)/294);
    ctx.setTransform(ratio*k,0,0,ratio*k,w*(small?.54:.74)*ratio,h*(small?.43:.59)*ratio);
    for(let i=-520;i<=520;i+=25){
      line(at(i,-600),at(i,600),'#b6a7791c',.85);line(at(-600,i),at(600,i),'#b6a7791c',.85);
    }
    block(-98,-98,196,196,7,-8,'#24241f','#765838');
    for(let i=-80;i<=80;i+=20){
      line(at(i,-97),at(i,97),'#51473266',.8);line(at(-97,i),at(97,i),'#51473266',.8);
    }
    const site=canvas.dataset.site, running=canvas.dataset.running!=='no';
    const tone=running?gold:'#716550';
    const glow=(x,y,color)=>{
      const [u,v]=at(x,y);ctx.beginPath();ctx.arc(u,v,3.2,0,Math.PI*2);ctx.fillStyle=color;ctx.fill();
    };
    for(const pts of [[[-175,4],[97,4],[145,4]],[[4,-108],[4,130]],[[-54,-26],[-54,4]],[[58,4],[58,95]],[[-60,50],[4,50]]]){
      let pp=pts.map(p=>at(...p));
      path(pp,null,'#8f6b3444',7,false);path(pp,null,tone,1.4,false);
      pts.forEach(p=>glow(p[0],p[1],tone));
    }
    tree(-87,-70,26);tree(-87,-51,20);
    if(site==='industrial'){
      building(-77,-77,65,62,32);block(-70,-67,10,10,76,35);block(-50,-67,10,10,52,35);
    }else{
      building(-76,-78,47,55,site==='commercial'?119:82,false);
      block(-65,-66,15,18,6,site==='commercial'?122:85,'#72654d',gold);
      building(-36,-54,28,40,site==='commercial'?86:44);
    }
    building(17,-78,55,64,site==='industrial'?42:61);
    for(let i=0;i<3;i++)tree(85,-58+i*18,19+i*3);
    building(-81,17,57,37,27);
    for(let i=0;i<4;i++)tree(-78+i*17,78,24-i*2);
    for(let i=0;i<3;i++){
      block(19,22+i*18,27,12,15,0,'#494839','#b9a175');
      line(at(46,24+i*18,11),at(46,30+i*18,11),running?mint:'#9e8561',2.5);
    }
    solar(62,18,26,41);solar(39,69,49,18);
    glow(4,4,running?mint:ink);
  }
  new ResizeObserver(draw).observe(canvas);
  window.addEventListener('gridflex:result',({detail:r})=>{
    canvas.dataset.site=r.site;canvas.dataset.running=r.selected?'yes':'no';draw();
  });
  draw();
})();
