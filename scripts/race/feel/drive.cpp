#include "Hands.h"
#include <cstdio>
#include <cstdlib>
#include <vector>
using namespace Race;
using namespace std;
using V = FVector;
constexpr double Deg = 180./3.141592653589793;
constexpr float Dt = 1.f/60;
double Heading(V a) { return atan2(a.Y,a.X); }
double Turn(V a,V b) { return remainder(Heading(b)-Heading(a),2*3.141592653589793); }

struct Spot
{
    V P, Dir{1,0,0}, Right{0,1,0};
    double Half=1e6, Line=0, Speed=31, Along=0;
    bool Road=true;
};
struct Course
{
    vector<Spot> Points;
    double Length=0;
    explicit Course(int n): Points(n)
    {
        for (int i=0;i<n;i++)
        {
            auto& x=Points[i]; int road;
            if (scanf("%lf%lf%lf%lf%lf%lf%d",&x.P.X,&x.P.Y,&x.P.Z,&x.Half,&x.Line,&x.Speed,&road)!=7) abort();
            x.Road=road;
            if (i) Length+=(x.P-Points[i-1].P).Size();
            x.Along=Length;
        }
        for (int i=0;i<n;i++)
            Points[i].Dir=(Points[min(i+1,n-1)].P-Points[max(i-1,0)].P).GetSafeNormal();
    }
    Spot At(double s) const
    {
        s=clamp(s,0.,Length-.01);
        int i=int(s/Length*(Points.size()-1));
        bool road=Points[i].Road;
        while (i>0 && Points[i].Along>s) --i;
        while (Points[i+1].Along<=s) ++i;
        auto& a=Points[i]; auto& b=Points[i+1];
        double t=(s-a.Along)/max(.01,b.Along-a.Along);
        Spot x;
        x.Along=s; x.Road=road;
        x.P=FMath::Lerp(a.P,b.P,t); x.Dir=FMath::Lerp(a.Dir,b.Dir,t).GetSafeNormal();
        x.Right=V(-x.Dir.Y,x.Dir.X,0).GetSafeNormal();
        x.Line=FMath::Lerp(a.Line,b.Line,t); x.Half=FMath::Lerp(a.Half,b.Half,t);
        x.Speed=FMath::Lerp(a.Speed,b.Speed,t);
        return x;
    }
    Spot Near(V p,double hint) const
    {
        double best=1e18, s=hint;
        int last=int(Points.size())-1;
        double pitch=Length/last;
        int end=min(last,int((hint+26)/pitch)+1);
        for (int i=max(0,int((hint-26)/pitch));i<end;i++)
        {
            auto& a=Points[i]; auto& b=Points[i+1];
            V d=b.P-a.P, q=p-a.P; d.Z=q.Z=0;
            double t=clamp(V::DotProduct(q,d)/max(1.e-6,d.SizeSquared()),0.,1.);
            double e=(q-d*t).SizeSquared();
            if (e<best) { best=e; s=FMath::Lerp(a.Along,b.Along,t); }
        }
        return At(s);
    }
};

struct Drive
{
    FKartSim Kart;
    FHands Hands;
    float Slide=0, Bump=0, Won=0;
    const Course* Track;
    Spot X;
    bool Touch=false;
    Drive(bool arcade=true,const Course* track=nullptr): Track(track)
    {
        if (arcade)
        {
#include "arcade.inc"
        }
        if (Track) X=Track->At(8);
        Kart.Place(X.P,Heading(X.Dir));
    }
    double Speed() const { return Kart.V.Size2D(); }
    double Slip() const { return Deg*Turn(Kart.V,Kart.Pose.Q.GetForwardVector()); }

