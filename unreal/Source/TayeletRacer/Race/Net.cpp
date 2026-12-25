#include "Net.h"
#include "Balagan.h"
#include "Kart.h"
#include "NaNach.h"
#include "Page.h"
#include "RaceMode.h"
#include "Dom/JsonObject.h"
#include "GenericPlatform/GenericPlatformHttp.h"
#include "IWebSocket.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Guid.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "WebSocketsModule.h"

namespace Race
{
    static constexpr double SendGap = 1. / 15., OldAfter = .6, Farthest = .45, GiveUp = 18;
    static double Ms() { return (FPlatformTime::Seconds() - GStartTime) * 1000.; }
    static FString Word(bool b) { return b ? TEXT("true") : TEXT("false"); }
    static FString Tidy(const FString& In)
    {
        // Letters of any alphabet, digits and single spaces, up to 12.
        FString Out; for (TCHAR C : In.TrimStartAndEnd()) { if (Out.Len() >= 12) break; if (FChar::IsAlnum(C) || (C >= 0x5D0 && C <= 0x5EA)) Out.AppendChar(C); else if ((C == ' ' || C == '-' || C == '\'') && Out.Len() && Out[Out.Len() - 1] != ' ') Out.AppendChar(C == ' ' ? ' ' : C); }
        return Out.TrimEnd();
    }

#pragma pack(push, 1)
    struct FHead { uint8 Kind = 1, Race = 0; uint16 Zero = 0; int32 Ms = 0; uint8 Count = 0, Pad[3]{}; };
    struct FState { uint8 Kart, Flags; int8 Steer, Item; int32 P[3]; int16 Q[4], V[3], Turn; uint8 Left[8]; };
    struct FNews { uint8 Kind = 2, Race = 0; uint16 Zero = 0; FItemEvent E; };
#pragma pack(pop)
    static_assert(sizeof(FHead) == 12 && sizeof(FState) == 40 && sizeof(FNews) == 32);
    enum : uint8 { Gas = 1, Brake = 2, Hand = 4, Put = 8, Home = 16, Ghostly = 32 };

    /** Another game's kart as last reported. */
    struct FPuppet { double At = -99, Heard = -99; FVector P = FVector::ZeroVector, V = FVector::ZeroVector; FQuat Q = FQuat::Identity; float Turn = 0, Lag = .1f; FKartInput In; uint8 Flags = 0; };

    struct FNet::FImpl
    {
        FNet& N; TSharedPtr<IWebSocket> Socket; int32 Turn = 0;   // answers from an earlier socket carry an earlier turn and are ignored
        FString Base, Id = FGuid::NewGuid().ToString(EGuidFormats::DigitsLower), Want; bool bOpen = false, bWelcome = false, bStarted = false;
        double LastReply = 0, Offset = 0, NextPing = 0, NextTry = 0, DroppedAt = 0, NextSend = 0, NextBack = 0, Touched = -1e9, StartsAt = 0, At = 0; int32 Pings = 0, Tries = 0, Race = -1;
        TArray<TPair<double, double>> Trips; TArray<FPuppet> Puppets; TArray<uint8> Part;
        FString AutoRoom; int32 AutoWait = 2; bool bAutoGo = false;
        explicit FImpl(FNet& In) : N(In) {}

