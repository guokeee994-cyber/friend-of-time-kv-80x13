#version 430
layout(location=0) in vec3 pt;
layout(location=1) in vec2 coords;
uniform vec3 eye, right, up, forward;
uniform float lens;
uniform vec2 jitter;
out vec2 flatXY;
out vec2 brush;
out float z;
void main(){
  vec3 p=pt-eye;
  z=dot(p,forward);
  vec2 ndc=(lens/18.)*vec2(dot(p,right),-dot(p,up)*(80./13.));
  gl_Position=vec4(ndc-jitter*z,0.,z);
  flatXY=pt.xy;brush=coords;
}
