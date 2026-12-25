#pragma once

#include "CoreMinimal.h"

#if UE_BUILD_DEBUG || UE_BUILD_DEVELOPMENT
#include "Components/SceneComponent.h"
#include "GameFramework/Actor.h"
#include "HAL/PlatformMemory.h"
#include "Policies/CondensedJsonPrintPolicy.h"
#include "Serialization/JsonWriter.h"

namespace RuntimeMemorySample
{
    inline bool Capture(const AActor* Target, const FString& StableId,
                        const FString& Session, int32 Sample, FString& OutJson)
    {
        OutJson.Reset();
        if (!IsInGameThread() || !IsValid(Target) || Target->IsActorBeingDestroyed()
            || !IsValid(Target->GetRootComponent()) || Sample < 0
            || StableId.TrimStartAndEnd().IsEmpty() || Session.TrimStartAndEnd().IsEmpty())
        {
            return false;
        }

        const double Height = Target->GetActorLocation().Z;
        if (!FMath::IsFinite(Height))
        {
            return false;
        }
        const bool bHidden = Target->IsHidden();
        const FPlatformMemoryStats Stats = FPlatformMemory::GetStats();

        FString Payload;
        auto Writer = TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Payload);
        Writer->WriteObjectStart();
        Writer->WriteValue(TEXT("engine"), TEXT("unreal"));
        Writer->WriteValue(TEXT("session"), Session);
        Writer->WriteValue(TEXT("sample"), Sample);
        Writer->WriteObjectStart(TEXT("memory_bytes"));
        if (Stats.UsedPhysical > 0)
        {
            Writer->WriteValue(TEXT("used_physical"), static_cast<int64>(Stats.UsedPhysical));
        }
        Writer->WriteObjectEnd();
        Writer->WriteArrayStart(TEXT("objects"));
        Writer->WriteObjectStart();
        Writer->WriteValue(TEXT("id"), StableId);
        Writer->WriteObjectStart(TEXT("fields"));
        Writer->WriteValue(TEXT("hidden"), bHidden);
        Writer->WriteValue(TEXT("world_z"), Height);
        Writer->WriteObjectEnd();
        Writer->WriteObjectEnd();
        Writer->WriteArrayEnd();
        Writer->WriteObjectEnd();
        if (!Writer->Close())
        {
            return false;
        }
        OutJson = MoveTemp(Payload);
        return true;
    }
}
#endif
