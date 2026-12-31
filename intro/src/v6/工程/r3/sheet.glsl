#version 430
uniform sampler2D painted, margin, paper, times, noiseTex, ms, word;
uniform vec3 eye, axisX, axisY, look;
uniform vec2 jitter;
uniform float lens,focus,clockT,pixelScale;
uniform int isPlate;
in vec2 uv;
out vec4 pixel;
const vec2 gate=vec2(2400.,390.);
const vec2 pad=vec2(200.,160.);
const vec3 white=vec3(.992,.958,.888);
float clamp1(float a){return clamp(a,0.,1.);}
float s(float a,float b,float t){float k=clamp1((t-a)/(b-a));return k*k*(3.-2.*k);}
float pow2(float k){return k*k;}
float n(vec2 p){return textureLod(noiseTex,p/512.,0.).r*2.-1.;}
vec3 tooth(vec2 xy) {
    return texture(paper,xy/vec2(500.,406.25)).rgb;
}
void main(){
    vec2 c=uv+jitter-.5;
    vec2 gateUV=c*vec2(1.,.1625);
    vec3 ray=look+(axisX*gateUV.x-axisY*gateUV.y)*(36./lens);
    float rayDepth=-eye.z/ray.z;
    vec3 world=eye+ray*rayDepth;
    vec2 p=isPlate==1?(c+.5)*gate:vec2(1200.+100.*world.x,195.-40.*world.y);
    vec2 xy=p/gate;
    vec2 rem=(p+pad)/(gate+pad*2.);
    vec2 edge=min(p,gate-p);
    float inside=s(-.62,.82,min(edge.x,edge.y));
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
    vec3 spill=texture(margin,rem).rgb;
    if(p.y<1. && p.y>-50. && p.x>950. && p.x<1640.){
        float u=p.x-1205.;
        float rise=max(0.,-p.y);
        float e=rise+.00053*u*u;
        float h=1.01*n(vec2(u*.02,e*1.3))+.66*grit+.8*n(p*vec2(.17,1.3));
        float cov=s(7.5,1.,e+1.7*h);
        vec3 extra=textureLod(painted,vec2(p.x+.6*rise,rise*.39)/gate,.04).rgb;
        float warm=s(.098,.21,spill.r-spill.b);
        spill=mix(mix(bed,extra,cov),spill,max(warm,s(29.,47.,rise)));
    }
    float avail=s(-140.,-82.,min(edge.x,edge.y));
    vec3 pigment=mix(bed,mix(spill,main,inside),avail);
    vec2 registerInfo=texture(ms,xy).rg;
    vec3 stamp=texture(word,xy).rgb;
    float stamped=inside*registerInfo.y*s(registerInfo.x,registerInfo.x+2.4,clockT);
    float level=clamp1(length(pigment-bed)*1.9);
    float wet=onset*(1.-s(1.,13.,age))*level;
    vec3 col=mix(bed,pigment,alpha);
    col=mix(col,stamp,stamped);
    if(isPlate==1){
        pixel=vec4(mix(bed,pigment,alpha),alpha);
        return;
    }
    // Shallow, soft side lighting. The coloured paste fills the surface
    // differently from the paper and catches a highlight while wet.
    float aL=tooth(field+vec2(-.34,0.)).g;
    float aR=tooth(field+vec2(.34,0.)).g;
    float aT=tooth(field+vec2(0.,.34)).g;
    vec2 dn=vec2((aL-aR)*2.2,(grain.g-aT)*3.);
    vec2 ridge=dn*(.7+.8*level*alpha)+vec2(.08*split,.13*bundle)*level*alpha;
    float side=ridge.x*.59+ridge.y*.8;
    vec3 view=normalize(-ray);
    vec3 l=normalize(vec3(-.44,.78,.55));
    vec3 hf=normalize(l+view);
    float shine=pow(clamp1(dot(hf,normalize(vec3(ridge,1.)))),19.);
    float light=1.+side*(.21+.36*alpha*level)+.01*grit;
    col*=light;
    col+=vec3(1.,.91,.76)*(.024*alpha*level+.16*wet)*shine;
    col+=wet*(.025+.024*grit+.047*(1.-load));
    // Cream remains cream even high in the frame. Keep the dark paint dense.
    float glancing=s(-.34,.49,.5*c.x+c.y);
    col*=vec3(1.006,1.004,1.)-.059*dot(gateUV,gateUV)-vec3(.052,.043,.026)*glancing;
    // The blur is computed from object distance, not screen height.
    float rel=abs((rayDepth-focus)/rayDepth);
    float coc=(.88+min(37.,77.*rel*s(.0,.19,rel)))*pixelScale;
    pixel=vec4(col,coc);
}
