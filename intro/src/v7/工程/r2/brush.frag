#version 430
in vec2 flatXY;
in vec2 brush;
in float z;
layout(binding=0) uniform sampler2D tooth;
layout(binding=1) uniform sampler2D amber;
layout(binding=2) uniform sampler2D flame;
layout(binding=3) uniform sampler2D noiseTex;
layout(binding=4) uniform sampler2D type;
uniform float head,focus,scale;
uniform int mode,shot;
out vec4 outCol;
float n(vec2 p){return 2.*textureLod(noiseTex,p/512.,0.).r-1.;}
float S(float a,float b,float t){float x=clamp((t-a)/(b-a),0.,1.);return x*x*(3.-2.*x);}
// A bundle rides in a shallow groove and splits into individual bristles.
// These samples follow the path fixed on the paper. No frame-dependent noise.
float comb(float x, float y, float freq, float rate, float seed, float footprint){
    float aa=1.-smoothstep(.52,1.18,footprint*freq);
    return aa*n(vec2(x*rate+seed,y*freq+seed*11.07));
}
void main(){
    vec2 uv=gl_FragCoord.xy/(scale*vec2(3840,624))-.5;
    vec2 p=flatXY*vec2(100.,-100.)+vec2(1170,400);
    vec2 surf=p/vec2(500.,406.25);
    vec3 grain=texture(tooth,surf).rgb;
    float grit=(grain.g-.956)*36.+.23*n(p*3.7);
    float toothShade=.56*n(p*1.8)+.35*n(p*5.5)+.44*n(p*.69);
    vec3 bed=mix(vec3(.992,.958,.888),grain,.84)+.006*toothShade;
    vec3 rgb=bed;
    float wet=0., shine=0.,relief=0.;
    if (mode==1){
        float s=brush.x;
        float v=brush.y;
        float lane=2.*v-1.;
        float ax=s*4.4+float(shot)*8.62;
        float bend=.017*sin(4.0*s+1.24*lane)+.011*sin(6.26*s-lane*4.32);
        float fiber=lane+bend+.004*n(vec2(ax*.66,lane*4.));
        float drag=fiber+.0023*n(vec2(ax*1.05,fiber*15.9))+.0012*toothShade;
        float w=fwidth(fiber);
        float load=comb(ax,fiber,6.7,.45,14.,w);
        float tuft=.88*load+.7*comb(ax,drag,18.,.8,13.,w)+.46*comb(ax,drag,46.,1.3,37.,w);
        float hair=.71*comb(ax,drag,62.,.72,25.,w)+.60*comb(ax,drag,123.,1.4,61.,w)
                     +.38*comb(ax,drag,227.,2.8,97.,w)+.25*comb(ax,drag,346.,2.7,2.,w);
        float broken=comb(ax,drag,33.,1.23,27.,w)+.70*comb(ax,drag,108.,1.,41.,w);
        float furrow=.74*comb(ax,drag,75.,.64,11.,w)+.60*comb(ax,drag,173.,1.,49.,w)
                      +.48*comb(ax,drag,310.,1.77,55.,w);
        float rib=comb(ax,drag,159.,.84,51.,w);
        float rim=abs(lane);
        // Distinct pressure at the wide sweep, upward lift and final turn.
        float spread=shot==0?1.19:(shot==1?.92:1.14);
        float bow=shot==1?.049:shot==0?.063:.105;
        float finish=head-s+spread*(.040*tuft+.030*hair+.013*broken+.003*toothShade-bow*rim*rim);
        float cap=S(-.006,.012,finish);
        float full=S(.0,.155,finish-.012*broken);
        float scratch=S(.18,1.15,.43*tuft+.60*hair+.23*grit+.19*rim);
        float coverage=cap*mix(.86-.54*scratch,1.,full);
        float flow=.346+.315*s+.102*float(shot);
        vec2 st=vec2(flow,.5-drag*.337);
        vec4 a=texture(amber,st);
        vec4 b=texture(flame,vec2(flow+.012*tuft,st.y));
        float t=shot==0?.095:(shot==1?.18:-.057);
        float edge=drag+.051*tuft+.022*hair;
        float warm=S(-.46,.69,edge+t+.11*sin(ax*.66-1.1)+.113*broken+.081*tuft);
        vec3 col=mix(b.rgb,a.rgb,warm*.93);
        col.g-=.043*S(.06,-.89,edge);
        col=mix(col,vec3(.94,.094,.015),.54*S(-.54,-.90,edge));
        col=mix(col,vec3(1.,.709,.028),.30*S(.24,.9,edge));
        float cover=clamp(mix(b.a,a.a,warm),0.,1.);
        cover=mix(cover,1.,.91*S(.96,.46,abs(edge)));
        cover*=S(1.18,1.035,rim);
        if(shot==1)cover*=S(1.340,1.267,s);
        float thread=exp(-pow(abs(drag+.910-.011*tuft)/.044,2.))*S(1.14,.86,rim);
        cover=max(cover,.9*thread);
        col=mix(col,vec3(.916,.066,.01),thread*.64);
        // Dry pockets run along the rake. Use the actual paper for exposed gaps.
        float dry=.46*S(.2,1.,rim)+.34*S(.64,1.22,broken)+.2*(1.-full);
        float dots=.22*grit+.4*toothShade+.44*n(p*.74+5.);
        float trough=S(1.04,1.73,.77*furrow+.46*hair+.36*broken+.34*dots+.46*dry);
        float tumble=S(.84,1.56,.69*furrow+.39*hair+.39*broken+.62*dots+.56*dry);
        float paint=cover*coverage*(1.-clamp(trough*(.34+.49*dry)+tumble*(.074+.41*dry),0.,1.));
        if(paint<.004)discard;
        wet=paint*(1.-S(.035,.53,finish));
        float glint=S(.62,1.21,.72*furrow+.5*hair+.32*dots);
        float light=.031*tuft+.048*furrow+.016*rib+.023*hair+.013*dots;
        col+=vec3(.83,1.,.52)*light;
        col.g+=.040*broken+.030*load;
        rgb=mix(bed,col,paint);
        relief=paint*(.022*furrow+.012*hair+.018*dots+.019*load);
        shine=paint*(.082+.085*wet)*glint+.013*wet;
    }
    if(mode==2){
        vec4 glyph=texture(type,brush);
        rgb=mix(bed,glyph.rgb,glyph.a*.59);
    }
    float aL=texture(tooth,surf-vec2(.34/500.,0.)).g;
    float aR=texture(tooth,surf+vec2(.34/500.,0.)).g;
    float aT=texture(tooth,surf+vec2(0.,.34/406.25)).g;
    float side=(aL-aR)*1.35+(grain.g-aT)*2.12;
    rgb*=1.+side*(.17+.3*wet)+.009*grit+relief;
    rgb+=vec3(1.,.93,.80)*(shine+.018*wet);
    float glancing=S(-.34,.49,.5*uv.x+uv.y);
    rgb*=vec3(1.006,1.004,1.)-.059*dot(uv*vec2(1.,.1625),uv*vec2(1.,.1625))-vec3(.052,.043,.026)*glancing;
    float blur=abs((z-focus)/z);
    float coc=(.43+min(13.,28.*blur*S(.07,.29,blur)))*scale;
    outCol=vec4(rgb,coc);
}
