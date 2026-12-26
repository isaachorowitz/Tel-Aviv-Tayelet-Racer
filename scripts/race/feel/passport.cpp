// Compile the production passport, ghost and ramp rules against memory-only files.
#include "CoreMinimal.h"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <map>
#include <sstream>
#include <vector>

using TCHAR = char;
using uint32 = uint32_t;
#define TEXT(x) x
template<class A, class B> using TPair = std::pair<A,B>;
template<class T> struct TArray : std::vector<T> {
    using std::vector<T>::vector;
    int Num() const { return int(this->size()); }
    bool IsValidIndex(int i) const { return i >= 0 && i < Num(); }
    void Add(T value) { this->push_back(value); }
    void Reset() { this->clear(); }
    T& Last() { return this->back(); }
};
struct FString : std::string {
    using std::string::string;
    const char* operator*() const { return c_str(); }
    int Len() const { return int(size()); }
    void Reset() { clear(); }
    bool IsNumeric() const { return !empty() && find_first_not_of("0123456789") == npos; }
    void ParseIntoArrayWS(TArray<FString>& fields) const {
        std::istringstream input(*this);
        for (FString word; input >> word;) fields.Add(word);
    }
    template<class... T> static FString Printf(const char* fmt, T... args) {
        char buf[256];
        int n = std::snprintf(buf, sizeof(buf), fmt, args...);
        assert(n >= 0 && n < int(sizeof(buf)));
        return buf;
    }
    static FString FromInt(int i) { return Printf("%d", i); }
};
struct FPaths { static FString ProjectSavedDir() { return "memory"; } };
FString operator/(FString path, const FString& file) { path += "/"; path += file; return path; }
struct FCString {
    static int Atoi(const char* s) { return std::atoi(s); }
    static float Atof(const char* s) { return std::strtof(s, nullptr); }
};
struct FFileHelper {
    static inline std::map<std::string,FString> files;
    static inline bool writable = true;
    static bool LoadFileToString(FString& data, const char* path) {
        if (!files.count(path)) return false;
        data = files.at(path);
        return true;
    }
    static bool SaveStringToFile(const FString& data, const char* path) {
        if (writable) files[path] = data;
        return writable;
    }
};
struct FDateTime {
    static inline int date = 20261226;
    static FDateTime UtcNow() { return {}; }
    int GetYear() const { return date/10000; }
    int GetMonth() const { return date/100%100; }
    int GetDay() const { return date%100; }
    int64_t ToUnixTimestamp() const { return 20800LL*86400; }
};
struct SurveyMath : FMath {
    static float SmoothStep(float a,float b,float x) {
        float t = Clamp((x-a)/(b-a),0.f,1.f);
        return t*t*(3-2*t);
    }
};
#define FMath SurveyMath
#include "RacePassport.h"
#include "Festival.h"
#include "Field.h"
#include "DialogueMix.h"
#include "sample.inc"
#undef FMath
using namespace Race;

