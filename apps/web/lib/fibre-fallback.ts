import {fade,track} from "./story";

const random=(i:number)=>{const n=Math.sin(i*123.782+38)*43758.425;return n-Math.floor(n);};

export function createFibreFallback(canvas:HTMLCanvasElement){
  const context=canvas.getContext("2d",{alpha:true});
  if(!context)return ()=>{};
  const ctx=context;
  return (t:number,seconds:number,reduced:boolean)=>{
    const w=canvas.clientWidth,h=canvas.clientHeight;
    if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;}
    ctx.clearRect(0,0,w,h);
    ctx.globalCompositeOperation="lighter";
    const mobile=w<=820,clock=reduced?2.2:seconds;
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
    fan(mobile?178:280,w*1.015,h*((mobile?.34:.55)+fade(t,3.2,4.65)*.21),.74*(1-fade(t,7.2,11.4)),
      growth,2.1-.95*fade(t,7,8.5),.10,w*(.47+.06*fade(t,3.5,4.6)));
    const beamY=w<h?.31:.49;
    fan(mobile?214:400,w*(.60+.44*movement),h*(beamY-(beamY-.17)*movement),.67*(1-fade(t,10.2,12.1)),
      fade(t,4.6,5.9),1.4+.9*movement,1.75*(1-movement),w*(.40+.24*fade(t,8.5,11.5)));
    fan(205,w*(.53+.12*fade(t,9.1,10.5)),h*.48,.53*fade(t,9,9.6)*(1-fade(t,12.2,13.5)),
      fade(t,9,10.4),.6,.05,0);
    const twist=fade(t,12.25,13.9)*(1-fade(t,16,16.88));
    const fly=fade(t,16,16.7)*(1-fade(t,18.2,18.6));
    const iris=fade(t,18.55,20.2);
    if(twist>.001||fly>.001||iris>.001){
      const centerX=w*.5,centerY=h*.44;
      for(let i=0;i<(mobile?250:470);i++){
        const theta=random(i+3)*Math.PI*2, radius=.75+random(i+11)*.25;
        ctx.lineWidth=.30+random(i+7)*.65;
        ctx.strokeStyle=i%5?"#e1a753":"#f7e6c4";
        if(twist>.001){
          const roll=track(t,[[12.4,-.5],[13.4,-1.8],[14.5,-Math.PI]]);
          const scale=horizon*.19*(1-.89*fade(t,15.7,16.4));
          ctx.save();ctx.translate(centerX,centerY);ctx.rotate(roll);
          ctx.globalAlpha=.13*twist;ctx.beginPath();ctx.moveTo(-horizon*.28,Math.cos(theta)*scale);
          ctx.lineTo(horizon*.28,Math.cos(theta+2.72)*scale);ctx.stroke();ctx.restore();
        }
        if(fly>.001){
          const p=fade(t,16,18.55),offset=Math.sin(theta)*h*.021;
          ctx.globalAlpha=fly*(.025+.14*Math.abs(Math.cos(theta)));
          ctx.beginPath();ctx.moveTo(-w*.1,h*(.75+p*.36)+offset);
          ctx.bezierCurveTo(w*(.22-p*.24),h*.85+offset,w*(.54-p*.13),-h*.10+offset,w*(.55-p*.20),h*.20+offset);
          ctx.bezierCurveTo(w*(.63-p*.18),h*.59+offset,w*.68,-h*.06+offset,w*1.04,h*.62+offset);ctx.stroke();
        }
        if(iris>.001){
          const dx=Math.cos(theta)*radius,dy=Math.sin(theta)*radius*.68;
          const r=horizon*(.08+.32*iris),inner=r*.26;
          ctx.globalAlpha=iris*.15*(1-.64*fade(t,20.8,22.6));ctx.beginPath();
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
