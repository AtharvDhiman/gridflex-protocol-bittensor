export const ribbons = `#version 300 es
precision highp float;
uniform vec2 res;
uniform float seconds, story, reveal, opacity, phase, focus, spread, droop, wall, wallMix, dolly, width, originY, originX, segments;
uniform int shape;
out float edge, along, alpha, warmth;
const float PI = 3.14159265;
float seed(float n) { return fract(sin(n * 118.781 + 16.1) * 43758.5453); }

vec3 curve(float u, float id, out vec3 direction) {
  direction=vec3(0.);
  float r = seed(id+.3), k = seed(id+2.4), theta = 6.2831853*seed(id+9.0);
  float portrait = step(res.x,res.y), aspect = res.x/res.y;
  float wave = sin(u * (1.6+2.0*k)*2.2 + theta - seconds*(.7+1.15*r));
  if (shape==4) {
    float rad = mix(reveal*.27, reveal*(.82+.18*r),u);
    return vec3(rad*cos(theta)*mix(1.,.67,portrait),.34 + rad*sin(theta)*.65,.32*rad*sin(theta));
  }
  if (shape==3) {
    float a = u*7.13-1.6;
    vec3 q = vec3(-1.46+2.94*u+.58*sin(a),-.44+.79*cos(a)+.25*sin(a*2.),.32*sin(a));
    q += .046*vec3(cos(theta),sin(theta),cos(theta+a));
    return q*mix(.74,1.85,phase)+vec3(-.57*phase,-.37*phase,3.71*phase);
  }
  if (shape==2) {
    float a = floor(theta/(2.*PI)*72.)*(2.*PI/72.);
    float twist = mix(.72,2.78,phase);
    vec3 q = mix(vec3(-1.33,cos(a),sin(a)),vec3(1.33,cos(a+twist),sin(a+twist)),u);
    q.yz *= mix(mix(.65,1.18,phase),.032,smoothstep(15.7,16.4,story));
    float roll = mix(-1.16,-3.14159,smoothstep(13.1,14.5,story));
    q.xy = mat2(cos(roll),sin(roll),-sin(roll),cos(roll))*q.xy;
    return q*mix(1.,.68,portrait);
  }
  if (shape==1 || shape==5) {
    float span = shape==5 ? 2.28 : 2.65;
    float rad = shape==5 ? .003 : (.045 + .41*sin(PI*u))*smoothstep(0.,.3,u)*(1.-phase*.75);
    vec3 q = vec3(-span*u,rad*cos(theta+u*.16)+wave*rad*.12,rad*sin(theta));
    float roll = -.37*phase;
    q.xy = mat2(cos(roll),sin(roll),-sin(roll),cos(roll))*q.xy;
    return q + vec3((originX-.5)*.536*aspect*6.,(.5-originY)*3.216,0.);
  }
  float heading = (r-.5)*spread;
  heading = mix(heading,(floor(r*7.)/6.-.5)*spread+(k-.5)*.14,step(k,.55)*.70);
  float len = (1.92+aspect*.68)*(.64+.54*seed(id+17.))*(1.+portrait*.46);
  vec3 q = vec3((originX-.5)*.536*aspect*6.,(.5-originY)*3.216,(k-.5)*.85);
  float az = (seed(id+14.)-.5)*1.12;
  vec2 azimuth = vec2(-cos(az),sin(az));
  for (int j=0; j<7; j++) {
    float v = u*(float(j)+.5)/7.;
    float bend = mix(1.-exp(-v*5.),1.-exp(-v*v*13.),k);
    float sway = sin(v*(3.+k*5.) + theta - seconds*(.7+r))*smoothstep(0.,.35,v)*(.075+.075*r+phase*.06);
    float dir = max(-1.62,heading*bend + sway - droop*v*v*.78 + (r-.5)*v*phase*.30);
    direction = vec3(azimuth.x*cos(dir),sin(dir),azimuth.y*cos(dir));
    q += direction*(u*len/7.);
  }
  return q;
}

vec3 screen(vec3 p) {
  float z = max(.55,6.-p.z-dolly);
  return vec3(p.x*res.y/res.x/(.268*z), p.y/(.268*z),z);
}

void main() {
  float id = float(gl_InstanceID + shape*1511);
  float u0 = float(gl_VertexID/2)/segments;
  float side = gl_VertexID%2==0 ? -1.:1.;
  float u = (shape==4 || shape==2 || shape==3) ? u0:u0*reveal;
  vec3 direction;
  vec3 position = curve(u,id,direction);
  vec3 p = screen(position);
  vec2 before = p.xy;
  // The final integration step already gives the fan's tangent. Reuse it
  // instead of integrating seven extra samples for each edge vertex.
  vec2 after = shape==0 ? screen(position+.009*direction).xy
                         : screen(curve(min(1.,u+.009),id,direction)).xy;
  vec2 tangent = normalize((after-before)*res + vec2(1e-7));
  vec2 normal = vec2(-tangent.y,tangent.x);
  float base = width * (6./p.z)*(.55+.9*seed(id+8.));
  float size = base + abs(p.z-focus)*.64;
  float cutoff = wall+(seed(id+3.1)-.5)*.035;
  float x = p.x*.5+.5;
  float mask = shape==0 ? mix(1., .13+.87*smoothstep(cutoff-.047, cutoff+.012, x), wallMix):1.;
  float rim = pow(abs(cos(seed(id+9.0)*6.2831853)),2.);
  float light = shape==3 ? mix(.12,1.5,rim):1.;
  alpha = opacity*(base/max(size,.1))*mask*light*(shape==4?1.:smoothstep(0.,.04,u0))
    *(1.-smoothstep(.94,1.,u0))*(.58+.52*seed(id+10.));
  edge = side; along = u0; warmth = seed(id+9.);
  gl_Position = vec4(p.xy + side*normal*size/res*2.,0.,1.);
}`;

