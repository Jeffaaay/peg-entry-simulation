#version 330 core
// Orthographic macro view. All dimensions and positions are in millimetres.
// The ray hits the exact square boxes. Edge highlights and markings are cosmetic.
uniform vec3 peg;  // x, y, depth below rim
uniform vec2 size;
uniform float zoom;
out vec4 outColor;

float sat(float x) {return clamp(x,0.,1.);}
float sq(float x) {return x*x;}
float gaussian(float x) {return exp(-x*x);}
float hash(vec2 p) {
    vec3 a=fract(p.xyx*vec3(.1031,.1030,.0973));
    a+=dot(a,a.yzx+33.33);
    return fract((a.x+a.y)*a.z);
}
float noise(vec2 p) {
    vec2 i=floor(p), f=fract(p);
    f=f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),
               mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);
}
float grain(vec2 p) {
    return .036*(noise(p*vec2(2.,94.))-.5)
          +.028*(noise(p*vec2(.35,34.))-.5)
          +.05*(hash(floor(p*150.))-.5);
}
float square(vec2 p) {return max(abs(p.x),abs(p.y));}
float edge(float x, float w) {return 1.-smoothstep(w-.011,w+.011,abs(x));}

// Machined aluminium, with the rim at z = 0. Etching stays flush with the surface.
vec3 plate(vec2 p) {
    float r=length(p), d=square(p)-3.;
    vec2 q=p-peg.xy;
    float h=max(0.,-peg.z);
    float shadow=1.;
    // Integrate the occlusion of a broad key light by the moving peg.
    for(int i=0;i<9;i++) {
        vec2 l=vec2(-.54,.47)+vec2(float(i%3)-1.,float(i/3)-1.)*.21;
        vec2 a=(-vec2(2.)-q)/l, b=(vec2(2.)-q)/l;
        vec2 lo=min(a,b),hi=max(a,b);
        float z=max(max(lo.x,lo.y),h);
        float f=min(min(hi.x,hi.y),12.-peg.z);
        shadow-=.042*smoothstep(-.38,.38,f-z);
    }
    float ao=length(vec3(max(abs(q)-2.,0.),h));
    shadow*=.42+.58*(1.-exp(-1.8*ao));
    float u=.34+.27*gaussian((p.y-.6*p.x-2.8)*.17)
               +.12*gaussian((p.x+.32*p.y+4.)*.28)
               -.17*smoothstep(4.,13.,r);
    u+=grain(p)+.035*(noise(p*vec2(.07,.8))-.5);
    vec3 c=vec3(.69,.83,.97)*u;
    c+=vec3(.18,.06,.0)*exp(-ao*.86)*.7;
    // Fine engraved registration lines and an index at each axis.
    float ring=abs(r-5.15), a=atan(p.y,p.x);
    float tick=abs(fract(a*80./6.283185+.5)-.5);
    float major=abs(fract(a*8./6.283185+.5)-.5);
    float ticks=(1.-smoothstep(.023,.080,tick))*smoothstep(5.3,5.32,r)
                *(1.-smoothstep(5.47,5.50,r));
    ticks+=edge(major,.005)*smoothstep(5.28,5.31,r)*(1.-smoothstep(5.71,5.74,r));
    float axes=edge(min(abs(p.x),abs(p.y)),.022)*smoothstep(3.25,3.3,r)*(1.-smoothstep(4.85,4.9,r));
    c+=vec3(.12)*edge(r-5.18,.013);
    c*=1.-.37*sat(edge(ring,.017)+ticks+axes);
    c+=vec3(.15,.28,.34)*edge(d-.29,.018);
    c*=1.-.32*edge(d-.245,.021);
    // Polished lip.
    float b=max(abs(p.x),abs(p.y))==abs(p.x)?-sign(p.x):sign(p.y);
    c=mix(c,vec3(.76,.86,.99)*(.55-.28*b)+.1*gaussian((d-.05)*34.),
          1.-smoothstep(.085,.105,d));
    c+=vec3(.36)*edge(d-.10,.015);
    return c*shadow;
}
vec3 wall(vec3 p) {
    float d=-p.z;
    bool side=abs(p.x)>abs(p.y);
    vec2 uv=vec2(side?p.y:p.x,d);
    float light=(side?.32:.22)*exp(-d*.42)+.057;
    light*=.7+.3*smoothstep(0.,1.,3.-abs(uv.x));
    float ao=length(vec3(max(abs(p.xy-peg.xy)-2.,0.),max(-peg.z-p.z,0.)));
    vec3 c=vec3(.6,.79,1.)*(light+grain(uv)*.55);
    c+=.11*vec3(1.,.46,.10)*exp(-ao*.62);
    c*=.49+.51*smoothstep(.0,1.7,ao);
    return c+.28*exp(-d*26.);
}
vec3 brass(vec3 p,vec3 n) {
    vec3 q=p-vec3(peg.xy,6.-peg.z);
    bool front=n.y<-.5, top=n.z>.5;
    float u=front?q.x:q.y, h=q.z+6.;
    float nearest=min(2.-abs(u),min(h,12.-h));
    float v=front?.69+.28*gaussian((u+.65)*.83)-.21*gaussian((u-1.62)*2.)
                 :.43+.33*gaussian((u-1.2)*1.1)-.15*gaussian((u+1.5)*2.6);
    v+=.115*cos(.63*h+.6*u)+.085*gaussian((h-2.7-.34*u)*1.3);
    v+=grain(vec2(u,h))+.038*(noise(vec2(44.*u,h*.3))-.5);
    vec3 c=vec3(1.13,.64,.174)*v+vec3(.1,.045,.026);
    c+=vec3(.62,.64,.54)*smoothstep(.74,1.13,v);
    c+=vec3(.27,.32,.35)*gaussian((u+1.80)*9.);
    if(top) {
        nearest=2.-square(q.xy);
        c=vec3(1.,.78,.4)+grain(q.xy)+.06*(q.x-q.y);
        float target=abs(length(q.xy)-.72);
        c*=1.-.35*max(edge(target,.025),edge(min(abs(q.x),abs(q.y)),.022)*(1.-step(1.,square(q.xy))));
    } else {
        // Millimetre graduations on one face, half-millimetre ticks in between.
        float k=abs(fract(h+.5)-.5);
        float j=abs(fract(h*2.+.5)-.5);
        float slot=smoothstep(-1.68,-1.65,u)*(1.-smoothstep(-1.02,-.99,u));
        float mark=slot*max(edge(k,.032),edge(j,.044)*(1.-smoothstep(-1.39,-1.36,u)));
        if(front && h>.3 && h<11.7) c*=1.-.74*mark;
        // Double fiducial at the depth threshold.
        float band=max(edge(h-3.5,.062),edge(h-3.32,.023));
        c=mix(c,vec3(.14,.087,.047),.9*band);
        c+=vec3(.31,.21,.12)*edge(h-3.58,.022);
    }
    float bevel=1.-smoothstep(.035,.091,nearest);
    c=mix(c,vec3(1.,.83,.51)*(.9+.13*sin(2.*h+u)),.85*bevel);
    c+=vec3(.32,.28,.19)*gaussian((nearest-.04)*55.);
    c*=1.-.15*edge(nearest-.092,.017);
    // Grounding, ambient occlusion and cool light reflected from the fixture.
    float d=max(0.,3.-square(p.xy));
    float z=max(0.,p.z);
    c*=.50+.50*(1.-exp(-1.6*length(vec2(z,d))));
    c+=vec3(.035,.055,.10)*gaussian((p.z-.72)*1.2);
    return c*mix(.24,1.,exp(-max(0.,-p.z)*1.25));
}
vec3 trace(vec2 pixel) {
    vec2 uv=(pixel-size*vec2(.5,.635))/zoom;
    vec3 eye=normalize(vec3(.68,-1.,1.19));
    vec3 right=normalize(vec3(-eye.y,eye.x,0.)), up=cross(eye,right);
    vec3 origin=right*uv.x-up*uv.y+eye*45.;
    vec3 dir=-eye;
    float t=-origin.z/dir.z;
    vec3 rim=origin+dir*t;
    bool inside=square(rim.xy)<3.;
    if(inside) {
        vec2 wallTime=(sign(dir.xy)*3.-origin.xy)/dir.xy;
        t=min(wallTime.x,wallTime.y);
    }
    vec3 C=vec3(peg.xy,6.-peg.z), B=vec3(2.,2.,6.);
    vec3 rel=origin-C;
    vec3 t0=(-B-rel)/dir, t1=(B-rel)/dir;
    vec3 lo=min(t0,t1), hi=max(t0,t1);
    float enter=max(max(lo.x,lo.y),lo.z), leave=min(min(hi.x,hi.y),hi.z);
    vec3 n=-sign(dir)*step(vec3(enter),lo);
    vec3 hit=origin+dir*t;
    if(enter<leave && enter<t) return brass(origin+dir*enter,n);
    if(inside) return hit.z< -8.?vec3(.026,.038,.052):wall(hit);
    return plate(rim.xy);
}
void main() {
    vec3 col=vec3(0.);
    for(int i=0;i<4;i++) {
        vec2 offset=vec2(float(i%2),float(i/2))*.5-.25;
        col+=trace(gl_FragCoord.xy+offset)*.25;
    }
    vec2 uv=gl_FragCoord.xy/size;
    col*=1.-.32*dot(uv-.5,uv-.5);
    outColor=vec4(col,1.);
}
