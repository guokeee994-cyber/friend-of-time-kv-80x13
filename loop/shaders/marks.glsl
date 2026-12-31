#version 410 core
uniform usampler2D dial;
uniform sampler2D original;
uniform sampler2D ground;
uniform sampler2DArray pigment;
uniform usampler2D owners;
uniform sampler2D orderMap;
uniform sampler2D footprint;
uniform sampler2D dryGround;
uniform vec4 phase[41];
uniform vec4 axes[12];
uniform vec2 roots[9];
uniform vec4 nuclei[9];
out vec4 colour;

// All lengths here are in the original 4800 x 780 mark register, including
// the asymmetrical ends of each hand-painted line.
float withdraw(uint id,float u,vec2 xy){
    vec4 t=phase[id];
    if(id<21u) return 1.-t.x;
    if(id<29u){
        // Only the returning arc follows the ink path.
        float fill=smoothstep(-t.z,t.z,t.y-u);
        return t.x*(1.-fill);
    }
    if(t.x>=1.) return 1.-t.y;
    vec4 a=axes[id-29u];
    float side=mix(xy.x,xy.y,a.w)-a.x;
    float span=(side<0.)?a.y:a.z;
    float nib=min(6.8,span*.52);
    float len=mix(nib,span+5.,t.x);
    float softness=min(len*.65,4.+span*.204*sqrt(t.x));
    float edge=1.-smoothstep(len-softness,len+softness*.17,abs(side));
    edge=mix(edge,1.,smoothstep(.94,1.,t.x));
    float shade=.58+.42*smoothstep(.0,.24,t.x);
    return 1.-t.y*edge*shade;
}
vec4 change(ivec2 q,vec3 art,vec3 base){
    uvec4 ind=texelFetch(owners,q,0);
    if(ind.x==0u)return vec4(0.,0.,0.,1.);
    vec4 pos=texelFetch(orderMap,q,0);
    vec2 st=vec2(q)+.5;
    float gap=withdraw(ind.x,pos.x,st);
    if(ind.y==0u)
        {
        float a=texelFetch(pigment,ivec3(q,0),0).a;
        return vec4((base-art)*gap*texelFetch(footprint,q,0).r,1.-a*(1.-gap));
    }
    vec3 live=base, full=base; float transmit=1.;
    for(int j=0;j<4;++j){
        if(ind[j]==0u)break;
        vec4 pig=texelFetch(pigment,ivec3(q,j),0);
        float a=withdraw(ind[j],pos[j],st);
        gap=max(a,gap);
        transmit*=1.-pig.a*(1.-a);
        full=mix(full,pig.rgb,pig.a);
        live=mix(live,pig.rgb,pig.a*(1.-a));
    }
    return vec4(live-full+gap*(full-art),transmit);
}
// At the tightest point the fibres merge into a rounded centre. The radial
// profile is drawn only at original intersections, in the original ink.
float compact(vec2 p,int k,vec4 s) {
    float size=s.y;
    bool left=k==0;
    bool mid=k>6;
    vec2 d=p-roots[k];
    d.x+=d.y*(left?.022:.006);
    d.y+=d.x*(left?.013:0.);
    float z=s.z;
    float bulb=(left?6.65:6.15)*size*(1.-.61*z);
    float ray=size*(17.+z*33.);
    float aa=1.12;
    vec2 q=abs(d);
    // Rounded astroid, tangent at the centre. Keep the short side of the
    // lower-left intersection within its actual painted extent.
    float R=length(d);
    vec2 n=q/max(.001,R);
    float along=max(n.x,n.y);
    float joint=pow(along,18.);
    float tip=ray*(n.y>n.x?.91:1.);
    if(k==2 && d.x>0. && n.x>n.y)tip=min(tip,10.);
    float radius=mix(bulb,tip,joint);
    float soft=aa+joint*.9;
    float pin=(1.-smoothstep(radius-soft,radius+soft,R));
    return pin*s.x*mix(.96,.31,smoothstep(bulb*.81,tip,R))*(mid?.885:.965);
}
vec3 overPaper(ivec2 q,vec3 canvas){
    uvec4 i=texelFetch(owners,q,0);
    vec4 path=texelFetch(orderMap,q,0);
    for(int j=0;j<4;++j){
        if(i[j]==0u)break;
        vec4 c=texelFetch(pigment,ivec3(q,j),0);
        float gap=withdraw(i[j],path[j],vec2(q)+.5);
        canvas=mix(canvas,c.rgb,c.a*(1.-gap));
    }
    return canvas;
}
void main(){
    ivec2 p=ivec2(gl_FragCoord.xy);
    vec3 art=texelFetch(original,p,0).rgb;
    if(texelFetch(dial,p,0).r!=0u){colour=vec4(art,1.);return;}
    vec3 base=texelFetch(dryGround,p,0).rgb;
    vec3 motion=texelFetch(ground,p,0).rgb;
    // Continue the thin dry ochre edge behind the lower-right pen.
    // Blend upstream and downstream along the native rake of the brush.
    if(p.x>=2590 && p.x<2720 && p.y>=526 && p.y<550){
        float bend=smoothstep(2590.,2620.,float(p.x))*(1.-smoothstep(2680.,2720.,float(p.x)));
        float r=smoothstep(528.,544.,float(p.y));
        vec3 warm=texelFetch(dryGround,ivec2(p.x+6,529),0).rgb;
        vec3 paper=texelFetch(dryGround,ivec2(p.x-9,544),0).rgb;
        float cover=smoothstep(526.,531.,float(p.y))*(1.-smoothstep(540.,550.,float(p.y)));
        base=mix(base,mix(warm,paper,r),bend*cover);
    }
    ivec2 q=(p*5)/4;
    vec2 b=(vec2(p%4)+1.)*.2;
    vec4 layer=mix(mix(change(q,art,base),change(q+ivec2(1,0),art,base),b.x),
                   mix(change(q+ivec2(0,1),art,base),change(q+ivec2(1,1),art,base),b.x),b.y);
    vec3 delta=layer.rgb;
    // At native output resolution the two warm dabs divide at a single
    // paper fibre. Don't mix their envelopes across that subpixel boundary.
    if(p.x>=2418 && p.x<=2431 && p.y>=518 && p.y<=535)
        delta=(base-art)*(1.-phase[p.x<2424?8:9].x);
    if(p.x>=2395 && p.x<=2405 && p.y>=485 && p.y<=509){
        float m=smoothstep(2395.,2398.,float(p.x))*(1.-smoothstep(2402.,2405.,float(p.x)));
        m*=smoothstep(485.,490.,float(p.y))*(1.-smoothstep(504.,509.,float(p.y)));
        delta=mix(delta,(base-art)*(1.-phase[8].x),m);
    }
    vec3 result=art+delta;
    result+=motion*layer.a;
    float cleared=texelFetch(ground,p,0).a;
    if(cleared>0. && (p.x<1500||p.x>2240)){
        // Re-composite hairlines over the revealed sheet without copying
        // the original colour that showed through the translucent line.
        float den=mix(mix(texelFetch(footprint,q,0).r,texelFetch(footprint,q+ivec2(1,0),0).r,b.x),
                      mix(texelFetch(footprint,q+ivec2(0,1),0).r,texelFetch(footprint,q+ivec2(1,1),0).r,b.x),b.y);
        if(den>0.){
            vec3 under=mix(art,texelFetch(dryGround,p,0).rgb,den)+motion;
            vec3 alt=mix(mix(overPaper(q,under),overPaper(q+ivec2(1,0),under),b.x),
                         mix(overPaper(q+ivec2(0,1),under),overPaper(q+ivec2(1,1),under),b.x),b.y);
            result=mix(result,alt,cleared);
        }
    }
    vec2 st=gl_FragCoord.xy*1.25;
    for(int k=0;k<7;++k){
        vec4 s=nuclei[k];
        if(s.x<=0. || max(abs(st.x-roots[k].x),abs(st.y-roots[k].y))>37.) continue;
        // The register is BGR throughout the GPU roundtrip.
        vec3 ink=vec3(.428,.124,.047)+.055*(art-.65);
        float amount=.25*(compact(st+vec2(-.33,-.33),k,s)+compact(st+vec2(.33,-.33),k,s)
                         +compact(st+vec2(-.33,.33),k,s)+compact(st+vec2(.33,.33),k,s));
        result=mix(result,ink,amount);
    }
    colour=vec4(result,1.);
}