static void records() {
    FPassport book;
    constexpr int monday = 20800 + (7-(20800+3)%7)%7;
    for (int i=0; i<10; ++i) {
        book.Finish(i,false,90000+i,2,monday);
        assert(book.bImproved && !book.Record(i,true));
        if (i==9) assert(book.LastXP==375 && (book.Badges&1024));
        book.Finish(i,true,80000+i,1,monday);
        assert(book.bImproved && book.LastXP==175);
        book.Finish(i,true,80000+i,2,monday);
        assert(!book.bImproved && !book.bStamped && book.LastXP==100);
        book.Finish(i,false,92000,2,monday);
        assert(!book.bImproved && book.LastXP==100);
    }
    assert(book.Finishes==40 && book.Wins==10 && book.Stamps==1 && book.Weekly==1023);
    book.Paint=3; book.Outfit=1; book.Plate=2; book.bGhost=false;
    book.Save();
    FPassport saved;
    saved.Load();
    assert(saved.Style()==39 && !saved.bGhost && saved.XP==book.XP && saved.Weekly==1023);
    for (int i=0; i<10; ++i)
        assert(saved.Record(i,false)==90000+i && saved.Record(i,true)==80000+i);
    saved.Finish(-1,false,1,1,monday);
    saved.Finish(10,false,1,1,monday);
    saved.Finish(0,false,0,1,monday);
    saved.Finish(0,false,1,0,monday);
    assert(saved.Finishes==40 && !saved.Record(-1,false) && !saved.Record(10,true));
    for (int d=0; d<=10; ++d) {
        int day=monday+d, track=FPassport::Daily(day);
        saved.Finish(track,true,95000,2,day);
        assert(saved.bStamped==(d>0) && saved.Stamps==d+1);
        if (d==6) assert(saved.Weekly==1023);
        if (d==7) assert(saved.Weekly==(1<<track));
    }
    saved.Finish(FPassport::Daily(monday+9),false,1,2,monday+9);
    assert(!saved.bStamped && saved.bImproved && saved.Stamps==11);
    FFileHelper::writable=false;
    saved.Save();
    assert(!saved.bSaved);
    FFileHelper::writable=true;
    FPassport unchanged;
    unchanged.Load();
    assert(unchanged.Finishes==40);
}
static void progression() {
    FFileHelper::files.clear();
    FFileHelper::files[*FPassport::Path(1)]="3 1 1 20700 101 102 103 104 105 106 107 108";
    FPassport p;
    p.Load();
    assert(p.Level()==2 && p.Unlocked()==1 && p.Record(3,true)==108 && !p.Record(4,false));
    p.RestoreClub(20);
    assert(p.XP==300);
    p.RestoreClub(80);
    FPassport q;
    q.Load();
    assert(q.XP==750 && q.Unlocked()==3 && q.Record(0,false)==101);
    q.Finish(1,false,120000,2,20800,4,1);
    assert(q.LastXP==350);
    q.Finish(1,false,120000,2,20800,4,1);
    assert(q.LastXP==100);
    q.Finish(1,false,120000,2,20800,8,2);
    assert(q.LastXP==350 && q.Festivals==3 && q.Badges==12);
    q.Save();
    FPassport r;
    r.Load();
    r.Finish(1,false,120000,2,20800,12,2);
    assert(r.LastXP==100);
    for (auto date : {20271224,20280101}) { FDateTime::date=date; assert(FPassport::Event()==1); }
    FDateTime::date=20280102; assert(FPassport::Event()==0);
    FFileHelper::files[*FPassport::Path()]="5 4 3 2";
    FPassport broken;
    broken.Load();
    assert(!broken.Finishes && !broken.XP);
}
int main() {
    FDriverBonus bonus;
    bonus.bJump = bonus.bLane = bonus.bTrick = bonus.bPad[0] = bonus.bPad[1] = true;
    bonus.Air = bonus.High = bonus.LineTime = bonus.Draft = bonus.Gaps[2] = 1;
    bonus.Passed = 256; bonus.Traffic = 3; bonus.Cooldown = 2;
    bonus.Recover();
    assert(!bonus.bJump && !bonus.bTrick && !bonus.bLane && !bonus.bPad[0] && !bonus.bPad[1]);
    assert(!bonus.Air && !bonus.High && !bonus.LineTime && !bonus.Draft && !bonus.Gaps[2]);
    assert(bonus.Passed == 256 && bonus.Traffic == 3 && bonus.Cooldown == 2);
    FDialogueMix mix;
    mix.Speak(4); mix.Step(1); mix.Speak(1);
    assert(std::abs(mix.Gain(.75f) - .165f) < 1e-6f);
    mix.Step(2);
    assert(mix.Gain(.85f) < .2f && mix.Gain(0) == 0);
    mix.Step(1);
    assert(mix.Gain(.85f) == .85f);
    struct Box { float Along, Back; double P; };
    TArray<Box> boxes{{130,0,0}, {130,0,2.3}, {150,0,1.2}};
    FCoolerPass driver, next;
    auto distance = [](double x) { return (x - 1.2) * (x - 1.2); };
    assert(driver.Pick(boxes,129,1.3,distance) == 1);
    boxes[1].Back = 5;
    assert(driver.Pick(boxes,130,1.3,distance) == -1);
    assert(next.Pick(boxes,130,1.3,distance) == 0);
    assert(driver.Pick(boxes,150,1.3,distance) == 2);
    records();
    progression();
    int samples=0;
    for (int i=0; i<FPassport::Count; ++i) {
        FCourse c;
        int n;
        assert(std::cin >> c.Id >> n);
        for (int j=0; j<n; ++j) {
            float x,y,z,w,o,v;
            assert(std::cin >> x >> y >> z >> w >> o >> v);
            assert(w-std::abs(o)>1 && v>0);
            FVector p(x,y,z);
            if (j) {
                float step=(p-c.C.Last()).Size();
                assert(step>.01f && step<4);
                c.Length+=step;
            }
            c.C.Add(p); c.S.Add(c.Length); c.Half.Add(w); c.Line.Add(o); c.Speed.Add(v);
        }
        samples+=n;
        float a=FRamp::Find(c,0), b=FRamp::Find(c,1);
        assert(a>60 && b>a+35 && b<c.Length-100);
        for (float lip : {a,b}) {
            assert(!Quiet(c,lip) && !FBypass::For(c).Inside(lip,FBypass::For(c).Center));
            assert(c.At(lip).Dir.Size()>.99 && c.At(lip).Half>2);
        }
        FFestival f;
        FFestival::SaveRun({{0,8,0},{90,c.Length-.5f,1}},i,true,8);
        f.LoadRun(i,false,c.Length);
        assert(!f.Target.Num());
        f.LoadRun(i,true,c.Length);
        assert(f.Target.Num()==2 && f.GhostRacer==8);
        f.Reset();
        FFestival::SaveRun({{1,8,0},{1,10,1}},i,true,8);
        f.LoadRun(i,true,c.Length);
        assert(!f.Target.Num());
        std::cout << c.Id << " lips " << a << ", " << b << '\n';
    }
    std::cout << samples << " samples, 20 records, progression, stamps, saves and ghosts passed\n";
}
