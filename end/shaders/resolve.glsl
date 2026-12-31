#version 410 core
uniform sampler2D ground;
uniform sampler2D nativeArt;
uniform sampler2D contact;
uniform sampler2D wet;
uniform float frame;
in vec2 uv;
out vec4 pixel;
void main(){
    vec2 q=texture(contact,uv).xy;
    float t=smoothstep(q.x,q.x+q.y,frame);
    ivec2 xy=ivec2(gl_FragCoord.xy);
    vec3 clean=texelFetch(ground,xy,0).rgb;
    vec3 orig=texelFetch(nativeArt,xy,0).rgb;
    vec3 reg=mix(clean,orig,t);
    if(frame<315.) {
        vec4 soft=texelFetch(wet,xy,0);
        float w=(1.-smoothstep(310.,315.,frame))*(1.-smoothstep(.983,1.,soft.a));
        w*=1.-smoothstep(.008,.027,length(reg-clean));
        reg=mix(reg,soft.rgb,w);
    }
    pixel=vec4(reg,1.);
}
