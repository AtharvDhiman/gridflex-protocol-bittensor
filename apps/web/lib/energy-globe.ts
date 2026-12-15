/** A projected field of energy fibres. Coordinates are in sphere radii × 250.
 * All artwork is procedural, independent of the recorded and live data feeds. */
export function createEnergyGlobe(canvas: HTMLCanvasElement) {
  const context=canvas.getContext("2d");
  if (!context) return;
  const ctx=context;
  const tau=2*Math.PI, radius=250;
  let seed=721;
  function random() {
    seed=(Math.imul(seed,1664525)+1013904223)>>>0;
    return seed/4294967296;
  }
  const sparks=Array.from({length:1100},()=>({
    angle:random()*tau, distance:radius+random()**1.6*280,
    size:.3+random()*1.25, light:random(), phase:tau*random()
  }));
  const glow=document.createElement("canvas");
  glow.width=glow.height=128;
  const brush=glow.getContext("2d")!;
  const light=brush.createRadialGradient(64,64,0,64,64,64);
  for(const [p,color] of [[0,"#fff9d7"],[.07,"#ffe8a3de"],[.18,"#ffbb5e75"],
    [.41,"#ff912f32"],[1,"#ef7f1500"]] as const)light.addColorStop(p,color);
  brush.fillStyle=light;
  brush.fillRect(0,0,128,128);

  function flare(x:number,y:number,size:number,ray=0) {
    ctx.drawImage(glow,x-size,y-size,size*2,size*2);
    if(ray)ctx.drawImage(glow,x-size*ray,y-size*.1,size*ray*2,size*.2);
  }
  function gradient(r:number,stops:[number,string][]) {
    const fill=ctx.createRadialGradient(0,0,0,0,0,r);
    for(const [p,color] of stops)fill.addColorStop(p,color);
    ctx.fillStyle=fill;
    ctx.beginPath();ctx.arc(0,0,r,0,tau);ctx.fill();
  }

  // The orbit passes behind the sphere, then comes back across its surface.
  function orbit(front:boolean,time:number,tilt:number) {
    ctx.save();
    ctx.rotate(tilt);
    const start=front?0:Math.PI;
    for(let i=0;i<12;i++){
      const a=360+5*i,b=63+3.6*i,angle=(i-5)*.012;
      ctx.beginPath();
      ctx.ellipse(0,0,a,b,angle,start,start+Math.PI);
      ctx.lineWidth=i===3?1.3:.7;
      ctx.strokeStyle=i===3?"#ffd587b3":i===6?"#ffdb8e91":"#f6ab513f";
      ctx.stroke();
      const phase=(time*(.19+.018*i)+i*2.4)%tau;
      if((phase<Math.PI)!==front)continue;
      ctx.save();
      ctx.rotate(angle);
      const x=a*Math.cos(phase),y=b*Math.sin(phase);
      const streak=ctx.createLinearGradient(a*Math.cos(phase-.48),b*Math.sin(phase-.48),x,y);
      streak.addColorStop(0,"#ff942000");
      streak.addColorStop(1,"#fff4b5");
      ctx.strokeStyle=streak;ctx.lineWidth=1.35;ctx.beginPath();
      ctx.ellipse(0,0,a,b,0,phase-.48,phase);ctx.stroke();
      flare(x,y,i%3===0?22:10);
      ctx.restore();
    }
    ctx.restore();
  }

  function surface(time:number,angle:number) {
    ctx.save();
    ctx.rotate(angle);
    const small=canvas.width<900;
    // Latitude rings are displaced by travelling waves before projection.
    // Pack many filaments along the crests and leave quieter space in between.
    const steps=small?86:136,rows=small?94:144;
    const phase=time*.12;
    const longs=Array.from({length:steps+1},(_,j)=>{
      const lng=(j/steps-.5)*Math.PI;
      return {x:Math.sin(lng),z:Math.cos(lng),
        wave:Math.sin(3*lng+phase)*.15+Math.cos(5*lng-phase*1.4)*.055,
        swell:Math.sin(2*lng-phase*2)*.1,shimmer:Math.cos(6*lng+phase*3)};
    });
    ctx.fillStyle="#ffd583";
    for(let i=0;i<rows;i++){
      const lat=Math.PI*((i+.5)/rows-.5);
      const weight=Math.cos(lat);
      const offset=Math.sin(lat*9-phase)*.07;
      const crest=Math.pow(.5+.5*Math.cos(9*lat+.6-phase),3);
      const bend=Math.cos(lat*3+phase*.7);
      const bright=.25+.75*crest;
      ctx.beginPath();
      for(let j=0;j<=steps;j++){
        const {x,z,wave,swell,shimmer}=longs[j];
        const a=lat+(offset+wave*bend+swell)*weight;
        const lift=1+.013*shimmer*weight+.012*Math.sin(lat*11+z*6);
        const px=radius*lift*Math.cos(a)*x,py=radius*lift*Math.sin(a);
        ctx.lineTo(px,py);
        if(j%2===0&&i%2===0){
          const size=1.1+bright*.95+shimmer*.44;
          ctx.globalAlpha=Math.min(1,(.35+bright*.52)*(1.15-z*.37)+shimmer*.16);
          ctx.fillRect(px-size/2,py-size/2,size,size);
        }
      }
      ctx.globalAlpha=1;
      ctx.lineWidth=.65+crest*.42;
      ctx.strokeStyle="rgba(255,178,77,"+(.095+crest*.33)+")";
      ctx.stroke();
    }
    // Continuous luminous current bands, including tiny moving glints.
    for(let k=0;k<4;k++){
      const count=small?12:21;
      const path=Array.from({length:steps+1},(_,j)=>{
        const u=(j/steps-.5)*Math.PI;
        const a=(k-1.5)*.58+.29*Math.sin(3*u+1.72*k+phase)
          +.12*Math.cos(5*u+phase*1.8)+.15*Math.sin(u*2-2*phase+k);
        return {a,x:Math.sin(u),width:.04+.075*(1+Math.sin(4*u+k+phase*2))};
      });
      for(let i=0;i<count;i++){
        const f=i/(count-1)-.5;
        const intensity=1-Math.abs(f*2);
        const r=radius*(1.02+.044*f);
        const particle=Math.floor(steps*((time*.06+i*.381+k*.07)%1));
        ctx.beginPath();
        for(let j=0;j<=steps;j++){
          const p=path[j],a=p.a+f*p.width;
          const x=r*p.x*Math.cos(a),y=r*Math.sin(a);
          ctx.lineTo(x,y);
          if(j===particle)flare(x,y,i%6===0?12:4);
        }
        ctx.lineWidth=.6+intensity*.28;
        ctx.strokeStyle="rgba(255,185,78,"+(.07+intensity*.37)+")";
        ctx.stroke();
      }
    }
    ctx.restore();
  }

  let dirty=true,scale=1;
  const observer=new ResizeObserver(()=>{dirty=true;});
  observer.observe(canvas);
  return {
    get resized(){return dirty;},
    destroy(){observer.disconnect();},
    paint(time:number,pointerX:number,pointerY:number) {
      if(dirty){
        const width=Math.round(canvas.clientWidth*Math.min(devicePixelRatio,2));
        if(!width)return;
        canvas.width=Math.min(1800,width);
        canvas.height=Math.round(canvas.width*.8);
        scale=canvas.width/1000;
        dirty=false;
      }
      ctx.setTransform(scale,0,0,scale,canvas.width/2,canvas.height/2);
      ctx.clearRect(-501,-401,1002,802);
      ctx.globalCompositeOperation="source-over";
      gradient(400,[[0,"#ffaf3633"],[.62,"#ffb44c52"],[.67,"#ffae3833"],[.85,"#fc87130d"],[1,"#fe970000"]]);
      ctx.globalCompositeOperation="lighter";
      ctx.fillStyle="#ffce77";
      for(const {angle,distance,size,light,phase} of sparks){
        const a=angle+time*.009*light;
        const x=distance*Math.cos(a),y=distance*Math.sin(a);
        ctx.globalAlpha=light*(.67+.31*Math.cos(time+phase))*Math.min(1,(400-Math.max(Math.abs(y),Math.abs(x)*.8))/110);
        ctx.fillRect(x,y,size,size);
        if(light>.977)flare(x,y,size*6);
      }
      ctx.globalAlpha=1;
      const tilt=-.43+pointerY*.09+Math.cos(time*.15)*.026;
      orbit(false,time,tilt);
      ctx.globalCompositeOperation="source-over";
      gradient(250,[[0,"#0d0e0e"],[.64,"#1b150c"],[.87,"#37230e"],[.97,"#774517"],[1,"#d58934"]]);
      ctx.globalCompositeOperation="lighter";
      surface(time+pointerX*1.5,-.35+pointerY*.06);
      for(const a of [-1.95,-.5,.94,2.5]){
        const b=a+.085*Math.sin(time*.3+a*5);
        flare(Math.cos(b)*250,Math.sin(b)*250,38+10*Math.cos(a+time*.6),1.75);
      }
      orbit(true,time,tilt);
    },
  };
}
