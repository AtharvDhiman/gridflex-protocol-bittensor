import { fade, track } from "./story";
import { ribbons, ribbonFrag, dots, dotFrag, quad, blur, composite } from "./fibres-shaders";

export function createFibres(canvas: HTMLCanvasElement|OffscreenCanvas) {
  const context = canvas.getContext("webgl2", {alpha:false,antialias:false,depth:false,powerPreference:"low-power"});
  if (!context) return;
  const gl = context;
  const details=gl.getExtension("WEBGL_debug_renderer_info");
  const software=details&&/swiftshader|llvmpipe|software rasterizer|microsoft basic render/i.test(String(gl.getParameter(details.UNMASKED_RENDERER_WEBGL)));
  const floating = !software && gl.getExtension("EXT_color_buffer_float") && gl.getExtension("EXT_float_blend");
  type Pass = {program:WebGLProgram;at:Record<string,WebGLUniformLocation|null>};
  function pass(vert:string, frag:string,names:string[]):Pass {
    const program=gl.createProgram()!;
    for (const [type,source] of [[gl.VERTEX_SHADER,vert],[gl.FRAGMENT_SHADER,frag]] as const) {
      const shader=gl.createShader(type)!;
      gl.shaderSource(shader,source);gl.compileShader(shader);
      if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(shader)??"Shader error");
      gl.attachShader(program,shader);gl.deleteShader(shader);
    }
    gl.linkProgram(program);
    if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program)??"Link error");
    return {program,at:Object.fromEntries(names.map(name=>[name,gl.getUniformLocation(program,name)]))};
  }
  const line=pass(ribbons,ribbonFrag,"res seconds story reveal opacity phase focus spread droop wall wallMix dolly width originY originX shape segments".split(" "));
  const bead=pass(dots,dotFrag,["res","seconds","wall","opacity","phase"]);
  const gaussian=pass(quad,blur,["source","dir"]),display=pass(quad,composite,["source","bloom1","bloom2"]);
  const vao=gl.createVertexArray();gl.bindVertexArray(vao);
  type Target={f:WebGLFramebuffer;t:WebGLTexture;w:number;h:number};
  let targets:Target[]=[];
  function create(w:number,h:number):Target {
    const f=gl.createFramebuffer()!,t=gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D,t);
    gl.texImage2D(gl.TEXTURE_2D,0,floating?gl.RGBA16F:gl.RGBA8,w,h,0,gl.RGBA,floating?gl.HALF_FLOAT:gl.UNSIGNED_BYTE,null);
    for(const x of [gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER])gl.texParameteri(gl.TEXTURE_2D,x,gl.LINEAR);
    for(const x of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D,x,gl.CLAMP_TO_EDGE);
    gl.bindFramebuffer(gl.FRAMEBUFFER,f);
    gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,t,0);
    return {f,t,w,h};
  }
  function clearTargets(){targets.forEach(({f,t})=>{gl.deleteFramebuffer(f);gl.deleteTexture(t);});targets=[];}
  function texture(location:WebGLUniformLocation|null,data:Target,i:number){
    gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,data.t);gl.uniform1i(location,i);
  }
  function bind(t?:Target){gl.bindFramebuffer(gl.FRAMEBUFFER,t?.f??null);gl.viewport(0,0,t?.w??canvas.width,t?.h??canvas.height);}
  let lastStory=-1;
  return {
    paint(t:number,seconds:number,reduced:boolean,viewport?:{width:number;height:number;dpr:number}){
      if(gl.isContextLost())return false;
      const cw=viewport?.width??("clientWidth" in canvas?canvas.clientWidth:canvas.width);
      const ch=viewport?.height??("clientHeight" in canvas?canvas.clientHeight:canvas.height);
      const mobile=cw<=820||cw<ch;
      // Limit the total pixels in all five render targets, including on tall phones.
      const budget=software?450000:mobile?920000:1800000;
      const dpr=Math.min(viewport?.dpr??(typeof devicePixelRatio==="number"?devicePixelRatio:1),software?.78:1.6,Math.sqrt(budget/Math.max(1,cw*ch)));
      const w=Math.max(1,Math.round(cw*dpr)),h=Math.max(1,Math.round(ch*dpr));
      if(w!==canvas.width||h!==canvas.height||!targets.length){
        canvas.width=w;canvas.height=h;clearTargets();
        targets=[create(w,h),...[4,4,8,8].map(s=>create(Math.max(1,Math.floor(w/s)),Math.max(1,Math.floor(h/s))))];
      }else if(t===lastStory&&t>=13.7)return true; // The twist, tube and iris only react to scroll.
      lastStory=t;
      const [scene,q1,q2,e1,e2]=targets;
      const portrait=mobile,scale=(portrait?.65:1)*(software?.64:1);
      // Twist and iris fibres are straight in world space. Keep extra vertices
      // near the tips for the alpha ramp, reserve tessellation for the curved tube.
      const curves=software?24:mobile?50:72;
      bind(scene);gl.clearColor(0,0,0,1);gl.clear(gl.COLOR_BUFFER_BIT);
      gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE);
      gl.useProgram(line.program);gl.uniform2f(line.at.res,w,h);gl.uniform1f(line.at.seconds,reduced?2.2:seconds);
      gl.uniform1f(line.at.story,t);
      function draw(shape:number,count:number,values:Record<string,number>){
        if(values.opacity<.001||values.reveal<.001)return;
        const u={focus:6,width:1,spread:2.05,droop:.18,originX:1,originY:.55,wall:.5,wallMix:0,dolly:0,phase:0,...values};
        const segments=shape===2||shape===4?12:shape===3?curves+16:curves;
        gl.uniform1f(line.at.segments,segments);
        gl.uniform1i(line.at.shape,shape);
        for(const [key,value] of Object.entries(u))gl.uniform1f(line.at[key],value);
        gl.drawArraysInstanced(gl.TRIANGLE_STRIP,0,(segments+1)*2,Math.ceil(count*scale));
      }
      const intro=reduced?1:track(seconds,[[.2,0],[.4,.26],[.6,.43],[1,.72],[1.5,.9],[2.1,1]]);
      const dolly=track(t,[[3.2,0],[3.6,.5],[4,2.4],[4.4,3.2],[5.4,3.5],[7,1.5],[9,0]]);
      const wall1=track(t,[[3.2,.47],[3.6,.48],[4.6,.53],[7,.55]]);
      const wall2=track(t,[[8.5,.38],[9.1,.49],[9.25,.52],[9.8,.58],[10.5,.62],[11.5,.7]]);
      const move=fade(t,7,9.6),roll=fade(t,10.1,13.1);
      draw(0,300*(.30+.70*intro)*(1-.65*fade(t,7,8.4)),{reveal:intro,opacity:(1-fade(t,8.3,11.4))*.21,
        width:.73*dpr,dolly,focus:6-dolly*.9,originY:(portrait?.36:.55)+.25*fade(t,3.2,4.6),phase:fade(t,3.3,4.5),
        originX:1+.22*fade(t,9.2,11.4),wall:wall1,wallMix:Math.max(fade(seconds,1.9,3),fade(t,3.2,3.55)),
        spread:(portrait?1.73:2.05)*(1-.60*fade(t,7,8.4))});
      const beamY=w<h?.31:.53;
      draw(5,1,{reveal:fade(t,4.15,4.63),opacity:.8*fade(t,4.14,4.2)*(1-fade(t,6.3,7.5)),originY:beamY,width:1.4});
      draw(0,460,{reveal:track(t,[[4.6,0],[4.7,.2],[4.85,.38],[5,.52],[5.2,.68],[5.5,.86],[5.9,1]]),
        opacity:.15*(1-fade(t,10.1,12)),originX:.605+.47*move,originY:beamY-(beamY-.19)*move,wall:wall2,wallMix:fade(t,8.5,9.05),
        droop:2.12-2*fade(t,7,9.2),spread:1+1.2*move,focus:8.8-2.8*fade(t,7,8.2),width:.9*dpr});
      draw(1,250,{reveal:fade(t,9,10.4),opacity:.16*(1-fade(t,12.36,13.7)),originX:wall2,originY:portrait?.35:.49,phase:roll,width:1.08*dpr});
      draw(2,420,{reveal:1,opacity:.125*fade(t,12.2,13.4)*(1-fade(t,16.1,16.75)),phase:fade(t,13.1,14.45),
        width:1.06*dpr,focus:6+fade(t,12.2,13.2)*4*(1-fade(t,13.4,14.1))});
      draw(3,390,{reveal:1,opacity:.13*fade(t,15.9,16.65)*(1-fade(t,18.2,18.6)),phase:fade(t,16,18.4),width:1.17*dpr});
      draw(4,720,{reveal:track(t,[[18.55,0],[18.8,.1],[19.2,.21],[19.6,.45],[20.2,1]]),
        opacity:.135*fade(t,18.55,19.2)*(1-.59*fade(t,20,22.6)),width:.77*dpr});
      gl.useProgram(bead.program);gl.uniform2f(bead.at.res,w,h);gl.uniform1f(bead.at.seconds,seconds);
      for(const [x,a,p] of [[wall1,.5*fade(t,3.22,3.69)*(1-fade(t,7.2,8.2)),dolly/3.5],[wall2,.31*fade(t,8.55,9.03)*(1-fade(t,10.4,11.2)),.45]]){
        if(a<.005)continue;
        gl.uniform1f(bead.at.wall,x);gl.uniform1f(bead.at.opacity,a);gl.uniform1f(bead.at.phase,p);
        gl.drawArrays(gl.POINTS,0,Math.floor(300*scale));
      }
      gl.disable(gl.BLEND);gl.useProgram(gaussian.program);
      for(const [source,target,horizontal] of [[scene,q1,true],[q1,q2,false],[scene,e1,true],[e1,e2,false]] as const){
        bind(target);texture(gaussian.at.source,source,0);
        gl.uniform2f(gaussian.at.dir,horizontal?1/target.w:0,horizontal?0:1/target.h);gl.drawArrays(gl.TRIANGLES,0,3);
      }
      bind();gl.useProgram(display.program);
      texture(display.at.source,scene,0);texture(display.at.bloom1,q2,1);texture(display.at.bloom2,e2,2);
      gl.drawArrays(gl.TRIANGLES,0,3);
      return true;
    },
    destroy(){clearTargets();gl.deleteVertexArray(vao);for(const p of [line,bead,gaussian,display])gl.deleteProgram(p.program);}
  };
}
