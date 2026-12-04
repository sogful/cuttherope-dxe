#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <numeric>
#include <random>
#include <vector>

using color = std::array<float, 3>;
struct brush {
    int kind;
    float x, y, a, b, angle;
};
struct paint {
    color rgb;
    float alpha, gain;
};

static int width, height;
static std::vector<color> target, canvas;
static std::mt19937 rng(4301);
static float randomunit() {
    return std::generate_canonical<float, 24>(rng);
}
static float error(int i) {
    float sum = 0;
    for (int k=0; k<3; ++k) {
        float diff = target[i][k]-canvas[i][k];
        sum += diff*diff;
    }
    return sum;
}

/*//////////////////////////////////////////////////////////////////////*/

struct statistics {
    color total{}, delta{};
    float squared{}, cross{};
    int count{};
    void add(int i) {
        ++count;
        for (int k=0; k<3; ++k) {
            float base = canvas[i][k], diff = target[i][k]-base;
            total[k] += base;
            delta[k] += diff;
            squared += base*base;
            cross += base*diff;
        }
    }
    paint solve() const {
        paint p{};
        if (!count) return p;
        float var = squared, cov = cross, minimum = .04f;
        for (int k=0; k<3; ++k) {
            float base = total[k]/count, shift = delta[k]/count;
            var -= base*total[k];
            cov -= base*delta[k];
            minimum = std::max(minimum, shift>0 ? shift/std::max(.01f,255-base) : -shift/std::max(.01f,base));
        }
        p.alpha = std::round(255*std::clamp(-cov/std::max(.1f,var),std::min(1.f,minimum),1.f))/255;
        for (int k=0; k<3; ++k) {
            p.rgb[k] = std::clamp(std::round((total[k]+delta[k]/p.alpha)/count),0.f,255.f);
            float ink = p.rgb[k];
            p.gain += 2*p.alpha*ink*delta[k]-p.alpha*p.alpha*(count*ink*ink-2*ink*total[k]);
        }
        p.gain -= 2*p.alpha*cross+p.alpha*p.alpha*squared;
        return p;
    }
};

static void bounds(brush &s) {
    float c = std::abs(std::cos(s.angle)), t = std::abs(std::sin(s.angle));
    float ex = s.a*c+s.b*t, ey = s.a*t+s.b*c;
    float f = std::min({1.f,width/(2*ex),height/(2*ey)});
    s.a *= f; s.b *= f; ex *= f; ey *= f;
    s.x = std::clamp(s.x, std::min(ex,width*.5f),std::max(width-ex,width*.5f));
    s.y = std::clamp(s.y, std::min(ey,height*.5f),std::max(height-ey,height*.5f));
}
static std::array<std::array<float,2>,64> dots;
static paint sample(const brush &s) {
    float c = std::cos(s.angle), t = std::sin(s.angle);
    statistics stats;
    for (auto q : dots) {
        if (s.kind==497 && q[0]*q[0]+q[1]*q[1]>1) continue;
        int x = std::clamp(int(s.x+q[0]*s.a*c-q[1]*s.b*t),0,width-1);
        int y = std::clamp(int(s.y+q[0]*s.a*t+q[1]*s.b*c),0,height-1);
        stats.add(y*width+x);
    }
    paint p = stats.solve();
    p.gain *= s.a*s.b/16;
    return p;
}
template <typename operation> static void footprint(const brush &s, operation fn) {
    float c=std::cos(s.angle), t=std::sin(s.angle);
    float ex=std::abs(s.a*c)+std::abs(s.b*t), ey=std::abs(s.a*t)+std::abs(s.b*c);
    int left=std::max(0,int(s.x-ex)), right=std::min(width,int(s.x+ex+1));
    int first=std::max(0,int(s.y-ey)), last=std::min(height,int(s.y+ey+1));
    for (int y=first;y<last;++y) for (int x=left;x<right;++x) {
        float dx=x+.5f-s.x, dy=y+.5f-s.y;
        float u=(dx*c+dy*t)/s.a, v=(dy*c-dx*t)/s.b;
        if (s.kind==497 ? u*u+v*v<=1 : std::abs(u)<=1 && std::abs(v)<=1) fn(y*width+x);
    }
}
static void emit(const brush &s, const paint &p) {
    std::printf("%d %.6f %.6f %.6f %.6f %.6f %.0f %.0f %.0f %.0f\n",
                s.kind,s.x,s.y,s.a*2,s.b*2,s.angle*57.2957795f,p.rgb[0],p.rgb[1],p.rgb[2],255*p.alpha);
}

