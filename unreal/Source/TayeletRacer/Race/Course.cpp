#include "Course.h"
#include "Dom/JsonObject.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace Race
{
    FSpot FCourse::At(float Along) const
    {
        FSpot R; const int32 N = C.Num(); if (N < 2) return R;
        Along = FMath::Clamp(Along, 0.f, Length - .01f);
        int32 I = FMath::Clamp(int32(Along / Length * (N - 1)), 0, N - 2);
        while (I > 0 && S[I] > Along) --I;
        while (I < N - 2 && S[I + 1] <= Along) ++I;
        const float F = (Along - S[I]) / FMath::Max(S[I + 1] - S[I], .01f);
        auto T = [&](int32 K) { return (C[FMath::Min(K + 1, N - 1)] - C[FMath::Max(K - 1, 0)]).GetSafeNormal(); };
        R.P = FMath::Lerp(C[I], C[I + 1], F); R.Dir = FMath::Lerp(T(I), T(I + 1), F).GetSafeNormal();
        R.Right = FVector(-R.Dir.Y, R.Dir.X, 0).GetSafeNormal();
        R.Half = FMath::Lerp(Half[I], Half[I + 1], F); R.Line = FMath::Lerp(Line[I], Line[I + 1], F); R.Speed = FMath::Lerp(Speed[I], Speed[I + 1], F);
        return R;
    }
    float FCourse::Along(const FVector& P, float Hint, float Window, float& Side) const
    {
        const int32 N = C.Num(); double Best = 1e18; float Out = Hint;
        const float Pitch = Length / (N - 1);
        const int32 A = FMath::Clamp(int32((Hint - Window) / Pitch), 0, N - 2), B = FMath::Clamp(int32((Hint + Window) / Pitch) + 1, 1, N - 1);
        for (int32 I = A; I < B; ++I)
        {
            const FVector2D U(C[I]), D(FVector2D(C[I + 1]) - U), Q = FVector2D(P) - U;
            const double F = FMath::Clamp(FVector2D::DotProduct(Q, D) / FMath::Max(D.SizeSquared(), 1e-6), 0., 1.);
            const double E = (Q - D * F).SizeSquared();
            if (E < Best) { Best = E; Out = FMath::Lerp(S[I], S[I + 1], float(F)); }
        }
        const FSpot X = At(Out); Side = float(FVector::DotProduct(P - X.P, X.Right));
        return Out;
    }
    FString FCourse::Place(float A) const
    {
        FString R; for (const auto& X : Places) if (X.Key <= A) R = X.Value; return R;
    }
    ESurface FSurfaceMap::At(double X, double Y) const
    {
        const int32 I = FMath::FloorToInt((X - X0) / Cell), J = FMath::FloorToInt((Y - Y0) / Cell);
        return I < 0 || J < 0 || I >= W || J >= H ? ESurface::Paving : ESurface(Data[J * W + I]);
    }
    bool LoadCourses(TArray<FCourse>& Out, FSurfaceMap& Map)
    {
        const FString Root = FPaths::ProjectContentDir() / TEXT("Survey");
        FString Text; if (!FFileHelper::LoadFileToString(Text, *(Root / TEXT("courses.json")))) return false;
        TArray<TSharedPtr<FJsonValue>> Rows;
        if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Rows)) return false;
        for (const auto& V : Rows)
        {
            const auto O = V->AsObject(); FCourse& K = Out.AddDefaulted_GetRef();
            K.Id = O->GetStringField(TEXT("id")); K.Title = O->GetStringField(TEXT("title"));
            auto Read = [&](const TCHAR* Key) { TArray<float> R; for (const auto& X : O->GetArrayField(Key)) R.Add(float(X->AsNumber())); return R; };
            const auto X = Read(TEXT("x")), Y = Read(TEXT("y")), Z = Read(TEXT("z"));
            K.Half = Read(TEXT("w")); K.Line = Read(TEXT("o")); K.Speed = Read(TEXT("v"));
            for (int32 I = 0; I < X.Num(); ++I)
            {
                K.C.Add(FVector(X[I], Y[I], Z[I]));
                if (I) K.Length += float((K.C[I] - K.C[I - 1]).Size());
                K.S.Add(K.Length);
            }
            const TArray<TSharedPtr<FJsonValue>>* P;
            if (O->TryGetArrayField(TEXT("r"), P)) for (const auto& Q : *P) K.Road.Add(float(Q->AsNumber()));
            if (O->TryGetArrayField(TEXT("places"), P)) for (const auto& Q : *P) { const auto& A = Q->AsArray(); K.Places.Add({float(A[0]->AsNumber()), A[1]->AsString()}); }
        }
        TArray<uint8> B;
        if (FFileHelper::LoadFileToArray(B, *(Root / TEXT("surface.bin"))) && B.Num() > 20)
        {
            FMemory::Memcpy(&Map.W, B.GetData(), 4); FMemory::Memcpy(&Map.H, B.GetData() + 4, 4);
            FMemory::Memcpy(&Map.X0, B.GetData() + 8, 4); FMemory::Memcpy(&Map.Y0, B.GetData() + 12, 4); FMemory::Memcpy(&Map.Cell, B.GetData() + 16, 4);
            Map.Data.Append(B.GetData() + 20, B.Num() - 20);
        }
        return Out.Num() > 0 && Map.Data.Num() == Map.W * Map.H;
    }
}
