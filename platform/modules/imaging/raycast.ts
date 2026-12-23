// Orthographic front-to-back volume compositing in physical space.
const vert=`#version 300 es
out vec2 uv;
void main(){
 vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
 uv=p*2.-1.;gl_Position=vec4(uv,0,1);
}`
const frag=`#version 300 es
precision highp float;
precision highp sampler3D;
in vec2 uv;
uniform sampler3D scan;
uniform vec3 extent;
uniform vec2 angles;
uniform float scale,stepSize,posterior,threshold;
uniform int preset;
out vec4 rgba;
void main(){
 float cy=cos(angles.x),sy=sin(angles.x),cp=cos(angles.y),sp=sin(angles.y);
 vec3 right=vec3(cy,sy,0.), forward=vec3(-sy,cy,0.);
 vec3 up=forward*sp-vec3(0.,0.,cp), dir=forward*cp+vec3(0.,0.,sp);
 vec3 eye=(uv.x*right+uv.y*up)*.59/scale-dir*1.5;
 vec3 inv=1./(dir+vec3(1e-7));
 vec3 a=(-extent*.5-eye)*inv,b=(extent*vec3(.5,posterior-.5,.5)-eye)*inv;
 vec3 lo=min(a,b),hi=max(a,b);
 float near=max(max(lo.x,lo.y),lo.z),far=min(min(hi.x,hi.y),hi.z);
 vec3 light=normalize(up*.7-right*.5-dir);
 vec3 acc=vec3(0.);
 float trans=1.;
 vec3 dx=vec3(.004,0.,0.)/extent.x,dy=vec3(0.,.004,0.)/extent.y,dz=vec3(0.,0.,.004)/extent.z;
 for(int i=0;i<900;i++){
   float t=near+float(i)*stepSize;
   if(t>=far||trans<.013)break;
   vec3 pos=(eye+dir*t)/extent+.5;
   float hu=texture(scan,pos).r;
   float cutoff=threshold;
   if(hu<cutoff)continue;
   float density=smoothstep(cutoff,cutoff+220.,hu);
   float opacity=1.-exp(-stepSize*density*(preset==1?26.:215.));
   vec3 normal=vec3(texture(scan,pos-dx).r-texture(scan,pos+dx).r,
                    texture(scan,pos-dy).r-texture(scan,pos+dy).r,
                    texture(scan,pos-dz).r-texture(scan,pos+dz).r);
   normal=normalize(normal+vec3(.0001));
   float diffuse=.22+.69*max(dot(light,normal),0.)+.15*max(dot(-dir,normal),0.);
   vec3 base=mix(vec3(.64,.36,.24),vec3(1.,.95,.86),smoothstep(170.,550.,hu));
   if(preset==1)base=vec3(.45+.55*smoothstep(-100.,300.,hu));
   if(preset==2)base=vec3(.86,.93,1.);
   acc+=trans*opacity*base*diffuse;
   trans*=1.-opacity;
 }
 rgba=vec4(pow(acc,vec3(.82)),1.);
}`
export function renderer(el:HTMLCanvasElement,data:Int16Array,dims:number[],pitch:number[]){
 const gl=el.getContext('webgl2',{alpha:false,preserveDrawingBuffer:true})
 if(!gl)throw Error('浏览器未开启 WebGL 2，仍可使用单层和三视图')
 const program=gl.createProgram()!
 for(const [type,source] of [[gl.VERTEX_SHADER,vert],[gl.FRAGMENT_SHADER,frag]] as const){
   const s=gl.createShader(type)!
   gl.shaderSource(s,source);gl.compileShader(s)
   if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s)||'体渲染不可用')
   gl.attachShader(program,s);gl.deleteShader(s)
 }
 gl.linkProgram(program)
 if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error('着色器加载失败')
 gl.useProgram(program)
 const t=gl.createTexture()
 gl.bindTexture(gl.TEXTURE_3D,t)
 for(const p of [gl.TEXTURE_WRAP_R,gl.TEXTURE_WRAP_T,gl.TEXTURE_WRAP_S])gl.texParameteri(gl.TEXTURE_3D,p,gl.CLAMP_TO_EDGE)
 for(const p of [gl.TEXTURE_MAG_FILTER,gl.TEXTURE_MIN_FILTER])gl.texParameteri(gl.TEXTURE_3D,p,gl.LINEAR)
 gl.pixelStorei(gl.UNPACK_ALIGNMENT,1)
 gl.texImage3D(gl.TEXTURE_3D,0,gl.R16F,dims[0],dims[1],dims[2],0,gl.RED,gl.FLOAT,Float32Array.from(data))
 if(gl.getError())throw Error('当前设备无法载入该体积')
 const size=dims.map((d,i)=>d*pitch[i])
 const u=(key:string)=>gl.getUniformLocation(program,key)
 gl.uniform3fv(u('extent'),size.map(n=>n/Math.max(...size)))
 return {
   paint(yaw:number,tilt:number,zoom:number,preset:number,moving:boolean,threshold:number,posterior:number){
     const side=moving?256:680
     if(el.width!==side)el.width=el.height=side
     gl.viewport(0,0,side,side)
     gl.uniform2f(u('angles'),yaw,tilt)
     gl.uniform1i(u('preset'),preset)
     gl.uniform1f(u('threshold'),threshold)
     gl.uniform1f(u('posterior'),posterior)
     gl.uniform1f(u('scale'),zoom)
     gl.uniform1f(u('stepSize'),moving?.006:.002)
     gl.drawArrays(gl.TRIANGLES,0,3)
   },
   dispose(){gl.deleteTexture(t);gl.deleteProgram(program)}
 }
}
