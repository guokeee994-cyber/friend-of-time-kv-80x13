#version 430
uniform sampler2D source;
uniform vec2 stepUV;
in vec2 uv;
out vec4 pixel;
void main(){
    vec4 center=texture(source,uv);
    float r=abs(center.a);
    float stride=max(1.,r/10.);
    float sigma=max(.45,.445*r/stride);
    float sum=1.;
    vec3 rgb=center.rgb;
    for (int k=1;k<12;k++){
        float a=exp(-.5*k*k/(sigma*sigma));
        if (a<.003)break;
        rgb+=a*(texture(source,uv+k*stride*stepUV).rgb+texture(source,uv-k*stride*stepUV).rgb);
        sum+=a*2.;
    }
    pixel=vec4(rgb/sum,center.a);
}
