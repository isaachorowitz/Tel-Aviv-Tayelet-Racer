// What a person notices on a road nine metres wide. Built like wall.cpp, with this file's name.
#define main Whole
#include "drive.cpp"
#undef main
int bad=0, all=0;
template<class... A> void Say(bool good,const char* f,A... a) { ++all; bad+=!good; printf(good?"ok   ":"BAD  "); printf(f,a...); puts(""); }
struct Go { Drive d; double y,s; Go(int v): d() { d.Reach(v); y=d.Kart.Pose.P.Y; s=d.Speed(); }
    double Off(int side) { return (d.Kart.Pose.P.Y-y)*side; } double Way(int side) { return Deg*Heading(d.Kart.V)*side; } };
int main()
{
    for (int side : {-1,1})
    {
        // A slide steered outward has to stay on the road for three seconds of straight, or nobody can use it there.
        for (int v : {16,22,28}) { Go g(v); double most=0; bool held=true; for (int i=0;i<192;i++) { g.d.Frame(i<12?side:-side,true); if (i>12) held&=g.d.Kart.SlideDir!=0; most=max(most,abs(g.Off(side))); }
            Say(held && most<4.2 && g.d.Speed()>.95*g.s,"slide steered outward, %d m/s: %.1f m across the road in 3.2 s (most 4.2), held %d",v,most,held); }
        // The two keys never go down in the same instant.
        for (int gap : {-18,-6,0,6,18}) { Go g(24); int in=-1; for (int i=0;i<60;i++) { g.d.Frame(i>=max(0,gap)?side:0,i>=max(0,-gap)); if (in<0 && g.d.Kart.SlideDir!=0) in=i-abs(gap); }
            Say(in>=0 && in<=9,"slide key %+d frames from the steering: sliding %d frames after the second key (most 9)",-gap,in); }
        // ... also straight after a knock, with the slide key held on from before it.
        { Go g(24); for (int i=0;i<30;i++) g.d.Frame(side,true); g.d.Kart.CancelSlide(); for (int i=0;i<12;i++) g.d.Frame(0,true); int in=-1; for (int i=0;i<90 && in<0;i++) { g.d.Frame(side,true); if (g.d.Kart.SlideDir!=0) in=i; }
            Say(in>=0 && in<=45,"slide key still held after a knock: sliding again %d frames after steering (most 45)",in); }
        // A slide is the tighter way round.
        for (int v : {20,28}) { double way[2]; for (int slide : {0,1}) { Go g(v); for (int i=0;i<90;i++) g.d.Frame(side,slide); way[slide]=g.Way(side); }
            Say(way[1]>1.15*way[0],"full steering for 1.5 s at %d m/s: %.0f deg, sliding %.0f deg (at least 1.15 times)",v,way[0],way[1]); }
        // A quarter of a second on a key is a small correction and not a trip across the road.
        for (int v : {18,29}) { Go g(v); for (int i=0;i<15;i++) g.d.Frame(side); const double turned=(g.d.Frame(),g.d.Frame(),g.d.Frame(),g.d.Frame(),g.d.Frame(),g.d.Frame(),g.Way(side)); for (int i=0;i<69;i++) g.d.Frame();
            Say(turned>1.5 && turned<6 && abs(g.Way(side))<1.5 && g.Off(side)>.4 && g.Off(side)<3,"quarter second of steering at %d m/s: turns %.1f deg (1.5 to 6), %.1f deg left after 1.25 s along the road (most 1.5), %.1f m over (.4 to 3)",v,turned,g.Way(side),g.Off(side)); }
        // Hits: what the slide had earned pays out if it is let go just after a scrape; a real crash costs it.
        for (double hit : {2.5,4.5,9.}) { Go g(26); for (int i=0;i<110;i++) g.d.Frame(i<12?side:0,true); auto& k=g.d.Kart; const V n=V(-k.V.Y,k.V.X,0).GetSafeNormal()*-side; k.Impulse(n*hit*k.T.Mass,k.Pose.P+k.V.GetSafeNormal()*.3,.16f); FHands::Release(g.d.Slide,k,float(hit),Dt);
            double won=0; for (int i=0;i<60;i++) { g.d.Frame(0,i<12); won=max(won,double(g.d.Won)); } Say(hit<6?won>0:won==0,"a %.1f m/s knock at stage 2, let go .2 s later: %.1f s of boost (%s)",hit,won,hit<6?"must pay":"must not"); }
    }
    // Sliding left and right down a straight must not beat driving it.
    { Go a(29), b(29); int n=0; double best=0; for (int i=0;i<900;i++) a.d.Frame(); for (int len : {45,75,110,150}) { Go c(29); for (int i=0;i<900;i++) { const int k=i%(2*(len+10)), h=k%(len+10), side=k<len+10?1:-1; c.d.Frame(h<10?side:h<len?-side:0,h<len); } best=max(best,c.d.Kart.Pose.P.X); }
      Say(best<a.d.Kart.Pose.P.X*1.015,"slides in turn down a straight: %.0f m against %.0f m driven straight (at most 1.5%% more)",best,a.d.Kart.Pose.P.X); }
    printf("%d of %d good\n",all-bad,all); return bad>0;
}