/*//////////////////////////////////////////////////////////////////////*/

int main(int argc,char **argv) {
    if (argc!=6) return 2;
    width=std::atoi(argv[1]); height=std::atoi(argv[2]); int limit=std::atoi(argv[3]);
    rng.seed(std::atoi(argv[4]));
    if (width<1 || height<1 || limit<1) return 2;
    int area=width*height;
    std::vector<unsigned char> rgb(area*3);
    std::ifstream input(argv[5],std::ios::binary);
    if (!input.read(reinterpret_cast<char*>(rgb.data()),rgb.size())) return 3;
    target.resize(area);
    color mean{};
    for (int i=0;i<area;++i) for (int k=0;k<3;++k) {
        target[i][k]=rgb[3*i+k]; mean[k]+=target[i][k]/area;
    }
    for (float &v : mean) v=std::round(v);
    canvas.assign(area,mean);
    emit({495,width*.5f,height*.5f,width*.5f,height*.5f,0},{mean,1,0});
    for (int i=0;i<64;++i) dots[i]={((i%8)+randomunit())*.25f-1,((i/8)+randomunit())*.25f-1};
    int nx=(width+7)/8, ny=(height+7)/8;
    std::vector<double> energy(nx*ny);
    for (int n=1;n<limit;++n) {
        if (n==1 || n%32==0) {
            std::fill(energy.begin(),energy.end(),0);
            for (int y=0;y<height;y+=2) for (int x=0;x<width;x+=2)
                energy[y/8*nx+x/8]+=error(y*width+x)+.02f;
            std::partial_sum(energy.begin(),energy.end(),energy.begin());
        }
        std::array<brush,6> winners{};
        std::array<float,6> scores{};
        auto offer=[&](brush s) {
            bounds(s);
            float gain=sample(s).gain;
            int pos=int(std::min_element(scores.begin(),scores.end())-scores.begin());
            if (gain>scores[pos]) {scores[pos]=gain; winners[pos]=s;}
        };
        float radius=std::max(1.f,std::sqrt(float(area)/(n+2)));
        for (int j=0;j<84;++j) {
            int tile=int(std::lower_bound(energy.begin(),energy.end(),randomunit()*energy.back())-energy.begin());
            float x=(tile%nx+randomunit())*8, y=(tile/nx+randomunit())*8;
            float a=std::max(.72f,radius*std::exp(randomunit()*3.9f-1.7f));
            float b=std::max(.62f,a*std::exp(randomunit()*2.7f-2.7f));
            float angle=j%4==0 ? 0 : j%4==1 ? 1.5707963f : randomunit()*3.1415927f;
            offer({j%3?497:495,x,y,a,b,angle});
        }
        for (int j=0;j<48;++j) {
            brush s=winners[j%6];
            if (!s.kind) continue;
            s.x+=(randomunit()-.5f)*std::min(s.a,s.b);
            s.y+=(randomunit()-.5f)*std::min(s.a,s.b);
            s.a*=std::exp((randomunit()-.5f)*.8f); s.b*=std::exp((randomunit()-.5f)*.8f);
            if (j%2) s.angle+=(randomunit()-.5f)*.45f;
            offer(s);
        }
        paint best{}; brush selected{};
        for (const brush &s : winners) if (s.kind) {
            statistics stats;
            footprint(s,[&](int i){stats.add(i);});
            paint p=stats.solve();
            if (p.gain>best.gain) {best=p; selected=s;}
        }
        if (!selected.kind) {
            int i=0;
            for (int j=1;j<area;++j) if (error(j)>error(i)) i=j;
            if (error(i)<1) break;
            selected={495,float(i%width)+.5f,float(i/width)+.5f,.5f,.5f,0};
            best={target[i],1,error(i)};
        }
        emit(selected,best);
        footprint(selected,[&](int i){
            for (int k=0;k<3;++k) canvas[i][k]+=(best.rgb[k]-canvas[i][k])*best.alpha;
        });
    }
}
