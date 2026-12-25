// Included inside CityWorld's mesh builder. Roofs use the real concave outlines.
// Distant districts on the hill slopes are scenery, outside the footprint extract.
// Group stepped terraces along the contours. No collision or individual actors.
void Hillside(int Ring,int I,V Top,V Foot)
{
    const double A=Tau*I/112;
    constexpr RGB Washed[]={0xc8b49f,0xb6a58d,0xe2cab0,0xd7c5ad,0xcabbab,0xbbaf9a};
    for (int Level=0;Level<4;++Level)
    {
        const unsigned Key=(I*3917u+Level*7039u+Ring*6091u)*2654435761u;
        if ((Key>>12)%9==0 || (Level==3 && (I/4+Ring)%5==1)) continue;
        const double T=.38+.19*Level+.03*((Key>>20)%4);
        const Frame F=Frame{Top*T+Foot*(1-T)}.Rotate(A+Tau/4);
        const double Width=(Ring ? 16.5 : 12.)+Key%6;
        const double H=3.1+((Key>>9)%11);
        const int Count=1+int((Key>>19)%2);
        for (int K=0;K<Count;++K)
        {
            const double Z=H-K*2.45;
            const Frame Row=F.Move((K-.12)*Width-2,((Key>>7)%7)*1.,0);
            Box(Row,Washed[(Key+K)%6],0,0,-18,Width,13,18+Z);
            if (Level>1 || !Ring)
            {
                const V L=Row.At(Width*.5,6.58,Z-.48),R=Row.At(-Width*.5,6.58,Z-.48);
                Quad(0xf1dac2,L,R,R.Up(.6),L.Up(.6));
                for (int Bay=-1;Bay<=1;++Bay)
                {
                    const V P=Row.At(Bay*3.65+1,6.56,Z-3.28),Q=P-Row.X*2.0;
                    Quad(0x887f71,P,Q,Q.Up(1.72),P.Up(1.72));
                }
                if ((Key>>14)%3==1) Box(Row,0xc7b39a,2,-1,Z,5.2,4,1.93);
            }
        }
        if ((Key>>12)%3==1)
        {
            // A grove silhouette for the far ridge. Near trees use cooked meshes.
            for (int K=0;K<4;++K)
            {
                const V P=F.At(-Width*.56-K*2.31,7,-4);
                const double Ht=9+((Key>>K)%9);
                const V Left=P+F.X*2.1, Right=P-F.X*2.1;
                Emit(Painted,K%2 ? 0x687055 : 0x79805c,Left,Right,P.Up(Ht),nullptr);
            }
        }
    }
}
void MappedQuarters()
{
    const double North=Sample(0).P.Y-5;
    auto Corner=[&](int I,double Z) {
        const auto& P=JerusalemBlocks::Points[I];
        return V{P.X*.1,North+P.Y*.1,Z};
    };
    constexpr RGB Stone[]={0xe6cb9e,0xcbb695,0xf7e4c5,0xdfbb94,0xe8d5b1,0xd3c5ac,0xe1c2a0};
    for (const auto& B:JerusalemBlocks::Buildings) {
        const double Top=(B.Base+B.Height)*.1;
        const RGB Tint=Stone[B.Seed%7];
        for (int J=0; J<B.Count-2; ++J) {
            const auto* I=JerusalemBlocks::Roofs+B.Roof+3*J;
            Emit(Painted,Stone[(B.Seed+1)%7],Corner(I[0],Top),Corner(I[1],Top),Corner(I[2],Top),nullptr);
        }
        for (int J=0;J<B.Count;++J) {
            const V A=Corner(B.First+J,Top), Z=Corner(B.First+(J+1)%B.Count,Top);
            Quad(Tint,A.Up(-48),Z.Up(-48),Z,A);
            const V D=Z-A;
            const double W=std::sqrt(D.X*D.X+D.Y*D.Y);
            if (W<2.7 || B.Range>168) continue;
            Frame Face{A,D*(1./W),{-D.Y/W,D.X/W,0}};
            if (B.Range<92) {
                Quad(Chalk,Face.At(0,-.11,-.28),Face.At(W,-.11,-.28),Face.At(W,-.11,.12),Face.At(0,-.11,.12));
                if (J==0 && W>7 && B.Seed%3==0) {
                    Box(Face,Stone[(B.Seed+2)%7],W*.5,1.65,-.1,3.6,3.3,1.9);
                    Box(Face,Chalk,W*.5,1.65,1.8,3.8,3.5,.19);
                }
            }
            const int Bays=int(W/3.15);
            const int Floors=std::min(B.Range<85 ? 4 : 2,int(B.Height/30));
            for (int K=0;K<Bays;++K) {
                const double U=(K+.5)*W/Bays;
                for (int L=0;L<Floors;++L) {
                    const double H=-2.47-L*3.06;
                    auto Panel=[&](RGB Color,double Span,double V0,double V1,double In) {
                        Quad(Color,Face.At(U-Span,In,V0),Face.At(U+Span,In,V0),
                             Face.At(U+Span,In,V1),Face.At(U-Span,In,V1));
                    };
                    Panel((K+B.Seed+L)%5 ? 0x453e39 : 0x557979,.49,H,H+1.49,-.045);
                    if (B.Range<74) {
                        Panel(Chalk,.64,H-.15,H+.03,-.08);
                        Panel(0x8e7354,.038,H,H+1.49,-.08);
                        Panel(0x957c5e,.49,H+.98,H+1.05,-.09);
                    }
                }
            }
        }
    }
    Flush();
}