export const ribbonFrag = `#version 300 es
precision highp float;
in float edge, along, alpha, warmth;
out vec4 result;
void main() {
  vec3 gold = vec3(.906,.741,.392), tip = vec3(.969,.902,.769), deep = vec3(.647,.431,.212);
  vec3 hue = mix(mix(tip,gold,smoothstep(0.,.38,along)),deep,along*along*.77);
  float core = exp(-edge*edge*2.4)*.75 + exp(-edge*edge*14.)*.40;
  result = vec4(hue*hue * alpha * core * mix(.66,1.1,warmth),1.);
}`;

export const dots = `#version 300 es
precision highp float;
uniform vec2 res;
uniform float seconds, wall, opacity, phase;
out float a;
float seed(float x){return fract(sin(x*152.693)*43758.5453);}
void main(){
  float i=float(gl_VertexID)+.17, u=seed(i), v=seed(i+8.);
  float x=wall+.13*(u-.5)*(.18+pow(v,7.)) + .009*sin(i+seconds*.5);
  float y=.50+(v-.5)*(.56+phase*.55)+.04*sin(u*11.+seconds*.5);
  float b=step(.958,seed(i+4.));
  gl_Position=vec4(x*2.-1.,1.-y*2.,0.,1.);
  gl_PointSize=clamp((1.+u*u*4.)*(1.+phase*2.)*(1.+b*5.)*min(1.,res.x/740.),1.,74.);
  a=opacity*(.25+.75*seed(i+2.))*(1.-b*.67);
}`;
export const dotFrag = `#version 300 es
precision highp float;
in float a;
out vec4 result;
void main(){vec2 p=gl_PointCoord-.5;result=vec4(vec3(.91,.64,.28)*a*exp(-dot(p,p)*23.),1.);}
`;
export const quad = `#version 300 es
out vec2 uv;
void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);uv=p;gl_Position=vec4(p*2.-1.,0.,1.);}
`;
export const blur = `#version 300 es
precision highp float;
uniform sampler2D source;
uniform vec2 dir;
in vec2 uv;out vec4 result;
void main(){
 vec3 s=texture(source,uv).rgb*.227027;
 vec2 d=dir*1.384615;
 s+=(texture(source,uv+d).rgb+texture(source,uv-d).rgb)*.316216;
 d=dir*3.230769;
 s+=(texture(source,uv+d).rgb+texture(source,uv-d).rgb)*.070270;
 result=vec4(s,1.);
}`;
export const composite = `#version 300 es
precision highp float;
uniform sampler2D source, bloom1, bloom2;
in vec2 uv;out vec4 result;
void main(){
 vec3 c=texture(source,uv).rgb+.26*texture(bloom1,uv).rgb+.34*texture(bloom2,uv).rgb;
 vec3 bg=vec3(.035,.039,.043), col=1.-exp(-1.65*c);
 result=vec4(bg+(1.-bg)*col,1.);
}`;
