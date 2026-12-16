// Orthographic ray / analytic solid intersections. All coordinates are measured mm.
// Solve in depth below the upper plane. There is no mesh or depth interpolation.
const vertex = `#version 300 es
void main() {
    vec2 uv = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    gl_Position = vec4(uv*2.-1.,0.,1.);
}`

const fragment = `#version 300 es
precision highp float;
uniform vec2 size, focus, rightAxis, elevation, shape;
uniform float radius, depth, zoom, section, split;
uniform vec3 a[128], b[128];
uniform int na, nb;
out vec4 color;

float outline(vec2 p) {
    vec2 q=abs(p)-shape+radius;
    return length(max(q,vec2(0.)))+min(max(q.x,q.y),0.)-radius;
}

float grain(vec2 p) {
    vec3 f = fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));
    f += dot(f,f.yzx+33.33);
    return fract((f.x+f.y)*f.z);
}

float gauss(float x,float scale) {return exp(-x*x*scale);}

vec4 traceSolid(vec2 pixel) {
    bool old=pixel.x >= split;
    vec2 across=vec2(-rightAxis.y,rightAxis.x);
    vec2 offset=(pixel-size*.5)/zoom;
    vec2 start=focus+rightAxis*offset.x+across*(offset.y-.5*depth*elevation.y)/elevation.x;
    vec2 ray=across*elevation.y/elevation.x;
    float r2=max(dot(ray,ray),1.e-10);

    // Soft shadow follows the footprint and the section plane.
    vec2 below=start+ray*(depth+3.)-vec2(1.2,-1.8);
    float sdf=max(outline(below),section-below.y);
    float shadow=.14*(1.-smoothstep(-10.,11.,sdf))+.18*(1.-smoothstep(-3.,4.,sdf));
    vec4 miss=vec4(.105,.15,.2,shadow);

    // Clip first to the slab, then to the quarter cylindrical fillets.
    vec2 lo=vec2(-shape.x,max(-shape.y,section));
    vec2 inv=1./mix(ray,vec2(1.e-8),lessThan(abs(ray),vec2(1.e-8)));
    vec2 t1=(lo-start)*inv, t2=(shape-start)*inv;
    vec2 enter=min(t1,t2), leave=max(t1,t2);
    float z=max(max(enter.x,enter.y),0.);
    float end=min(min(leave.x,leave.y),depth);
    if(z>end) return miss;
    vec2 n=vec2(0.);
    vec2 p=start+ray*z;
    bool cut=z>0. && enter.y>enter.x && section>-shape.y && ray.y>0.;
    if(z>0.) n=enter.x>enter.y?vec2(-sign(ray.x),0.):vec2(0.,-sign(ray.y));
    if(outline(p)>.0001) {
        vec2 center=sign(p)*(shape-radius);
        vec2 v=start-center;
        float h=dot(ray,v);
        float discr=h*h-r2*(dot(v,v)-radius*radius);
        if(discr<0.)return miss;
        z=(-h-sqrt(discr))/r2;
        if(z<0. || z>end) return miss;
        p=start+ray*z;
        n=normalize(p-center);
        cut=false;
    }
    // A ray entering a through bore exits into the metal at its far wall.
    bool inside=false;
    float nearEdge=abs(outline(p));
    for(int i=0;i<128;i++){
        if(i>=(old?na:nb))break;
        vec3 hole=old?a[i]:b[i];
        vec2 q=p-hole.xy;
        float dist=length(q)-hole.z;
        nearEdge=min(nearEdge,abs(dist));
        if(dist<0.) {
            float h=dot(q,ray);
            z+=(-h+sqrt(max(0.,h*h-r2*(dot(q,q)-hole.z*hole.z))))/r2;
            if(z>end)return vec4(.12,.17,.22,.13+shadow*.25);
            p=start+ray*z;
            n=normalize(hole.xy-p);
            inside=true;
            cut=false;
            break;
        }
    }

    float light;
    float height=z/depth;
    float stripe=grain(vec2(floor(p.x*.18),floor(p.y*16.)))-.5;
    float noise=grain(pixel)-.5;
    vec3 tint=vec3(-.036,.001,.036);
    if (z<=.00001) {
        // Brushed aluminium with two broad studio strip reflections.
        float u=dot(p/shape,vec2(.56,-.35))+.28*rightAxis.y;
        light=.742+.14*gauss(u+.27,8.)-.066*gauss(u-.38,11.)+.107*gauss(u-.92,18.);
        light+=.032*stripe+.019*noise;
        light+=.17*gauss(nearEdge-.18,22.)-.146*gauss(nearEdge,250.);
        light+=.015*cos(31.*u);
    } else {
        float s=dot(n,rightAxis), f=dot(n,-across);
        light=.40+.16*s+.30*gauss(s-.26,24.)+.13*gauss(s+.78,45.)
              +.45*gauss(s+.25,96.)-.10*gauss(s-.77,64.);
        if(inside){
            light=.26+.13*s+.19*gauss(s-.78,36.)+.12*gauss(s+.65,55.)
                  -.10*f+.08*height;
            light*=1.-.25*gauss(height,30.);
        }
        if(cut)light=.67+.09*step(.77,fract(p.x*.62-z*.62));
        light+=.018*noise+.014*(grain(vec2(floor(z*14.),0.))-.5);
        light+=.23*gauss(z,.9*zoom*zoom)-.09*gauss(depth-z,.13*zoom*zoom);
        light-=.07*height;
        tint*=1.24;
    }
    return vec4(vec3(light)+tint,1.);
}

void main(){
    vec2 p=gl_FragCoord.xy;
    vec4 sum=vec4(0.);
    for(int i=0;i<4;i++){
        vec2 jitter=vec2(float(i%2),float(i/2))*.5-.25;
        vec4 hit=traceSolid(p+jitter);
        sum+=vec4(hit.rgb*hit.a,hit.a);
    }
    color=sum*.25;
}`

