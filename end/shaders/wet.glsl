#version 410 core
uniform sampler2D painted, paper, times, noiseTex;
uniform float clockT;
uniform vec2 jitter;
uniform int isPlate;
in vec2 uv;
out vec4 pixel;
const vec2 gate=vec2(2400.,390.);
const vec2 pad=vec2(200.,160.);
const vec3 white=vec3(.992,.958,.888);
float clamp1(float a){return clamp(a,0.,1.);}
float s(float a,float b,float t){float k=clamp1((t-a)/(b-a));return k*k*(3.-2.*k);}
float n(vec2 p){return textureLod(noiseTex,p/512.,0.).r*2.-1.;}
vec3 tooth(vec2 xy) {
    return texture(paper,xy/vec2(500.,406.25)).rgb;
}
void main(){
    // Keep the original centred projection and its uniform branch. A
    // constant-folded UV multiply changes wet-tip rounding on Apple GL.
    vec2 c=uv+jitter-.5;
    vec2 p=isPlate==1?(c+.5)*gate:c;
    vec2 xy=p/gate;
    vec2 rem=(p+pad)/(gate+pad*2.);
    // The wet front occupies the same place on the surface from every angle.
    // Avoid interpolating the times of two differently loaded brushes.
    vec2 path=textureLod(times,rem,0.).rg;
    vec2 point=texelFetch(times,clamp(ivec2(rem*textureSize(times,0)),ivec2(0),textureSize(times,0)-1),0).rg;
    if(abs(point.x-path.x)>1.0 || abs(path.y-point.y)>.14)path=point;
    float time=path.x, v=path.y;
    float arc=time*.17;
    vec2 field=p*vec2(1.,2.5);
    vec3 grain=tooth(field);
    vec3 bed=mix(white,grain,.77);
    float grit=(grain.g-.956)*36.+.26*n(field*3.7);
    float comb=v+.041*sin(arc*1.39+v*1.7)+.012*sin(arc*4.1+v*5.3);
    float bundle=1.0*n(vec2(arc*.43,comb*7.))+ .72*n(vec2(arc,comb*21.))
                + .61*n(vec2(arc*1.33,comb*48.))+.29*n(vec2(arc*3.0,comb*108.));
    float split=.44*n(vec2(arc*.76,comb*15.))+.3*n(vec2(arc*1.18,comb*36.));
    float pressure=min(1.75,abs(v));
    float tip=1.08*pow(pressure,1.68)+.36*clamp(v,-1.1,1.1)+
              (1.45+.41*pressure)*bundle+.103*grit+.115*n(field*.71);
    float age=clockT-time-tip;
    float onset=s(-.32,.38,age);
    float load=s(-.25,3.7,age-.8*split);
    float scratched=s(.11,1.09,split+.22*grit+.26*pressure);
    float alpha=onset*mix(.88-.58*scratched,1.,load);
    vec3 main=texture(painted,xy).rgb;
    pixel=vec4(mix(bed,main,alpha),alpha);
}
