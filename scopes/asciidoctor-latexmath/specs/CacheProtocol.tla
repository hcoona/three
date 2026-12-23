----------------------------- MODULE CacheProtocol ---------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS RenderDecisions

CONSTANTS Policy, SameFamilyOverride, SecondRequestBypasses, VerifyMetadata, VerifyMetadataShape
ASSUME /\ Policy \in CachePolicies
       /\ VerifyMetadataShape \in BOOLEAN

VARIABLES locks, artifacts, metadata, workers
vars == <<locks, artifacts, metadata, workers>>

Clients == 1..3
Empty == 0
Damaged == 4
ClientOrEmpty == Clients \cup {Empty}
ArtifactValues == ClientOrEmpty \cup {Damaged}
MetadataValues == [artifact : ClientOrEmpty, readable : BOOLEAN]
EmptyMetadata == [artifact |-> Empty, readable |-> FALSE]
Input(client) ==
    IF client # 2 THEN ExamplePdfRequest
    ELSE IF SameFamilyOverride THEN ExampleCommandOverride ELSE ExampleXeLatexRequest
UsesCache(client) == ~(client = 2 /\ SecondRequestBypasses)
Key(client) == CacheKey(Policy, Input(client))
Keys == {Key(client) : client \in Clients}

Active == {"lookup", "rendering", "staged", "artifact-published"}
Phases == Active \cup {"waiting", "hit", "complete", "failed", "interrupted"}
Init ==
    /\ locks = [key \in Keys |-> Empty]
    /\ artifacts = [key \in Keys |-> Empty]
    /\ metadata = [key \in Keys |-> EmptyMetadata]
    /\ workers = [client \in Clients |->
                      [ phase |-> "waiting", startedRender |-> FALSE, result |-> Empty,
                        readArtifact |-> Empty, readMetadata |-> EmptyMetadata ]]

Acquire(client) ==
    /\ UsesCache(client)
    /\ workers[client].phase = "waiting"
    /\ locks[Key(client)] = Empty
    /\ locks' = [locks EXCEPT ![Key(client)] = client]
    /\ workers' = [workers EXCEPT ![client].phase = "lookup"]
    /\ UNCHANGED <<artifacts, metadata>>

LockFailure(client) ==
    /\ UsesCache(client)
    /\ workers[client].phase = "waiting"
    /\ locks[Key(client)] # Empty
    /\ workers' = [workers EXCEPT ![client].phase = "failed"]
    /\ UNCHANGED <<locks, artifacts, metadata>>

ReadCache(client) ==
    LET key == Key(client)
        artifact == artifacts[key]
        record == metadata[key]
        hit == IF VerifyMetadata
               THEN /\ artifact \in Clients
                    /\ artifact = record.artifact
                    /\ (record.readable \/ ~VerifyMetadataShape)
               ELSE artifact # Empty
    IN  /\ workers[client].phase = "lookup"
        /\ locks[key] = client
        /\ workers' = [workers EXCEPT
                   ![client].phase = IF hit THEN "hit" ELSE "rendering",
                   ![client].startedRender = ~hit,
                   ![client].result = IF hit THEN artifact ELSE Empty,
                   ![client].readArtifact = artifact,
                   ![client].readMetadata = record]
        /\ locks' = IF hit THEN [locks EXCEPT ![key] = Empty] ELSE locks
        /\ UNCHANGED <<artifacts, metadata>>

StartBypass(client) ==
    /\ ~UsesCache(client)
    /\ workers[client].phase = "waiting"
    /\ workers' = [workers EXCEPT ![client].phase = "rendering", ![client].startedRender = TRUE]
    /\ UNCHANGED <<locks, artifacts, metadata>>

FinishRender(client) ==
    /\ workers[client].phase = "rendering"
    /\ workers' = IF UsesCache(client)
                  THEN [workers EXCEPT ![client].phase = "staged"]
                  ELSE [workers EXCEPT ![client].phase = "complete", ![client].result = client]
    /\ UNCHANGED <<locks, artifacts, metadata>>

PublishArtifact(client) ==
    /\ workers[client].phase = "staged"
    /\ locks[Key(client)] = client
    /\ artifacts' = [artifacts EXCEPT ![Key(client)] = client]
    /\ workers' = [workers EXCEPT ![client].phase = "artifact-published"]
    /\ UNCHANGED <<locks, metadata>>

PublishMetadata(client) ==
    /\ workers[client].phase = "artifact-published"
    /\ locks[Key(client)] = client
    /\ metadata' = [metadata EXCEPT ![Key(client)] = [artifact |-> client, readable |-> TRUE]]
    /\ locks' = [locks EXCEPT ![Key(client)] = Empty]
    /\ workers' = [workers EXCEPT ![client].phase = "complete", ![client].result = client]
    /\ UNCHANGED artifacts