        void Text(const FString& S) { if (Socket && bOpen) Socket->Send(S); }
        void Drop()
        {
            ++Turn; bOpen = false; Part.Reset(); if (!Socket) return;
            Socket->OnConnected().Clear(); Socket->OnConnectionError().Clear(); Socket->OnClosed().Clear(); Socket->OnMessage().Clear(); Socket->OnBinaryMessage().Clear();
            // Closing also reaches a socket that is still connecting. It is let go of a moment later, never from inside its own call.
            Socket->Close(); FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Old = Socket](float) { return false; }), 1.f); Socket.Reset();
        }
        void Dial()
        {
            Drop(); LastReply = FPlatformTime::Seconds(); const int32 Mine = Turn; const FString Url = Base.Replace(TEXT("http"), TEXT("ws")) + FString::Printf(TEXT("/api/rooms/%s/ws?v=%d&enter=1&id=%s&racer=%d&style=%d&name=%s"), *Want, NetVersion, *Id, N.Mode.Setup.Racer, N.Mode.Passport.Style(), *FGenericPlatformHttp::UrlEncode(N.Name));
            Socket = FWebSocketsModule::Get().CreateWebSocket(Url, TArray<FString>());
            Socket->OnConnected().AddLambda([this, Mine] { if (Mine != Turn) return; bOpen = true; NextPing = 0; Pings = 0; Trips.Reset();
                if (Base==Page::Home() && N.Mode.ClubToken.Len()==64)
                    Socket->Send(FString::Printf(TEXT("{\"t\":\"club\",\"token\":\"%s\"}"),*N.Mode.ClubToken));
            });
            Socket->OnConnectionError().AddLambda([this, Mine](const FString& Error) { if (Mine == Turn) { UE_LOG(LogTemp, Display, TEXT("RACE_NET no connection: %s"), *Error); Gone(0); } });
            Socket->OnClosed().AddLambda([this, Mine](int32 Code, const FString& Reason, bool) { if (Mine == Turn) { UE_LOG(LogTemp, Display, TEXT("RACE_NET closed %d %s"), Code, *Reason); Gone(Code); } });
            Socket->OnMessage().AddLambda([this, Mine](const FString& S) { if (Mine == Turn) { LastReply = FPlatformTime::Seconds(); Said(S); } });
            Socket->OnBinaryMessage().AddLambda([this, Mine](const void* Data, SIZE_T Size, bool bLast)
            {
                if (Mine != Turn) return; if (Part.Num() + Size > 4096) { Part.Reset(); return; }
                Part.Append(static_cast<const uint8*>(Data), int32(Size)); if (!bLast) return; const TArray<uint8> Whole = MoveTemp(Part); Part.Reset(); Got(Whole);
            });
            Socket->Connect();
        }
        void End(const TCHAR* Reason) { Drop(); N.Why = Reason; N.Now = EOnline::Lost; bWelcome = bStarted = false; N.Slots.Reset(); N.Here = {}; if (AutoRoom.Len()) N.Mode.Note(FString::Printf(TEXT("RACE_NET_LOST %s"), Reason)); }
        void Gone(int32 Code)
        {
            switch (Code)
            {
            case 4001: End(TEXT("There is a newer version of the game. Reload the page to play with others.")); return;
            case 4002: End(TEXT("That room is full.")); return;
            case 4003: End(bWelcome ? TEXT("The room has closed.") : TEXT("There is no room with that number.")); return;
            case 4004: End(TEXT("Racing with others is closed right now. You can still race the rivals.")); return;
            case 4005: End(TEXT("The room ended the connection.")); return;
            case 4006: End(TEXT("You joined from another window.")); return;
            }
            // Anything else is a dropped line. The seat is kept for 20 seconds, so keep trying for nearly that long.
            const double T = FPlatformTime::Seconds(); Drop(); if (!Tries++) DroppedAt = T;
            if (!bWelcome && Tries > 2) { End(TEXT("The race server did not answer. Check your connection and try again.")); return; }
            if (T - DroppedAt > GiveUp) { End(TEXT("The connection was lost.")); return; }
            N.Why = bWelcome ? TEXT("Connection lost. Trying again.") : TEXT(""); NextTry = T + FMath::Min(.25 * FMath::Pow(2., Tries - 1), 4.);
        }
        void Answer(int32 Code)
        {
            if (Code > 0) { Want = FString::FromInt(Code); bWelcome = bStarted = false; Tries = 0; Dial(); }
            else if (Code == -503) Gone(4004); else if (Code == -426 || Code == -400) Gone(4001); else if (Code == -429) End(TEXT("Too many new rooms from here. Wait a minute and try again.")); else End(TEXT("The race server did not answer. Check your connection and try again."));
        }
        double Server() const { return Ms() + Offset; }
        void Apply(FRaceSetup S)
        {
            const FRaceSetup& W = N.Mode.Setup; if (W.Course == S.Course && W.Racer == S.Racer && W.bBalagan == S.bBalagan && W.Field == S.Field && W.Level == S.Level && W.bSunset == S.bSunset && N.Mode.Phase == EPhase::Menu) return;
            N.Mode.Preview(S);
        }
        FRaceSetup Rules(const FJsonObject& J, FRaceSetup S) const
        {
            const TSharedPtr<FJsonObject>* O; if (!J.TryGetObjectField(TEXT("setup"), O)) return S;
            (*O)->TryGetNumberField(TEXT("course"), S.Course); (*O)->TryGetNumberField(TEXT("level"), S.Level); (*O)->TryGetNumberField(TEXT("field"), S.Field); (*O)->TryGetBoolField(TEXT("balagan"), S.bBalagan); (*O)->TryGetBoolField(TEXT("sunset"), S.bSunset);
            S.Course = FMath::Clamp(S.Course, 0, FMath::Max(0, N.Mode.Courses.Num() - 1)); S.Level = FMath::Clamp(S.Level, 0, 2); S.Field = FMath::Clamp(S.Field, 1, MaxSeats); return S;
        }
        static int32 Racer(int32 R) { return FMath::Clamp(R, 0, Racers().Num() - 1); }
        void Said(const FString& S)
        {
            TSharedPtr<FJsonObject> J; FString T; if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(S), J) || !J || !J->TryGetStringField(TEXT("t"), T)) return;
            auto Num = [&J](const TCHAR* F) { double V = 0; J->TryGetNumberField(F, V); return V; };
            if (T == TEXT("pong"))
            {
                // The quickest of the last round trips says best how far apart the two clocks are.
                const double Rtt = FMath::Max(0., Ms() - Num(TEXT("c"))); Trips.Add({Rtt, Num(TEXT("s")) + Rtt * .5 - Ms()}); if (Trips.Num() > 12) Trips.RemoveAt(0);
                const auto* Best = &Trips[0]; for (const auto& X : Trips) if (X.Key < Best->Key) Best = &X; Offset = Best->Value; N.Trip = FMath::Max(1, FMath::RoundToInt(Best->Key));
            }
            else if (T == TEXT("room")) Hear(*J);
            else if (T == TEXT("start")) Start(*J);
            else if (T == TEXT("grid")) { if (int32(Num(TEXT("race"))) == Race && N.Now == EOnline::Racing) Enter(*J); }
            else if (T == TEXT("done")) { if (int32(Num(TEXT("race"))) == Race && N.Now == EOnline::Racing) Arrive(int32(Num(TEXT("k"))), Num(TEXT("ms")), int32(Num(TEXT("hits")))); }
            else if (T == TEXT("over"))
            {
                if (int32(Num(TEXT("race"))) != Race || N.Now != EOnline::Racing) return;
                // A predicted crossing can disagree with the room at the cutoff.
                // Only the shared finish table counts, including for computer rivals.
                const TArray<TSharedPtr<FJsonValue>>* Results;
                if (!J->TryGetArrayField(TEXT("results"), Results)) return;
                for (auto& K : N.Mode.Karts) { K->bDone = K->bRemote = false; K->Finish = 0; K->Landed = 0; }
                for (const auto& V : *Results)
                {
                    const TSharedPtr<FJsonObject>* O;
                    if (!V->TryGetObject(O)) continue;
                    double K = -1, M = 0, H = 0;
                    (*O)->TryGetNumberField(TEXT("k"), K);
                    (*O)->TryGetNumberField(TEXT("ms"), M);
                    (*O)->TryGetNumberField(TEXT("hits"), H);
                    if (M > 0) Arrive(int32(K), M, int32(H));
                }
                N.Now = EOnline::Results;
            }
        }
        void Arrive(int32 I, double M, int32 Hits)
        {
            if (!N.Mode.Karts.IsValidIndex(I) || M <= 0) return; AKart& K = *N.Mode.Karts[I]; K.bDone = true; K.Finish = float(M / 1000.); K.Landed = FMath::Clamp(Hits, 0, 999);
        }
        void Hear(const FJsonObject& J)
        {
            auto& H = N.Here; const bool bFirst = !bWelcome; bWelcome = true; Tries = 0; N.Why.Reset();
            FString State; J.TryGetStringField(TEXT("state"), State); J.TryGetStringField(TEXT("code"), H.Code); J.TryGetBoolField(TEXT("public"), H.bPublic); J.TryGetNumberField(TEXT("host"), H.Host); J.TryGetNumberField(TEXT("you"), H.You); StartsAt = 0; J.TryGetNumberField(TEXT("startsAt"), StartsAt);
            const TArray<FSeat> Before = H.Seats; H.Seats.Reset(); const TArray<TSharedPtr<FJsonValue>>* P;
            if (J.TryGetArrayField(TEXT("players"), P)) for (const auto& V : *P)
            {
                const TSharedPtr<FJsonObject>* O; if (!V->TryGetObject(O) || H.Seats.Num() >= MaxSeats) continue; FSeat& S = H.Seats.AddDefaulted_GetRef();
                (*O)->TryGetNumberField(TEXT("seat"), S.Seat); (*O)->TryGetNumberField(TEXT("racer"), S.Racer); S.Racer = Racer(S.Racer); (*O)->TryGetStringField(TEXT("name"), S.Name); S.Name = Tidy(S.Name); (*O)->TryGetBoolField(TEXT("ready"), S.bReady); (*O)->TryGetBoolField(TEXT("away"), S.bAway);
            }
            if (N.Now == EOnline::Joining) N.Now = EOnline::Lobby;
            H.bRaceOn = State == TEXT("race") && N.Now == EOnline::Lobby;
            if (N.Now == EOnline::Lobby && (bFirst || FPlatformTime::Seconds() - Touched > 1.2)) { FRaceSetup S = Rules(J, N.Mode.Setup); if (const FSeat* Me = H.Me()) S.Racer = Me->Racer; Apply(S); }
            // Somebody waiting in the lobby for a race that is over opens the room for the next one.
            if (N.Now == EOnline::Lobby && State == TEXT("over")) Text(TEXT("{\"t\":\"again\"}"));
            // The room moved on without this game: the end of the race was missed.
            if (N.Now == EOnline::Racing && bStarted && State == TEXT("lobby")) { N.Now = EOnline::Results; for (auto& K : N.Mode.Karts) K->bRemote = false; }
            if (bFirst && AutoRoom.Len()) N.Mode.Note(FString::Printf(TEXT("RACE_ROOM %s seat=%d"), *H.Code, H.You));
            Owners();
        }
        static TArray<FGridSlot> Drawn(const FJsonObject& J)
        {
            TArray<FGridSlot> Grid; const TArray<TSharedPtr<FJsonValue>>* G; if (!J.TryGetArrayField(TEXT("grid"), G)) return Grid;
            for (const auto& V : *G) { const TSharedPtr<FJsonObject>* O; if (!V->TryGetObject(O) || Grid.Num() >= MaxSeats) continue; FGridSlot& S = Grid.AddDefaulted_GetRef(); (*O)->TryGetNumberField(TEXT("style"),S.Style); S.Style=FMath::Clamp(S.Style,0,63); (*O)->TryGetNumberField(TEXT("seat"), S.Seat); (*O)->TryGetNumberField(TEXT("racer"), S.Racer); S.Racer = Racer(S.Racer); (*O)->TryGetStringField(TEXT("name"), S.Name); S.Name = Tidy(S.Name); }
            return Grid;
        }
        /** Somebody took over a computer rival. The kart stays where it is and gets their face and name; the room's next message says when they drive it. */
        void Enter(const FJsonObject& J)
        {
            const TArray<FGridSlot> Grid = Drawn(J); if (Grid.Num() != N.Slots.Num()) return;
            for (int32 I = 0; I < Grid.Num(); ++I) if (Grid[I].Seat != N.Slots[I].Seat) { N.Slots[I] = Grid[I]; N.Mode.Seat(I, Grid[I]); if (AutoRoom.Len()) N.Mode.Note(FString::Printf(TEXT("RACE_ENTERED kart=%d seat=%d at %.1f"), I, Grid[I].Seat, RaceTimeNow())); }
        }
        void Start(const FJsonObject& J)
        {
            double R = -1, A = 0, Seed = 0; J.TryGetNumberField(TEXT("race"), R); J.TryGetNumberField(TEXT("at"), A); J.TryGetNumberField(TEXT("seed"), Seed); At = A;
            if (int32(R) == Race && bStarted) return; TArray<FGridSlot> Grid = Drawn(J);
            if (!Grid.ContainsByPredicate([this](const FGridSlot& S) { return S.Seat == N.Here.You; })) return;
            Race = int32(R); bStarted = true; N.Slots = MoveTemp(Grid); Puppets.Reset(); Puppets.SetNum(N.Slots.Num()); NextSend = 0; N.Now = EOnline::Racing; N.Here.bRaceOn = false;
            FRaceSetup S = Rules(J, N.Mode.Setup); for (const auto& X : N.Slots) if (X.Seat == N.Here.You) S.Racer = X.Racer; const int32 Field = S.Field; S.Field = N.Slots.Num();
            N.Mode.Balagan->Seed = int32(Seed); N.Mode.Begin(S); N.Mode.bRecordEligible = false; N.Mode.Setup.Field = Field; Owners();
        }
        bool Ours(int32 Seat) const
        {
            const FSeat* Me = N.Here.Me(); if (!Me || Me->bAway) return false; if (Seat == N.Here.You) return true; if (!N.Here.bHost()) return false;
            const FSeat* S = Seat < 0 ? nullptr : N.Here.Seats.FindByPredicate([Seat](const FSeat& X) { return X.Seat == Seat; }); return !S || S->bAway;
        }
        /** Who decides about each kart. It changes when a player leaves, goes quiet or comes back. */
        void Owners()
        {
            if (N.Now != EOnline::Racing) return;
            for (int32 I = 0; I < N.Mode.Karts.Num() && I < N.Slots.Num(); ++I)
            {
                AKart& K = *N.Mode.Karts[I]; const bool bFar = !Ours(N.Slots[I].Seat); if (K.bRemote == bFar) continue;
                K.bRemote = bFar; if (bFar) continue;
                // It goes on from where its last driver had it. After a pause that news may have come in this very frame, before the kart moved there.
                if (const FPuppet& U = Puppets[I]; U.At > -50 && RaceTimeNow() - U.At < 4) { const FVector P = U.P + U.V * FMath::Clamp(RaceTimeNow() - U.At, 0., Farthest); if (FVector::DistSquared(P, K.Sim.Pose.P) > 1) { K.Sim.Pose = {P, U.Q}; K.Sim.Last = K.Sim.Pose; K.Sim.V = U.V; K.Sim.W = FVector(0, 0, U.Turn); float Side; K.Along = N.Mode.Course().Along(P, K.Along, N.Mode.Course().Length, Side); K.Side = Side; } }
                // Taken over in the middle of the course: nothing from before counts against it.
                K.Stuck = K.Wrong = K.Idle = K.Off = K.Reversing = 0; K.Gained = K.Along; K.ItemRoll = 0; K.Input = {}; if (RaceTimeNow() > 1) K.Ghost = FMath::Max(K.Ghost, 1.5f); if (K.bPlayer) N.Mode.bCut = true;
            }
        }
        double RaceTimeNow() const { return (Server() - At) / 1000.; }
        void Got(const TArray<uint8>& D)
        {
            if (N.Now != EOnline::Racing || D.Num() < 12 || D[1] != uint8(Race & 255)) return; auto& Karts = N.Mode.Karts;
            if (D[0] == 2 && D.Num() == sizeof(FNews))
            {
                FNews X; FMemory::Memcpy(&X, D.GetData(), sizeof X); const auto& E = X.E;
                if (!Karts.IsValidIndex(E.Kart) || !Karts[E.Kart]->bRemote || E.Item >= uint8(EItem::Count) || !FMath::IsFinite(E.A) || !FMath::IsFinite(E.B) || !FMath::IsFinite(E.C) || !FMath::IsFinite(E.D) || !FMath::IsFinite(E.E)) return;
                if (E.Kind == FItemEvent::Horn) N.Mode.Sound(TEXT("Horn"), Karts[E.Kart]->Sim.Pose.P, .8f); else if (E.Kind == FItemEvent::Other) N.Mode.NaNach->Heard(E, Puppets[E.Kart].Lag); else N.Mode.Balagan->Heard(E, Puppets[E.Kart].Lag);
                return;
            }
            if (D[0] != 1) return; FHead H; FMemory::Memcpy(&H, D.GetData(), sizeof H); if (H.Count > MaxSeats || D.Num() != int32(sizeof(FHead) + H.Count * sizeof(FState))) return;
            const double When = H.Ms / 1000., T = RaceTimeNow(); if (When > T + 1) return;
            for (int32 I = 0; I < H.Count; ++I)
            {
                FState S; FMemory::Memcpy(&S, D.GetData() + sizeof(FHead) + I * sizeof(FState), sizeof S); if (!Karts.IsValidIndex(S.Kart) || !Puppets.IsValidIndex(S.Kart)) continue;
                AKart& K = *Karts[S.Kart]; FPuppet& U = Puppets[S.Kart]; if (!K.bRemote || When < U.At) continue;
                U.At = When; U.Heard = FPlatformTime::Seconds(); U.Lag += (FMath::Clamp(float(T - When), 0.f, 1.f) - U.Lag) * .1f; U.Flags = S.Flags;
                U.P = FVector(S.P[0], S.P[1], S.P[2]) / 1000.; U.V = FVector(S.V[0], S.V[1], S.V[2]) / 100.; U.Q = FQuat(S.Q[0], S.Q[1], S.Q[2], S.Q[3]); if (U.Q.SizeSquared() < 1) U.Q = FQuat::Identity; U.Q.Normalize(); U.Turn = S.Turn / 1000.f;
                U.In.Steer = S.Steer / 127.f; U.In.Throttle = S.Flags & Gas ? 1.f : 0.f; U.In.Brake = S.Flags & Brake ? 1.f : 0.f; U.In.Hand = (S.Flags & Hand) != 0;
                K.Item = S.Item >= 0 && S.Item < int32(EItem::Count) ? S.Item : -1; K.ItemRoll = 0; K.Sim.Boost = S.Left[0] * .1f; K.Sim.SpinOut = S.Left[1] * .1f; K.Sim.SpinLeft = U.Turn * K.Sim.SpinOut; K.Shield = S.Left[2] * .1f; K.Schug = S.Left[3] * .1f;
                K.Smoke = S.Left[4] * .1f; K.Arak = S.Left[5] * .1f; K.Ride = S.Left[6] * .1f; K.Mercy = S.Left[7] * .1f;
                if (S.Flags & Ghostly) K.Ghost = FMath::Max(K.Ghost, .25f);
                // Too old to follow. The kart is being driven on from here meanwhile, and is only moved when that has gone far wrong, to about where it must be by now.
                if (const double Age = T - When; Age >= OldAfter && N.Mode.Phase >= EPhase::Race && !K.bDone)
                {
                    const FCourse& C = N.Mode.Course(); float Side; const float Was = C.Along(U.P, K.Along, C.Length, Side), By = FMath::Min(Was + float(FMath::Max(0., FVector::DotProduct(U.V, C.At(Was).Dir)) * Age), C.Length - 30.f);
                    if (FMath::Abs(By - K.Along) > 18) { const FSpot X = C.At(By); K.Sim.Place(X.P + X.Right * FMath::Clamp(Side, 1 - X.Half, X.Half - 1), float(FMath::Atan2(X.Dir.Y, X.Dir.X))); K.Sim.V = X.Dir * U.V.Size(); K.Along = By; }
                }
                // Its owner says it is over the line, and the time has not come through: near enough until the results.
                if (S.Flags & Home && !K.bDone) { K.bDone = true; K.Finish = float(When); }
            }
        }
    };

    FNet::FNet(ARaceMode& InMode) : Do(MakeUnique<FImpl>(*this)), Mode(InMode)
    {
        FFileHelper::LoadFileToString(Name, *(FPaths::ProjectSavedDir() / TEXT("name.txt"))); Name = Tidy(Name);
        const TCHAR* Line = FCommandLine::Get(); FParse::Value(Line, TEXT("RoomTo="), Do->Base); FParse::Value(Line, TEXT("RaceRoom="), Do->AutoRoom); FParse::Value(Line, TEXT("RaceWait="), Do->AutoWait);
    }
    FNet::~FNet() { Do->Drop(); }
    static bool Ready(FString& Base) { if (Base.IsEmpty()) Base = Page::Home(); return !Base.IsEmpty(); }
    void FNet::Quick()
    {
        if (Online() || !Ready(Do->Base)) return; Now = EOnline::Joining; Why.Reset(); Here = {}; const int32 Mine = ++Do->Turn;
        // If nobody is there yet, the room is made the way this player set up the menu.
        const FRaceSetup& S = Mode.Setup; Page::NewRoom(Do->Base + FString::Printf(TEXT("/api/rooms/quick?enter=1&course=%d&balagan=%d&sunset=%d&level=%d"), S.Course, int32(S.bBalagan), int32(S.bSunset), S.Level), [this, Mine](int32 Code) { if (Mine == Do->Turn && Now == EOnline::Joining) Do->Answer(Code); });
    }
    void FNet::Create()
    {
        if (Online() || !Ready(Do->Base)) return; Now = EOnline::Joining; Why.Reset(); Here = {}; const int32 Mine = ++Do->Turn;
        Page::NewRoom(Do->Base + TEXT("/api/rooms"), [this, Mine](int32 Code) { if (Mine == Do->Turn && Now == EOnline::Joining) Do->Answer(Code); });
    }
    void FNet::Join(const FString& Code)
    {
        if (Online() || !Ready(Do->Base)) return; const FString C = Code.TrimStartAndEnd(); bool bDigits = C.Len() == 5; for (TCHAR X : C) bDigits &= X >= '0' && X <= '9';
        if (!bDigits) { Now = EOnline::Lost; Why = TEXT("A room number has five digits."); return; }
        Now = EOnline::Joining; Why.Reset(); Here = {}; Do->Want = C; Do->bWelcome = Do->bStarted = false; Do->Tries = 0; Do->Dial();
    }
    void FNet::Leave()
    {
        const bool bWas = Online(); Do->Drop(); Now = EOnline::Off; Why.Reset(); Here = {}; Slots.Reset(); Do->bWelcome = Do->bStarted = false; Do->Tries = 0; Trip = 0;
        if (bWas && Mode.Phase != EPhase::Menu) Mode.Preview(Mode.Setup);
    }
    void FNet::SetRacer(int32 R)
    {
        R = FImpl::Racer(R); Do->Touched = FPlatformTime::Seconds(); for (auto& S : Here.Seats) if (S.Seat == Here.You) S.Racer = R;
        Do->Text(FString::Printf(TEXT("{\"t\":\"me\",\"racer\":%d}"), R)); FRaceSetup S = Mode.Setup; S.Racer = R; Do->Apply(S);
    }
    void FNet::SetName(const FString& To)
    {
        Name = Tidy(To); FFileHelper::SaveStringToFile(Name, *(FPaths::ProjectSavedDir() / TEXT("name.txt")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
        for (auto& S : Here.Seats) if (S.Seat == Here.You && !Here.bPublic) S.Name = Name; Do->Text(FString::Printf(TEXT("{\"t\":\"me\",\"name\":\"%s\"}"), *Name));
    }
    void FNet::SetReady(bool b) { for (auto& S : Here.Seats) if (S.Seat == Here.You) S.bReady = b; Do->Text(FString::Printf(TEXT("{\"t\":\"me\",\"ready\":%s}"), *Word(b))); }
    void FNet::SetRules(const FRaceSetup& S)
    {
        if (!Here.bHost() || Here.bPublic || Now != EOnline::Lobby) return; Do->Touched = FPlatformTime::Seconds(); if (S.Racer != Mode.Setup.Racer) SetRacer(S.Racer);
        Do->Text(FString::Printf(TEXT("{\"t\":\"set\",\"setup\":{\"course\":%d,\"balagan\":%s,\"sunset\":%s,\"level\":%d,\"field\":%d}}"), S.Course, *Word(S.bBalagan), *Word(S.bSunset), S.Level, S.Field)); Do->Apply(S);
    }
    void FNet::Go() { if (Here.bHost() && Now == EOnline::Lobby) Do->Text(TEXT("{\"t\":\"go\"}")); }
    void FNet::Again() { if (Now != EOnline::Results) return; Do->Text(TEXT("{\"t\":\"again\"}")); Now = EOnline::Lobby; Do->bStarted = false; Mode.Preview(Mode.Setup); }
    FString FNet::InviteLink() const { return TEXT("https://tayelet.ziplyne.agency/r/") + Here.Code; }
    bool FNet::Mine(const AKart& K) const { return !K.bRemote; }
    double FNet::RaceTime() const { return Now == EOnline::Racing || Now == EOnline::Results ? Do->RaceTimeNow() : Mode.Clock(); }
    void FNet::Tell(const FItemEvent& E) { if (Now != EOnline::Racing || !Do->bOpen) return; FNews X; X.Race = uint8(Do->Race & 255); X.E = E; Do->Socket->Send(&X, sizeof X, true); }
    void FNet::Finished(int32 K, float Seconds, int32 Landed) { if (Now == EOnline::Racing) Do->Text(FString::Printf(TEXT("{\"t\":\"done\",\"race\":%d,\"k\":%d,\"ms\":%d,\"hits\":%d}"), Do->Race, K, FMath::Max(1, FMath::RoundToInt(Seconds * 1000.f)), Landed)); }

    void FNet::Step(float)
    {
        auto& D = *Do; const double T = FPlatformTime::Seconds(); Page::Step();
        // -RaceRoom=@<file> waits for a file with the number in it, so that several test games can be started at once.
        if (static bool bAsked = false; !bAsked)
        {
            FString Code = D.AutoRoom; if (Code.StartsWith(TEXT("@"))) { if (!FFileHelper::LoadFileToString(Code, *D.AutoRoom.Mid(1))) return; Code.TrimStartAndEndInline(); } bAsked = true;
#if PLATFORM_WASM
            if (Code.IsEmpty()) Code = Page::RoomAsked();
#endif
            if (Code == TEXT("quick")) Quick(); else if (Code == TEXT("create")) Create(); else if (Code.Len()) Join(Code);
        }
        if (Now == EOnline::Off || Now == EOnline::Lost) return;
        // A half-open socket can go silent without firing OnClosed. Pongs arrive every two seconds.
        if (D.Socket && T - D.LastReply > 6.) D.Gone(0);
        if (D.Tries && T - D.DroppedAt >= GiveUp) { D.End(TEXT("Connection lost. Rejoin the room or start a new race.")); return; }
        if (!D.Socket && D.Tries && T >= D.NextTry) D.Dial();
        if (D.bOpen && T >= D.NextPing) { D.NextPing = T + (D.Pings++ < 6 ? .15 : 2.); D.Text(FString::Printf(TEXT("{\"t\":\"ping\",\"c\":%.1f}"), Ms())); }
        Here.StartsIn = D.StartsAt > 0 && D.Trips.Num() ? FMath::Max(0.f, float((D.StartsAt - D.Server()) / 1000.)) : -1.f;
        if (D.AutoRoom.Len() && Now == EOnline::Lobby && !D.bAutoGo && Here.bHost() && !Here.bPublic && Here.Seats.Num() >= D.AutoWait) { D.bAutoGo = true; FRaceSetup S = Mode.Setup; if (FString C; FParse::Value(FCommandLine::Get(), TEXT("RaceAuto="), C)) if (const int32 I = Mode.Courses.IndexOfByPredicate([&](const FCourse& X) { return X.Id == C; }); I >= 0) S.Course = I; SetRules(S); Go(); }
        if (Now != EOnline::Racing) return;
        // This game is running, so a room that thinks nobody is here is told otherwise.
        if (const FSeat* Me = Here.Me(); Me && Me->bAway && T >= D.NextBack) { D.NextBack = T + 1; D.Text(TEXT("{\"t\":\"back\"}")); }
        for (int32 I = 0; I < Mode.Karts.Num() && I < D.Puppets.Num(); ++I) if (AKart& K = *Mode.Karts[I]; K.bRemote) { if (Fresh(I)) K.Input = D.Puppets[I].In; else if (Mode.Phase == EPhase::Race || Mode.Phase == EPhase::Done) K.Ghost = FMath::Max(K.Ghost, .2f); }
    }
    /** News counts by when it was true, not by when it came: a line that holds messages back for a second delivers old ones one after another. */
    bool FNet::Fresh(int32 I) const { return Do->Puppets.IsValidIndex(I) && FPlatformTime::Seconds() - Do->Puppets[I].Heard < OldAfter && Do->RaceTimeNow() - Do->Puppets[I].At < OldAfter; }
    void FNet::Follow(AKart& K, int32 I, double At, float Dt) const
    {
        if (!Fresh(I)) return; const FPuppet& U = Do->Puppets[I]; auto& S = K.Sim;
        // Where the owner has the kart by now: on along the same curve for as long as the news took to get here.
        const double Age = FMath::Clamp(At - U.At, -.05, Farthest), Bend = FMath::Clamp(double(U.Turn) * Age, -.7, .7);
        const FQuat Half(FVector::UpVector, Bend * .5), Full(FVector::UpVector, Bend); const FVector P = U.P + Half.RotateVector(U.V) * Age, V = Full.RotateVector(U.V); const FQuat Q = Full * U.Q;
        FVector Off = P - S.Pose.P; const double Far = Off.Size();
        if (Far > 7 || (U.Flags & Put && Far > .6)) { S.Pose.P = P; S.Pose.Q = Q; S.Last = S.Pose; S.V = V; S.W = FVector(0, 0, U.Turn); float Side; K.Along = Mode.Course().Along(P, K.Along, Far > 20 ? Mode.Course().Length : 26.f, Side); K.Side = Side; return; }
        // The springs keep it on the ground by themselves; only a real difference in height is made up.
        if (FMath::Abs(Off.Z) < .25) Off.Z = 0;
        // Ease small network jitter. Catch a real change of lane before the next contact.
        const double Blend = FMath::Clamp((Far - .22) / 1.8, 0., 1.);
        const double Near = 1 - FMath::Exp(-Dt * (6. + 7. * Blend)), Quick = 1 - FMath::Exp(-Dt * (10. + 5. * Blend)); S.Pose.P += Off * Near; S.V.X += (V.X - S.V.X) * Quick; S.V.Y += (V.Y - S.V.Y) * Quick; if (Off.Z != 0) S.V.Z += (V.Z - S.V.Z) * Quick;
        S.Pose.Q = FQuat::Slerp(S.Pose.Q, Q, Quick).GetNormalized(); S.W.Z += (U.Turn - S.W.Z) * Quick;
    }
    void FNet::Report(double At)
    {
        auto& D = *Do; const double T = FPlatformTime::Seconds(); if (Now != EOnline::Racing || !D.bOpen || At < -2 || T < D.NextSend) return; D.NextSend = FMath::Max(D.NextSend + SendGap, T - SendGap);
        TArray<uint8, TInlineAllocator<336>> Out; Out.SetNumUninitialized(sizeof(FHead)); FHead H; H.Race = uint8(D.Race & 255); H.Ms = FMath::RoundToInt(At * 1000);
        for (int32 I = 0; I < Mode.Karts.Num(); ++I)
        {
            const AKart& K = *Mode.Karts[I]; if (K.bRemote) continue; const auto& S = K.Sim; FState X; X.Kart = uint8(I); X.Flags = (K.Input.Throttle > .3f ? Gas : 0) | (K.Input.Brake > .3f ? Brake : 0) | (K.Input.Hand ? Hand : 0) | (K.Ghost > 1.9f ? Put : 0) | (K.bDone ? Home : 0) | (K.Ghost > 0 ? Ghostly : 0);
            X.Steer = int8(FMath::RoundToInt(FMath::Clamp(K.Input.Steer, -1.f, 1.f) * 127)); X.Item = K.ItemRoll > 0 ? -1 : int8(K.Item); auto Small = [](double V) { return int16(FMath::Clamp(FMath::RoundToInt(V), -32767, 32767)); }; auto Tenths = [](float V) { return uint8(FMath::Clamp(FMath::CeilToInt(V * 10), 0, 255)); };
            for (int32 A = 0; A < 3; ++A) { X.P[A] = FMath::RoundToInt32(S.Pose.P[A] * 1000); X.V[A] = Small(S.V[A] * 100); } X.Q[0] = Small(S.Pose.Q.X * 32767); X.Q[1] = Small(S.Pose.Q.Y * 32767); X.Q[2] = Small(S.Pose.Q.Z * 32767); X.Q[3] = Small(S.Pose.Q.W * 32767); X.Turn = Small(S.W.Z * 1000);
            X.Left[0] = Tenths(S.Boost); X.Left[1] = Tenths(S.SpinOut); X.Left[2] = Tenths(K.Shield); X.Left[3] = Tenths(K.Schug);
            X.Left[4] = Tenths(K.Smoke); X.Left[5] = Tenths(K.Arak); X.Left[6] = Tenths(K.Ride); X.Left[7] = Tenths(K.Mercy); Out.Append(reinterpret_cast<const uint8*>(&X), sizeof X); ++H.Count;
        }
        if (!H.Count) return; FMemory::Memcpy(Out.GetData(), &H, sizeof H); D.Socket->Send(Out.GetData(), Out.Num(), true);
    }
}
