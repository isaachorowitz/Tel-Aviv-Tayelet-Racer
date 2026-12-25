// Compile only this translation unit. The same geometry builder feeds Unreal and Blender.
#define CITY_OFFLINE 1
#include "../../../unreal/Source/TayeletRacer/Race/CityWorld.cpp"
#include <cassert>
#include <cstdio>
#include <vector>

namespace CityWorld
{
    struct Inspection final : Builder
    {
        struct Row { double S; V P; double Half; int Road; };
        std::vector<Row> Rows;
        int Sections=0, Chunks=0, Faces=0, MaxChunk=0, Current=0;
        std::FILE* Out;
        int Index(double S) const
        {
            const auto It=std::upper_bound(Rows.begin(),Rows.end(),S,[](double D,const Row& R){ return D<R.S; });
            return std::clamp(int(It-Rows.begin())-1,0,int(Rows.size())-2);
        }
        Frame Sample(double S) const override
        {
            const int I=Index(S);
            const Row& A=Rows[I]; const Row& B=Rows[I+1];
            const double L=(S-A.S)/(B.S-A.S);
            auto Dir=[&](int K)
            {
                V U=Rows[std::min(K+1,int(Rows.size())-1)].P-Rows[std::max(0,K-1)].P;
                return U*(1./std::sqrt(U.X*U.X+U.Y*U.Y+U.Z*U.Z));
            };
            V U=Dir(I)*(1-L)+Dir(I+1)*L;
            U.Z=0; U=U*(1./std::hypot(U.X,U.Y));
            return {A.P+(B.P-A.P)*L,U,{-U.Y,U.X,0},A.Half+(B.Half-A.Half)*L};
        }
        bool Street(double S) const override
        {
            return Rows[std::min(size_t(S/Length*(Rows.size()-1)),Rows.size()-1)].Road!=0;
        }
        void Flush() override { ++Chunks; MaxChunk=std::max(Current,MaxChunk); Current=0; }
        void Emit(Finish M, RGB Color, V A, V B, V C, const V* D) override
        {
            if (M==Asphalt || M==Paving)
            {
                ++Sections;
                assert((B.X-A.X)*(C.Y-A.Y)>(B.Y-A.Y)*(C.X-A.X));
            }
            auto Triangle=[&](V U,V W,V T)
            {
                float Data[9]={float(U.X),float(U.Y),float(U.Z),float(W.X),float(W.Y),float(W.Z),float(T.X),float(T.Y),float(T.Z)};
                const unsigned Shade=Color|(unsigned(M)<<24);
                for (float N : Data) assert(std::isfinite(N));
                std::fwrite(Data,sizeof(Data),1,Out);
                std::fwrite(&Shade,sizeof(Shade),1,Out);
                ++Current; ++Faces;
            };
            Triangle(A,B,C);
            if (D) Triangle(A,C,*D);
        }
        void Run(int Id, const char* Path)
        {
            Row R;
            while (std::scanf("%lf%lf%lf%lf%lf%d",&R.S,&R.P.X,&R.P.Y,&R.P.Z,&R.Half,&R.Road)==6) Rows.push_back(R);
            assert(Rows.size()>2);
            Out=std::fopen(Path,"wb");
            assert(Out);
            Build(Town(Id),Rows.back().S);
            std::fclose(Out);
            int Expected=0;
            for (int I=0; I<Length; I+=2)
            {
                const int Segments=Id==Jerusalem && I>=278 && I<344 ? 2 : 1;
                for (int K=0; K<Segments; ++K)
                    Expected+=Id==Jerusalem && !Street(I+K) ? 15 : 1;
            }
            assert(Sections==Expected);
            std::printf("%d: %d triangles, %d chunks, largest %d faces\n",Id,Faces,Chunks,MaxChunk);
        }
    };
}
int main(int argc,char** argv)
{
    assert(argc==3);
    CityWorld::Inspection Preview;
    Preview.Run(std::atoi(argv[1]),argv[2]);
}