    // RaceMode::Fence. Count contact even if the kart is already moving away.
    void Fence()
    {
        auto& s=Kart;
        float deep=0, sign=0; V at;
        for (V l : {V(.80,.60,0), V(.80,-.60,0), V(-.68,.64,0), V(-.68,-.64,0)})
        {
            V p=s.Pose.P+s.Pose.Q.RotateVector(l);
            float d=V::DotProduct(p-X.P,X.Right);
            if (abs(d)-X.Half>deep) { deep=abs(d)-X.Half; sign=FMath::Sign(d); at=p; }
        }
        if (deep<=0) return;
        Touch=true;
        V n=X.Right*-sign; s.Pose.P+=n*deep;
        double into=V::DotProduct(s.V+V::CrossProduct(s.W,at-s.Pose.P),n);
        if (into>=0) return;
        V t=s.V-n*V::DotProduct(s.V,n);
        s.Impulse(-n*into*1.18*s.T.Mass*.80-t.GetSafeNormal()*min(t.Size()*.5,-into*.16)*s.T.Mass,at,.16f);
        if (-into>1.2) Bump=max(Bump,float(-into));
    }
    void Frame(int key=0,bool hand=false,int gas=1,int brake=0,bool originalKeys=false)
    {
        const float previous=Hands.Wheel;
        auto in=Hands.Read({float(key),0,float(gas),float(brake),hand},Kart,Dt);
        // Replay the pre-24a92c8 digital ramp against today's physics too.
        // Only the non-slide wind-on rate changed for Simulation.
        if (originalKeys && key && !hand && key*previous>=0)
        {
            float quick=clamp((Kart.Forward()-6.f)/16.f,0.f,1.f);
            float want=key*FMath::Lerp(1.f,.62f,quick);
            float step=FMath::Lerp(3.4f,1.7f,quick)*Dt;
            in.Steer=Hands.Wheel=previous+clamp(want-previous,-step,step);
        }
        in.Road=Kart.V.Size2D()>2 ? float(Turn(Kart.V,X.Dir)) : 0.f;
        Bump=0; Touch=false;
        for (int tick=0;tick<2;tick++)
        {
            FContact c[4];
            // Survey tangent plane, as in the game's fallback for a missed mesh trace.
            V n=V::CrossProduct(X.Dir,X.Right).GetSafeNormal();
            V up=Kart.Pose.Q.GetUpVector(), from=Kart.Pose.P;
            for (int i=0;i<4;i++)
            {
                V m=from+Kart.Pose.Q.RotateVector(Kart.Mount(i)+V(0,0,.10));
                V g=m-n*V::DotProduct(m-X.P,n);
                double down=V::DotProduct(m-g,up);
                c[i]={down<.85 && down>-.6,g,n,X.Road?ESurface::Asphalt:ESurface::Paving};
            }
            Kart.Step(Dt*.25f,in,c); Kart.Step(Dt*.25f,in,c); Kart.Last.P=from;
            if (!isfinite(Kart.Pose.P.Size()+Kart.V.Size()+Kart.W.Size()+Kart.Boost)) abort();
            if (Track) X=Track->Near(Kart.Pose.P,X.Along);
            Fence();
        }
        Won=Hands.Release(Slide,Kart,Bump,Dt);
        if (Won>0) Kart.Boost=max(Kart.Boost,Won);
    }
    void Reach(double speed) { for (int i=0;i<900 && Speed()<speed;i++) Frame(); }
};

// A recovered kart must behave like a new placement before the next tire
// sample. Items and landing rewards read Airborne(), even between steps.
bool Recovery()
{
    for (bool arcade : {false,true})
    {
        Drive d(arcade);
        d.Reach(16);
        d.Frame(1,true);
        auto& k=d.Kart;
        if (k.Airborne() || k.Rpm<3000) return false;
        k.Place(V(8,2,1),.3f);
        if (!k.Airborne() || k.Rpm!=0 || k.Accel!=0 || k.SlideDir || k.Boost) return false;
        for (const auto& wheel : k.Wheel)
            if (wheel.Spin || wheel.Drop || wheel.Steer || wheel.Slip || wheel.Side || wheel.Load) return false;
    }
    return true;
}

void Simulation(const char* file,bool originalKeys)
{
    FILE* out=fopen(file,"wb");
    if (!out) abort();
    for (int side : {-1,1}) for (bool slide : {false,true})
    {
        Drive d(false); auto& k=d.Kart;
        for (int i=0;i<900;i++)
        {
            if (i==690) k.Impulse(V(-400,300*side,0),k.Pose.P+V(.35,0,0),.2f);
            d.Frame(i<420?0:i<530?side:i<550?-side:0,slide && i>=420 && i<550,i<760,i>=760,originalKeys);
            auto& p=k.Pose;
            double state[]={p.P.X,p.P.Y,p.P.Z,p.Q.X,p.Q.Y,p.Q.Z,p.Q.W,k.V.X,k.V.Y,k.V.Z,
                            k.W.X,k.W.Y,k.W.Z,k.SteerAngle,k.Boost,d.Slide,d.Won,d.Hands.Wheel};
            if (fwrite(state,sizeof(state),1,out)!=1) abort();
        }
    }
    if (fclose(out)) abort();
}

void Trace(const char* name,int speed,int side,int duration,Drive d,int key,bool slide,int frames)
{
    V start=d.Kart.V;
    for (int i=0;i<frames;i++)
    {
        int steer=i<duration ? side : key;
        d.Frame(steer,slide && (i<duration || key!=0 || duration==0),duration>=0,duration<0);
        printf("%s %d %d %d %d %.7g %.7g %.7g %.7g %.7g %.7g %.7g\n",name,speed,side,duration,i,
               d.Speed(),side*d.Slip(),side*d.Kart.W.Z*Deg,side*Turn(start,d.Kart.V)*Deg,
               d.Won,d.Kart.Boost,d.Kart.Forward());
    }
}

