#pragma once
// Standalone subset for the driving tests. Same axes and quaternion order as the game.
#include <algorithm>
#include <cmath>
#include <cstdint>
using uint8 = uint8_t;
using int32 = int32_t;
constexpr float PI = 3.14159265358979323846f;
constexpr float UE_PI = PI, KINDA_SMALL_NUMBER = 1.e-4f, SMALL_NUMBER = 1.e-8f;

struct FMath
{
    template<class T> static T Abs(T x) { return std::abs(x); }
    template<class T> static T Square(T x) { return x*x; }
    template<class T> static T Sign(T x) { return (x > 0) - (x < 0); }
    template<class T, class U> static auto Min(T x, U y) { return x < y ? x : y; }
    template<class T, class U> static auto Max(T x, U y) { return x > y ? x : y; }
    template<class T, class U, class V> static auto Clamp(T x, U a, V b) { return Max(a, Min(x,b)); }
    template<class T, class U, class V> static auto Lerp(T a, U b, V t) { return a+(b-a)*t; }
    template<class T> static T DegreesToRadians(T x) { return x * (3.141592653589793/180); }
    template<class T> static T RadiansToDegrees(T x) { return x * (180/3.141592653589793); }
    template<class T> static bool IsNearlyZero(T x, T eps=1.e-8) { return Abs(x)<=eps; }
    template<class T> static T FInterpTo(T a,T b,T dt,T rate) { return rate<=0 || Square(b-a)<1.e-8 ? b : Lerp(a,b,Clamp(dt*rate,T(0),T(1))); }
    template<class T> static T FInterpConstantTo(T a,T b,T dt,T rate) { return a+Clamp(b-a,-dt*rate,dt*rate); }
#define MATH_FN(Name,fn) template<class... T> static auto Name(T... x) { return std::fn(x...); }
    MATH_FN(Sin,sin) MATH_FN(Cos,cos) MATH_FN(Tan,tan) MATH_FN(Atan,atan)
    MATH_FN(Atan2,atan2) MATH_FN(Asin,asin) MATH_FN(Acos,acos) MATH_FN(Sqrt,sqrt)
    MATH_FN(Fmod,fmod) MATH_FN(Pow,pow) MATH_FN(Exp,exp) MATH_FN(IsFinite,isfinite)
#undef MATH_FN
};

struct FVector
{
    double X=0,Y=0,Z=0;
    static const FVector ZeroVector, UpVector, ForwardVector, RightVector;
    FVector() = default;
    FVector(double x,double y,double z): X(x),Y(y),Z(z) {}
    FVector operator-() const { return {-X,-Y,-Z}; }
    FVector operator+(FVector b) const { return {X+b.X,Y+b.Y,Z+b.Z}; }
    FVector operator-(FVector b) const { return {X-b.X,Y-b.Y,Z-b.Z}; }
    FVector operator*(FVector b) const { return {X*b.X,Y*b.Y,Z*b.Z}; }
    FVector operator/(FVector b) const { return {X/b.X,Y/b.Y,Z/b.Z}; }
    FVector operator*(double s) const { return {X*s,Y*s,Z*s}; }
    friend FVector operator*(double s,FVector a) { return a*s; }
    FVector operator/(double s) const { return *this*(1./s); }
    FVector& operator+=(FVector b) { return *this=*this+b; }
    FVector& operator-=(FVector b) { return *this=*this-b; }
    FVector& operator*=(double s) { return *this=*this*s; }
    static double DotProduct(FVector a,FVector b) { return a.X*b.X+a.Y*b.Y+a.Z*b.Z; }
    static FVector CrossProduct(FVector a,FVector b) { return {a.Y*b.Z-a.Z*b.Y,a.Z*b.X-a.X*b.Z,a.X*b.Y-a.Y*b.X}; }
    double SizeSquared() const { return DotProduct(*this,*this); }
    double Size() const { return sqrt(SizeSquared()); }
    double SizeSquared2D() const { return X*X+Y*Y; }
    double Size2D() const { return sqrt(SizeSquared2D()); }
    FVector GetSafeNormal(double eps=1.e-8) const { return SizeSquared()<eps ? ZeroVector : *this/Size(); }
    FVector GetSafeNormal2D() const { return FVector(X,Y,0).GetSafeNormal(); }
    FVector GetClampedToMaxSize(double m) const { return SizeSquared()>m*m ? GetSafeNormal()*m : *this; }
};
inline const FVector FVector::ZeroVector{}, FVector::UpVector{0,0,1}, FVector::ForwardVector{1,0,0}, FVector::RightVector{0,1,0};

struct FQuat
{
    double X,Y,Z,W;
    static const FQuat Identity;
    FQuat(double x,double y,double z,double w): X(x),Y(y),Z(z),W(w) {}
    FQuat(FVector a,double angle): FQuat(a.X*sin(.5*angle),a.Y*sin(.5*angle),a.Z*sin(.5*angle),cos(.5*angle)) {}
    static FQuat Parts(FVector a,double w) { return {a.X,a.Y,a.Z,w}; }
    FVector Axis() const { return {X,Y,Z}; }
    FQuat operator+(FQuat b) const { return Parts(Axis()+b.Axis(),W+b.W); }
    FQuat operator*(FQuat b) const { return Parts(Axis()*b.W+b.Axis()*W+FVector::CrossProduct(Axis(),b.Axis()),W*b.W-FVector::DotProduct(Axis(),b.Axis())); }
    void Normalize() { double k=1./sqrt(Axis().SizeSquared()+W*W); X*=k; Y*=k; Z*=k; W*=k; }
    FVector RotateVector(FVector v) const { auto t=2.*FVector::CrossProduct(Axis(),v); return v+W*t+FVector::CrossProduct(Axis(),t); }
    FVector UnrotateVector(FVector v) const { return Parts(-Axis(),W).RotateVector(v); }
    FVector GetForwardVector() const { return RotateVector(FVector::ForwardVector); }
    FVector GetRightVector() const { return RotateVector(FVector::RightVector); }
    FVector GetUpVector() const { return RotateVector(FVector::UpVector); }
};
inline const FQuat FQuat::Identity{0,0,0,1};
