#version 410 core
uniform sampler2D sheet;
uniform ivec2 axis;
uniform vec3 invScale;
out vec4 pixel;
float lanczos(float x) {
    float a = abs(x)*3.14159265359;
    if (a < 0.0008) return 1.;
    if (a >= 9.42477796) return 0.;
    return 3.*sin(a)*sin(a/3.)/(a*a);
}
void main() {
    ivec2 dest=ivec2(gl_FragCoord.xy);
    ivec2 size=textureSize(sheet,0);
    float middle=.5*float(dot(vec2(size)-1.,vec2(axis)));
    float d=dot(vec2(dest),vec2(axis))-middle;
    // Integrate the footprint during a short exposure with Gauss quadrature.
    vec3 p=vec3(middle)+d*invScale;
    int ref=int(floor(p.y));
    ivec2 off=dest-axis*int(dot(vec2(dest),vec2(axis)));
    vec3 sum=vec3(0.);
    float w=0.;
    for(int i=-3;i<=4;++i) {
        int index=ref+i;
        vec3 x=p-float(index);
        float weight=5.*(lanczos(x.x)+lanczos(x.z))+8.*lanczos(x.y);
        ivec2 q=clamp(off+axis*index,ivec2(0),size-1);
        sum+=texelFetch(sheet,q,0).rgb*weight;
        w+=weight;
    }
    pixel=vec4(axis.y==1?(sum/w).bgr:(sum/w),1.);
}