void Pad()
{
    Trace("launch",0,1,0,Drive(),0,false,900);
    for (int v : {10,16,22,26,29})
    {
        Drive d; d.Reach(v);
        for (int side : {-1,1})
        {
            Trace("hold",v,side,204,d,0,true,300);
            if (v==16 || v==22 || v==29)
            {
                Trace("wide",v,side,54,d,-side,true,114);
                // Same slide button, no directional input after turn-in.
                Drive neutral=d;
                for (int i=0;i<54;i++) neutral.Frame(side,true);
                Trace("neutral",v,side,0,neutral,0,true,60);
            }
            if (v==22)
                for (int n : {12,63,78,120,135,186,201}) Trace("boost",v,side,n,d,0,true,n+240);
            if (v==29)
            {
                Drive top=d;
                for (int i=0;i<360;i++) top.Frame();
                Trace("tap",v,side,6,top,0,false,66);
                Trace("lock",v,side,120,top,0,false,180);
            }
        }
        if (v==26)
        {
            Trace("stop",v,1,-1,d,0,false,240);
            Drive n=d;
            n.Kart.Impulse(V(-4,3,0)*n.Kart.T.Mass,n.Kart.Pose.P+V(.32,0,0),.16f);
            Trace("nudge",v,1,0,n,0,false,180);
            d.X.Right=V(-.259,.966,0).GetSafeNormal(); d.X.P=d.Kart.Pose.P+d.X.Right*2.;
            d.X.Half=3.;
            Trace("scrape",v,1,0,d,0,false,180);
        }
    }
}

struct Keys { int steer=0; bool slide=false; int gas=1, brake=0; };
void Lap(const Course& c,int seed,bool slides)
{
    Drive d(true,&c);
    Keys delay[12], want;
    int cool=0, held=0, direction=0, last=-100, touches=0, rub=0, requests=0, awards=0;
    uint32_t rng=seed;
    double nextSlide=0;
    int stuck=0, wrong=0, resets=0;
    for (int i=0;i<60*300;i++)
    {
        if (i%4==0)
        {
            rng=rng*1664525u+1013904223u;
            double noise=(double(rng)/4294967296.-.5)*.34;
            double v=d.Speed(), s=d.X.Along, look=5.+v*.63;
            auto aim=c.At(s+look), exit=c.At(s+look+v*.64);
            V target=aim.P+aim.Right*(aim.Line*.65+noise);
            V forward=d.Kart.Pose.Q.GetForwardVector();
            V travel=v>5?d.Kart.V.GetSafeNormal():forward;
            double error=Turn(travel,target-d.Kart.Pose.P)-.28*d.Kart.W.Z;
            double bend=Turn(c.At(s+v*.20).Dir,exit.Dir);
            want.steer=abs(error)>.055 ? FMath::Sign(error) : 0;
            cool=max(0,cool-4);
            if (slides && !held && !cool && s>=nextSlide && v>13 && abs(bend)>.45 && bend*error>0)
            {
                // One attempt per bend, even if a scrape leaves us facing it again.
                nextSlide=s+max(30.,v*1.5);
                direction=FMath::Sign(bend); held=4; ++requests;
            }
            else if (held) held+=4;
            if (held && ((held>=54 && bend*direction<.14) || error*direction<-.32 || v<8 || held>192))
            { held=0; cool=24; }
            want.slide=held>0;
            if (held && held<=16) want.steer=direction;
            double limit=32;
            for (double t : {.2,.5,.8,1.1})
            {
                double advised=c.At(s+v*t).Speed;
                limit=min(limit,advised+max(0.,t-.35)*7.);
            }
            want.gas=v<limit+.6; want.brake=v>limit+2.;
        }
        auto k=delay[i%12]; delay[i%12]=want;
        d.Frame(k.steer,k.slide,k.gas,k.brake);
        // Match the player recovery timers. In a solo run the center is free.
        bool over=d.Kart.Pose.Q.GetUpVector().Z<.35;
        bool backward=V::DotProduct(d.Kart.Pose.Q.GetForwardVector(),d.X.Dir)<-.35 &&
                      V::DotProduct(d.Kart.V,d.X.Dir)<-1.5;
        stuck=d.Speed()<1.3 && (k.gas || over) ? stuck+1 : max(0,stuck-2);
        wrong=backward ? wrong+1 : max(0,wrong-3);
        if (stuck>(over?72:210) || wrong>360)
        {
            d.X=c.At(max(4.,d.X.Along-1));
            d.Kart.Place(d.X.P,Heading(d.X.Dir)); d.Kart.V=d.X.Dir*5;
            stuck=wrong=0; ++resets;
        }
        if (d.Touch) { if (i-last>15) ++touches; last=i; ++rub; }
        if (d.Won>0) ++awards;
        if (d.X.Along>=c.Length-26 || i==60*300-1)
        {
            printf("lap %d %d %.5f %d %d %d %d %.3f %d\n",seed,slides,(i+1)/60.,touches,rub,requests,awards,d.X.Along,resets);
            return;
        }
    }
}

int main(int argc,char** argv)
{
    if (argc!=2 && argc!=3) return 1;
    if (!Recovery()) { fprintf(stderr,"Stale kart state after recovery\n"); return 1; }
    Simulation(argv[1],false);
    if (argc==3) Simulation(argv[2],true);
    Pad();
    int n;
    while (scanf("%d",&n)==1)
    {
        Course c(n);
        for (int seed : {17,83,293}) for (bool slide : {false,true}) Lap(c,seed,slide);
    }
    return 0;
}
