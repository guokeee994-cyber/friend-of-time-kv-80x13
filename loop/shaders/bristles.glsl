#version 410 core
uniform sampler2D field;
uniform sampler2D noiseTex;
layout(location=0) out vec4 route;
layout(location=1) out vec4 relief;
float n(vec2 p){return 2.*textureLod(noiseTex,p/512.,0.).r-1.;}
void main(){
    vec2 p=gl_FragCoord.xy*.5;
    vec4 a=texelFetch(field,ivec2(gl_FragCoord.xy),0);
    // Brush space. A tuft splits and bends with its neighbour over a turn.
    float s=a.x, v=a.y;
    v+=1.25*sin(.93*s+.044*v)+.49*sin(3.5*s+.16*v)+.135*sin(7.54*s+.17*v);
    float tufts=n(vec2(.65*s,v*.123))+.52*n(vec2(.87*s,v*.26));
    float hair=n(vec2(1.56*s,v*.50))+.63*n(vec2(1.76*s,v*1.13));
    float filament=n(vec2(2.75*s,v*1.96));
    float grit=n(p*1.45)+.44*n(p*.65);
    float pores=.67*n(p*.32)+.73*n(p*.13)+.54*grit;
    float cloud=n(p*.009)+.62*n(p*.023)+.45*n(p*.065);
    // Stagger the loss of pigment according to paper tooth and local load.
    float abrasion=.72*cloud+.57*tufts+.43*hair+.31*pores;
    float mixDry=smoothstep(-1.05,1.05,abrasion);
    float loss=clamp(a.w*(.32+.55*mixDry+.115*grit+.06*hair),.085,.96);
    float lead=max(2.5,a.z+1.15*cloud+.32*tufts+.24*pores);
    float start=max(0.,s-lead);
    float dry=max(start+.6,s-.93+.61*cloud+.21*tufts+.08*pores);
    // Individual hairs leave a long split fringe. No moving noise per frame.
    float lag=.24*tufts+.092*hair+.055*filament+.024*pores;
    float head=clamp(s+lag, .76, 29.64);
    float gap=smoothstep(-.48,.84,hair+.36*filament+.32*grit);
    route=vec4(head,start,dry,loss);
    float ridge=smoothstep(-.11,.78,.68*hair+.53*filament+.44*pores);
    relief=vec4(gap,ridge,tufts,grit);
}
