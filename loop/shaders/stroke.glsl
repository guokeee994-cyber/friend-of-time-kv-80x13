#version 410 core
uniform sampler2D route;
uniform sampler2D relief;
uniform sampler2D original;
uniform sampler2D footprint;
uniform sampler2D dryGround;
uniform sampler2D paper;
uniform sampler2D support;
uniform usampler2D ids;
uniform sampler2D opposite;
uniform float now;
uniform vec4 clock[16];
uniform int debug;
out vec4 colour;

vec4 bristles(ivec2 q){
    uint id=texelFetch(ids,q,0).r;
    if(id==14u||id==0u||id==1u||id==3u) return vec4(0.);
    vec4 times=clock[id];
    if(now<=times.x) return vec4(0.);
    if(now<=times.y){
        // Release the full stroke at once. No bleaching or standing half-tone.
        float z=clamp((now-times.x)/(times.y-times.x),0.,1.);
        float opacity=1.-z*z*(3.-2.*z);
        return vec4(1.-opacity,0.,0.,0.);
    }
    float u=texelFetch(route,q,0).x;
    float at=mix(times.y+.019,times.w,u);
    float t=now-at;
    vec4 b=texelFetch(relief,q,0);
    float contact=smoothstep(-.017,.024,t);
    float fill=smoothstep(.0,.115+.143*b.x,t);
    float coat=contact*mix(.98-.48*b.x,1.,fill);
    float wet=coat*(1.-smoothstep(.08,.82+.18*b.z,t));
    float lip=contact*(1.-smoothstep(.0,.085+.065*b.x,t));
    float shine=wet*max(0.,b.y-.31)*(.92+.29*b.w);
    float rake=lip*(.36+.60*b.y);
    return vec4(1.-coat,wet*(1.+.39*b.z+.60*b.x),shine,rake);
}
void main(){
    ivec2 p=ivec2(gl_FragCoord.xy);
    float strength=texelFetch(support,p,0).r;
    if(strength==0.||((now<=0.||now>=19.96)&&debug==0)){
        colour=vec4(0.);
        return;
    }
    ivec2 q=(p*5)/4;
    vec2 z=(vec2(p%4)+1.)*.2;
    float coverage=mix(mix(texelFetch(footprint,q,0).r,texelFetch(footprint,q+ivec2(1,0),0).r,z.x),
                       mix(texelFetch(footprint,q+ivec2(0,1),0).r,texelFetch(footprint,q+ivec2(1,1),0).r,z.x),z.y);
    vec3 ink=mix(texelFetch(original,p,0).bgr,texelFetch(dryGround,p,0).bgr,coverage);
    vec3 sheet=texelFetch(paper,p,0).bgr;
    ivec2 r=2*p;
    vec4 a=.25*(bristles(r)+bristles(r+ivec2(0,1))+bristles(r+ivec2(1,0))+bristles(r+ivec2(1,1)));
    vec3 correction=vec3(0.);
    if(p.x>1060&&p.x<1610&&p.y>70&&p.y<580){
        vec4 nearby=texelFetch(opposite,p,0);
        if(nearby.x>0.) {
            float dist=max(length(nearby.xy-vec2(p)),length(nearby.zw-vec2(p)));
            float fade=1.-smoothstep(2.75,5.,dist);
            fade*=smoothstep(1060.,1075.,float(p.x))*(1.-smoothstep(1590.,1610.,float(p.x)));
            fade*=smoothstep(70.,100.,float(p.y))*(1.-smoothstep(562.,580.,float(p.y)));
            fade*=1.-smoothstep(.44,.85,min(ink.b,ink.r));
            vec3 red=vec3(1.,.37,.04),blue=vec3(.095,.264,.572);
            vec3 axis=red-blue;
            float redw=clamp(dot(ink-blue,axis)/dot(axis,axis),0.,1.);
            float blueOff=bristles(2*ivec2(nearby.xy)).x;
            float redOff=bristles(2*ivec2(nearby.zw)).x;
            float blend=mix(blueOff,redOff,redw);
            a.x=mix(a.x,blend,fade);
            correction=axis*(redw*(1.-redw)*(blueOff-redOff)*fade);
        }
    }
    if(debug!=0){a=vec4(1.,0.,0.,0.);correction=vec3(0.);}
    float warm=smoothstep(-.075,.15,ink.r-ink.b);
    vec3 tint=mix(vec3(-.035,-.016,.078),vec3(.071,-.048,-.061),warm);
    float amount=smoothstep(.055,.225,length(ink-sheet));
    vec3 add=(tint-ink*mix(.135,.068,warm))*a.y+a.z*vec3(.26,.23,.18)+a.w*vec3(.225,.215,.17);
    vec3 delta=strength*((sheet-ink)*a.x+correction+amount*add)*(1.-smoothstep(19.40,19.96,now));
    colour=vec4(delta.bgr,a.x*strength);
}
