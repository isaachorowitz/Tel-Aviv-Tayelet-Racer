#pragma once
#include "CoreMinimal.h"
#include "Dom/JsonObject.h"

/** The web page around the browser version: the engine there has no web requests and no folders of the player's own. */
namespace Race::Page
{
#if PLATFORM_WASM
    /** Hand the game state and saved player ID to the browser counter. */
    void Beat(const FString& Json);
    /** Hands a finished picture to the browser as a download. */
    void Keep(const FString& Name, const TArray64<uint8>& Png);
    /** The room number in the address the player opened, "create" when it asks for a new room, or nothing. */
    FString RoomAsked();
#endif
    /** Where the rooms are: the website, or the page's own host while testing on this computer. */
    FString Home();
    /** Asks the website for a room. Then gets its number, or minus the web error, or -1 with no answer at all. */
    void NewRoom(const FString& Url, TFunction<void(int32)> Then);
    /** True on a French keyboard, where the keys in the places of W, A, S and D say Z, Q, S and D. */
    bool Azerty();
    /** What this player's keyboard types with the key in the place of this letter on an American one. */
    TCHAR Key(TCHAR Letter);
    /** Once a frame. */
    void Step();
    void ClubRequest(const FString& Path, const FString& Token, const FString& Body, TFunction<void(TSharedPtr<FJsonObject>)> Done);
    FString ClubValue(const FString& Name);
    void ClubStep();
    /** Offers the link: copies it, on every platform. */
    void Share(const FString& Words, const FString& Link);
}
