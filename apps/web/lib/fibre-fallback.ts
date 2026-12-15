import {fade,track} from "./story";

// Keep each fibre's random traits stable during scroll without recalculating
// the same trigonometric seed for every point in every frame.
const seeds=Array.from({length:512},(_,i)=>{
  const n=Math.sin(i*123.782+38)*43758.425;
  return n-Math.floor(n);
});
const random=(i:number)=>seeds[i];

export function createFibreFallback(canvas:HTMLCanvasElement){
  const context=canvas.getContext("2d",{alpha:true});
  if(!context)return ()=>{};
  const ctx=context;
  let lastStory=-1;
  return (t:number,seconds:number,reduced:boolean)=>{
    const cw=canvas.clientWidth,ch=canvas.clientHeight;
    if(!cw||!ch)return;
    const ratio=Math.min(1,Math.sqrt(440000/(cw*ch)));
    const w=Math.round(cw*ratio),h=Math.round(ch*ratio);
    if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;}
    else if(lastStory===t&&t>=13.7)return;
    lastStory=t;
    ctx.clearRect(0,0,w,h);
    ctx.globalCompositeOperation="lighter";
    const mobile=cw<=820||cw<ch,clock=reduced?2.2:seconds;
    const growth=reduced?1:track(clock,[[.2,0],[.4,.26],[.6,.43],[1,.72],[1.5,.9],[2.1,1]]);
    const horizon=Math.min(w,h),movement=fade(t,7,9.6);
    function fan(count:number,x:number,y:number,opacity:number,reveal:number,spread:number,droop:number,wall:number){
      if(opacity<.002||reveal<.002)return;
      const gradient=ctx.createLinearGradient(x-w*.68,y,x,y);
      gradient.addColorStop(0,"rgba(165,110,54,0)");
      gradient.addColorStop(.28,"rgba(165,110,54,.22)");
      gradient.addColorStop(.61,"rgba(231,189,100,.59)");
      gradient.addColorStop(.93,"rgba(247,230,196,.68)");
      gradient.addColorStop(1,"rgba(255,249,217,.14)");
      ctx.strokeStyle=gradient;
      for(let i=0;i<count;i++){
        const r=random(i+4),k=random(i+17),flow=clock*(.65+k),layer=i%7;
        const angle=(r-.5)*spread+(layer-3)*spread*.042;
        const len=w*(.29+k*.49)*reveal*(mobile?1.5:1);
        const long=Math.max(20,len);
        const endX=x-long*(.95-r*.18),endY=y+Math.sin(angle)*long*.74+droop*long*.13;
        const wave=Math.sin(flow+i*.34)*h*.022;
        ctx.lineWidth=.32+k*.78;ctx.globalAlpha=opacity*(.33+.67*random(i+71));
        ctx.beginPath();ctx.moveTo(x,y+(k-.5)*h*.012);
        ctx.bezierCurveTo(x-long*.28,y+wave,x-long*.53,endY*.57+y*.43-wave*1.5,endX,endY+wave);
        ctx.stroke();
        if(endX<wall&&random(i+9)>.66){
          const ratio=Math.min(1,(x-wall)/Math.max(1,x-endX));
          const lineY=y+(endY-y)*ratio**1.5+wave;
          const beadX=wall+(k-.5)*w*.034;
          const size=1.1+random(i+7)**3*4;
          ctx.globalAlpha=opacity*.56;ctx.fillStyle="#e7bb73";
          ctx.beginPath();ctx.arc(beadX,lineY,size*.5,0,Math.PI*2);ctx.fill();
        }
      }
    }
    const dolly=fade(t,3.2,4.65)*(1-fade(t,7,9));
    fan(mobile?96:120,w*(1.015+.26*dolly),h*((mobile?.34:.55)+dolly*.25),.48*(1-fade(t,7.2,11.4)),
      growth,2.1-.95*fade(t,7,8.5),.10,w*(.47+.06*fade(t,3.5,4.6)));
    const beamY=w<h?.31:.53;
    const beam=fade(t,4.15,4.63)*(1-fade(t,6.3,7.5));
    if(beam>.001){
      const gradient=ctx.createLinearGradient(w*.60,0,w,0);
      gradient.addColorStop(0,"#ffedc8");
      gradient.addColorStop(1,"#f5ad4766");
      ctx.fillStyle=gradient;
      ctx.globalAlpha=beam*.82;ctx.fillRect(w*.6,h*beamY-.6,w*.4,1.2);
      ctx.globalAlpha=beam*.08;ctx.fillRect(w*.6,h*beamY-2,w*.4,4);
      const x=w*.60,y=h*beamY,spread=w*.15;
      const glow=ctx.createRadialGradient(x,y,0,x,y,spread);
      glow.addColorStop(0,"#fcdca3a8");
      glow.addColorStop(.25,"#fdba5748");
      glow.addColorStop(1,"#ee923200");
      ctx.fillStyle=glow;
      ctx.globalAlpha=beam;
      ctx.fillRect(x-spread,y-spread,spread*2,spread*2);
    }
    fan(mobile?138:166,w*(.605+.47*movement),h*(beamY-(beamY-.19)*movement),.44*(1-fade(t,10.1,12)),
      fade(t,4.6,5.9),1.4+.9*movement,1.75*(1-movement),w*(.40+.24*fade(t,8.5,11.5)));
    fan(85,w*(.53+.12*fade(t,9.1,10.5)),h*(mobile?.35:.49),.51*fade(t,9,9.6)*(1-fade(t,12.2,13.5)),
      fade(t,9,10.4),.6,.05,0);
    const twist=fade(t,12.25,13.9)*(1-fade(t,16,16.88));
    const fly=fade(t,16,16.7)*(1-fade(t,18.2,18.6));
    const iris=fade(t,18.55,20.2);
    if(twist>.001||fly>.001||iris>.001){
      const centerX=w*.5,centerY=h*.5;
      const roll=track(t,[[12.4,-.5],[13.4,-1.8],[14.5,-Math.PI]]);
      const scale=horizon*(w<h?.38:.29)*(1-.89*fade(t,15.7,16.4));
      const span=horizon*(w<h?.57:.36);
      const p=fade(t,16,18.55);
      const r=horizon*(.08+.32*iris),inner=r*.26;
      const opacity=iris*.15*(1-.64*fade(t,20.8,22.6));
      const strands=twist>.001||iris>.001?(mobile?168:230):80;
      for(let i=0;i<strands;i++){
        const theta=random(i+3)*Math.PI*2;
        ctx.lineWidth=.30+random(i+7)*.65;
        ctx.strokeStyle=i%5?"#e1a753":"#f7e6c4";
        if(twist>.001){
          ctx.save();ctx.translate(centerX,centerY);ctx.rotate(roll);
          ctx.globalAlpha=.16*twist;ctx.beginPath();ctx.moveTo(-span,Math.cos(theta)*scale);
          ctx.lineTo(span,Math.cos(theta+2.72)*scale);ctx.stroke();ctx.restore();
        }
        if(fly>.001&&i<80){
          const offset=Math.sin(theta)*h*.021;
          ctx.globalAlpha=fly*(.025+.14*Math.abs(Math.cos(theta)));
          ctx.beginPath();ctx.moveTo(-w*.1,h*(.75+p*.36)+offset);
          ctx.bezierCurveTo(w*(.22-p*.24),h*.85+offset,w*(.54-p*.13),-h*.10+offset,w*(.55-p*.20),h*.20+offset);
          ctx.bezierCurveTo(w*(.63-p*.18),h*.59+offset,w*.68,-h*.06+offset,w*1.04,h*.62+offset);ctx.stroke();
        }
        if(iris>.001){
          const radius=.75+random(i+11)*.25,dx=Math.cos(theta)*radius,dy=Math.sin(theta)*radius*.68;
          ctx.globalAlpha=opacity;ctx.beginPath();
          ctx.moveTo(centerX+inner*dx,h*.40+inner*dy);ctx.lineTo(centerX+r*dx,h*.40+r*dy);ctx.stroke();
        }
      }
    }
    const haze=fade(clock,.9,1.8)*(1-fade(t,3.35,4.6));
    if(haze>.001)for(let i=0;i<26;i++){
      const x=w*(.48+random(i+45)*.60)-w*.008*Math.sin(clock*.15+i);
      const y=h*(.12+random(i+53)*.76)+Math.sin(clock*.40+i)*h*.01;
      const r=6+random(i+56)**3*h*.105;
      const glow=ctx.createRadialGradient(x,y,0,x,y,r);
      glow.addColorStop(0,"rgba(247,190,103,.12)");glow.addColorStop(1,"rgba(231,158,68,0)");
      ctx.globalAlpha=haze*.72;ctx.fillStyle=glow;ctx.fillRect(x-r,y-r,r*2,r*2);
    }
    ctx.globalAlpha=1;
    ctx.globalCompositeOperation="source-over";
  };
}