Interrupt(client) ==
    /\ workers[client].phase \in Active
    /\ locks' = IF UsesCache(client) THEN [locks EXCEPT ![Key(client)] = Empty] ELSE locks
    /\ workers' = [workers EXCEPT ![client].phase =
                       IF @ = "artifact-published" THEN "interrupted" ELSE "failed"]
    /\ UNCHANGED <<artifacts, metadata>>

Damage(key) ==
    /\ locks[key] = Empty
    /\ artifacts[key] \in Clients
    /\ artifacts[key] = metadata[key].artifact
    /\ artifacts' = [artifacts EXCEPT ![key] = Damaged]
    /\ UNCHANGED <<locks, metadata, workers>>

DamageMetadata(key) ==
    /\ locks[key] = Empty
    /\ artifacts[key] \in Clients
    /\ artifacts[key] = metadata[key].artifact
    /\ metadata[key].readable
    /\ metadata' = [metadata EXCEPT ![key].readable = FALSE]
    /\ UNCHANGED <<locks, artifacts, workers>>

Next ==
    \/ \E client \in Clients :
        \/ Acquire(client) \/ LockFailure(client) \/ ReadCache(client) \/ StartBypass(client)
        \/ FinishRender(client) \/ PublishArtifact(client) \/ PublishMetadata(client) \/ Interrupt(client)
    \/ \E key \in Keys : Damage(key)
    \/ \E key \in Keys : DamageMetadata(key)

Spec == Init /\ [][Next]_vars

TypeOK ==
    /\ locks \in [Keys -> ClientOrEmpty]
    /\ artifacts \in [Keys -> ArtifactValues]
    /\ metadata \in [Keys -> MetadataValues]
    /\ workers \in [Clients -> [phase : Phases, startedRender : BOOLEAN, result : ArtifactValues,
                                readArtifact : ArtifactValues, readMetadata : MetadataValues]]

LockCoversCacheAccess ==
    /\ \A client \in Clients :
           (UsesCache(client) /\ workers[client].phase \in Active) <=> locks[Key(client)] = client
    /\ \A key \in Keys : IF locks[key] \in Clients THEN Key(locks[key]) = key ELSE TRUE

HitRequiresCompleteEntry ==
    \A client \in Clients : workers[client].phase = "hit" =>
        /\ workers[client].result \in Clients
        /\ workers[client].result = workers[client].readArtifact
        /\ workers[client].result = workers[client].readMetadata.artifact
        /\ workers[client].readMetadata.readable

HitSkipsRender ==
    \A client \in Clients : workers[client].phase = "hit" => ~workers[client].startedRender

WarmEntryIsReused ==
    \A client \in Clients :
        (/\ workers[client].readArtifact \in Clients
         /\ workers[client].readArtifact = workers[client].readMetadata.artifact
         /\ workers[client].readMetadata.readable) => workers[client].phase = "hit"

HitIsCompatible ==
    \A client \in Clients :
        IF workers[client].phase = "hit"
        THEN Compatible(Policy, Input(client), Input(workers[client].result))
        ELSE TRUE

BypassSkipsCache ==
    \A client \in Clients : ~UsesCache(client) =>
        /\ workers[client].readArtifact = Empty
        /\ workers[client].readMetadata = EmptyMetadata
        /\ workers[client].phase # "hit"
        /\ \A key \in Keys : client \notin {locks[key], artifacts[key], metadata[key].artifact}

CacheSafety ==
    /\ TypeOK
    /\ LockCoversCacheAccess
    /\ HitRequiresCompleteEntry
    /\ HitSkipsRender
    /\ WarmEntryIsReused
    /\ HitIsCompatible
    /\ BypassSkipsCache

HitUsesConfiguredEngine ==
    \A client \in Clients : workers[client].phase = "hit" =>
        EngineIdentity(CommandCache, Input(client)) =
            EngineIdentity(CommandCache, Input(workers[client].result))

NeverHits == \A client \in Clients : workers[client].phase # "hit"

NeverRepairsOrphan ==
    ~\E writer, reader \in Clients :
        /\ workers[writer].phase = "interrupted"
        /\ workers[reader].phase = "complete"
        /\ workers[reader].readArtifact = writer
        /\ workers[reader].readMetadata.artifact # writer

NeverRepairsMalformedMetadata ==
    ~\E reader \in Clients :
        /\ workers[reader].phase = "complete"
        /\ workers[reader].readArtifact \in Clients
        /\ workers[reader].readArtifact = workers[reader].readMetadata.artifact
        /\ ~workers[reader].readMetadata.readable

=============================================================================
