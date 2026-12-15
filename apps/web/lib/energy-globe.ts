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


  // The halo and projected latitude field are reusable textures. Rasterize
  // once per resolution, not thousands of point and stroke calls per frame.
  const sky=document.createElement("canvas");
  const shell=document.createElement("canvas");
  shell.width=0;
  const skyCtx=sky.getContext("2d")!;
  const shellCtx=shell.getContext("2d")!;
  function gradient(target:CanvasRenderingContext2D,r:number,stops:[number,string][]) {
    const fill=target.createRadialGradient(0,0,0,0,0,r);
    for(const [p,color] of stops)fill.addColorStop(p,color);
    target.fillStyle=fill;
    target.beginPath();target.arc(0,0,r,0,tau);target.fill();
  }
  function cacheSky(){
    sky.width=canvas.width;
    sky.height=canvas.height;
    skyCtx.setTransform(scale,0,0,scale,sky.width/2,sky.height/2);
    gradient(skyCtx,400,[[0,"#ffaf3633"],[.62,"#ffb44c52"],[.67,"#ffae3833"],[.85,"#fc87130d"],[1,"#fe970000"]]);
    skyCtx.globalCompositeOperation="lighter";
    skyCtx.fillStyle="#ffce77";
    for(const {angle,distance,size,light,phase} of sparks){
      const x=distance*Math.cos(angle),y=distance*Math.sin(angle);
      const edge=Math.max(0,Math.min(1,(400-Math.max(Math.abs(y),Math.abs(x)*.8))/110));
      skyCtx.globalAlpha=light*(.67+.31*Math.cos(phase))*edge;
      skyCtx.fillRect(x,y,size,size);
    }
  }
  function cacheShell(){
    // A little oversampling keeps the fine curves from shimmering as they turn.
    const pixels=Math.ceil(520*Math.max(1.25,scale*1.25));
    shell.width=shell.height=pixels;
    shellCtx.setTransform(pixels/520,0,0,pixels/520,pixels/2,pixels/2);
    gradient(shellCtx,radius,[[0,"#0d0e0e"],[.64,"#1b150c"],[.87,"#37230e"],[.97,"#774517"],[1,"#d58934"]]);
    shellCtx.globalCompositeOperation="lighter";
    const rows=canvas.width<800?96:144;
    const steps=rows;
    const longs=Array.from({length:steps+1},(_,j)=>{
      const lng=(j/steps-.5)*Math.PI;
      return {x:Math.sin(lng),z:Math.cos(lng),
        wave:Math.sin(3*lng)*.15+Math.cos(5*lng)*.055,
        swell:Math.sin(2*lng)*.1,shimmer:Math.cos(6*lng)};
    });
    shellCtx.fillStyle="#ffd583";
    for(let i=0;i<rows;i++){
      const lat=Math.PI*((i+.5)/rows-.5);
      const weight=Math.cos(lat);
      const offset=Math.sin(lat*9)*.07;
      const crest=Math.pow(.5+.5*Math.cos(9*lat+.6),3);
      const bend=Math.cos(lat*3);
      const bright=.25+.75*crest;
      shellCtx.beginPath();
      for(let j=0;j<=steps;j++){
        const {x,z,wave,swell,shimmer}=longs[j];
        const a=lat+(offset+wave*bend+swell)*weight;
        const lift=1+.013*shimmer*weight+.012*Math.sin(lat*11+z*6);
        const px=radius*lift*Math.cos(a)*x,py=radius*lift*Math.sin(a);
        shellCtx.lineTo(px,py);
        if(j%2===0&&i%2===0){
          const size=1.1+bright*.95+shimmer*.44;
          shellCtx.globalAlpha=Math.min(1,(.35+bright*.52)*(1.15-z*.37)+shimmer*.16);
          shellCtx.fillRect(px-size/2,py-size/2,size,size);
        }
      }
      shellCtx.globalAlpha=1;
      shellCtx.lineWidth=.65+crest*.42;
      shellCtx.strokeStyle="rgba(255,178,77,"+(.095+crest*.33)+")";
      shellCtx.stroke();
    }
  }
  function flare(x:number,y:number,size:number,ray=0) {
    ctx.drawImage(glow,x-size,y-size,size*2,size*2);
    if(ray)ctx.drawImage(glow,x-size*ray,y-size*.1,size*ray*2,size*.2);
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


  // Sample a shared spine for each luminous band. Glints interpolate between
  // adjacent projected positions, so their speed is independent of mesh density.
  const steps=96;
  const longitude=Float32Array.from({length:steps+1},(_,j)=>Math.sin((j/steps-.5)*Math.PI));
  const angles=new Float32Array(steps+1), widths=new Float32Array(steps+1);
  const xs=new Float32Array(steps+1), ys=new Float32Array(steps+1);
  function bandSet(count:number){
    return Array.from({length:count},(_,i)=>{
      const f=i/(count-1)-.5;
      const intensity=1-Math.abs(f*2);
      return {f,r:radius*(1.02+.044*f),weight:(.7+intensity*.32)*12/count,
        stroke:"rgba(255,185,78,"+(.085+intensity*.51)+")"};
    });
  }
  let bands=bandSet(12);
  function currents(time:number){
    const phase=time*.12;
    for(let k=0;k<4;k++){
      const stride=compact?2:1;
      for(let j=0;j<=steps;j+=stride){
        const u=(j/steps-.5)*Math.PI;
        angles[j]=(k-1.5)*.58+.29*Math.sin(3*u+1.72*k+phase)
          +.12*Math.cos(5*u+phase*1.8)+.15*Math.sin(u*2-2*phase+k);
        widths[j]=.04+.075*(1+Math.sin(4*u+k+phase*2));
      }
      for(let i=0;i<bands.length;i++){
        const {f,r,weight,stroke}=bands[i];
        ctx.beginPath();
        for(let j=0;j<=steps;j+=stride){
          const a=angles[j]+f*widths[j];
          xs[j]=r*longitude[j]*Math.cos(a);
          ys[j]=r*Math.sin(a);
          ctx.lineTo(xs[j],ys[j]);
        }
        ctx.lineWidth=weight;ctx.strokeStyle=stroke;ctx.stroke();
        const u=(time*.06+i*.381+k*.07)%1;
        const j=Math.floor(u*steps/stride)*stride,mix=(u*steps-j)/stride;
        ctx.globalAlpha=Math.min(1,u*16,(1-u)*16);
        flare(xs[j]+(xs[j+stride]-xs[j])*mix,ys[j]+(ys[j+stride]-ys[j])*mix,i%4===0?13:5);
        ctx.globalAlpha=1;
      }
    }
  }

  let dirty=true,scale=1,compact=false,slowFrames=0,previous=0;
  const observer=new ResizeObserver(()=>{dirty=true;});
  observer.observe(canvas);
  const glints=sparks.filter(s=>s.light>.977&&s.distance<380);
  return {
    destroy(){observer.disconnect();},
    paint(time:number,pointerX:number,pointerY:number) {
      // One slow startup frame or a pause shouldn't lower image quality. On
      // sustained misses, favor smooth motion. Keep the tier stable for this visit.
      const delta=time-previous;
      previous=time;
      if(!compact&&delta>0){
        slowFrames=Math.max(0,slowFrames+(delta>.026?1:-2));
        if(slowFrames>=12){
          compact=true;
          bands=bandSet(6);
          dirty=true;
        }
      }
      if(dirty){
        const width=compact?Math.min(720,canvas.clientWidth)
          :Math.min(1440,Math.round(canvas.clientWidth*Math.min(devicePixelRatio,2)));
        if(!width)return;
        if(sky.width!==width||canvas.width!==width){
          canvas.width=width;
          canvas.height=Math.round(width*.8);
          scale=width/1000;
          cacheSky();
          // Reuse the detailed shell on downgrade to avoid stalling the slow
          // device with a second pass over thousands of latitude samples.
          if(!compact||!shell.width)cacheShell();
        }
        dirty=false;
      }
      ctx.setTransform(scale,0,0,scale,canvas.width/2,canvas.height/2);
      ctx.clearRect(-501,-401,1002,802);
      ctx.globalCompositeOperation="source-over";
      ctx.drawImage(sky,-500,-400,1000,800);
      ctx.globalCompositeOperation="lighter";
      for(const {angle,distance,size,phase} of glints){
        const a=angle+time*.009;
        ctx.globalAlpha=.55+.4*Math.cos(time+phase);
        flare(distance*Math.cos(a),distance*Math.sin(a),size*6);
      }
      ctx.globalAlpha=1;
      // Rotate around the canvas origin. The scale and links stay anchored.
      const turn=pointerX*1.8;
      const tilt=pointerY*.44;
      const orbitAngle=-.43+tilt+Math.cos(time*.15)*.026;
      orbit(false,time,orbitAngle);
      ctx.save();
      ctx.rotate(-.35+turn+tilt);
      ctx.globalCompositeOperation="source-over";
      ctx.save();
      ctx.rotate(time*.029);
      ctx.drawImage(shell,-260,-260,520,520);
      ctx.restore();
      ctx.globalCompositeOperation="lighter";
      currents(time);
      ctx.restore();
      for(const a of [-1.95,-.5,.94,2.5]){
        const b=a+.085*Math.sin(time*.3+a*5);
        flare(Math.cos(b)*250,Math.sin(b)*250,38+10*Math.cos(a+time*.6),1.75);
      }
      orbit(true,time,orbitAngle);
    },
  };
}