export function renderer(canvas) {
  const gl=canvas.getContext('webgl2',{alpha:true,antialias:false,preserveDrawingBuffer:true})
  if(!gl) throw Error('3D requires WebGL 2. Measurements remain available in the evidence panel.')
  const program=gl.createProgram()
  for(const [kind,source] of [[gl.VERTEX_SHADER,vertex],[gl.FRAGMENT_SHADER,fragment]]){
    const shader=gl.createShader(kind)
    gl.shaderSource(shader,source)
    gl.compileShader(shader)
    if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(shader))
    gl.attachShader(program,shader)
  }
  gl.linkProgram(program)
  if(!gl.getProgramParameter(program,gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program))
  gl.useProgram(program)
  const u=name=>gl.getUniformLocation(program,name)
  function features(label,holes) {
    if(holes.length>128)throw Error('3D view supports at most 128 holes. Use the measurements below.')
    gl.uniform1i(u('n'+label),holes.length)
    if(holes.length)gl.uniform3fv(u(label+'[0]'), holes.flatMap(h=>[h.x_mm,h.y_mm,h.diameter_mm/2]))
  }
  return ({a,b,az,el,zoom,x,y,split,section,dpr})=>{
    gl.viewport(0,0,canvas.width,canvas.height)
    gl.uniform2f(u('size'),canvas.width,canvas.height)
    gl.uniform2f(u('focus'),x,y)
    gl.uniform2f(u('rightAxis'),Math.cos(az),Math.sin(az))
    gl.uniform2f(u('elevation'),Math.sin(el),Math.cos(el))
    gl.uniform2f(u('shape'),a.width_mm/2,a.length_mm/2)
    gl.uniform1f(u('radius'),a.family==='flange'?a.width_mm/2:a.corner_radius_mm)
    gl.uniform1f(u('depth'),a.thickness_mm)
    gl.uniform1f(u('section'),section??-a.length_mm)
    gl.uniform1f(u('zoom'),zoom*dpr)
    gl.uniform1f(u('split'),split*canvas.width)
    features('a',a.holes)
    features('b',b.holes)
    gl.drawArrays(gl.TRIANGLES,0,3)
  }
}
