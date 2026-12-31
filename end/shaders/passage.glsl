#version 410 core
uniform sampler2D bg;
uniform sampler2D ink;
uniform vec4 ray[127];
uniform float focus;
out vec4 frag;
void main(){
    vec2 p=gl_FragCoord.xy;
    vec2 gate=vec2(textureSize(bg,0));
    vec2 aperture=vec2(textureSize(ink,0));
    vec4 layers=vec4(0.);
    for (int k=0;k<127;k++){
        vec2 q=ray[k].xy+(p-.5*gate)*ray[k].z;
        layers+=textureLod(ink,q/aperture,focus);
    }
    vec4 a=layers/127.;
    vec3 paper=texelFetch(bg,ivec2(p),0).rgb;
    frag=vec4(a.rgb+paper*(1.-a.a),1.);
}
