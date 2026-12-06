--------------------------- MODULE GitEntraChecks ---------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS GitEntraRequest

WithMutation(step) == Next \/ (outcome = "pending" /\ UNCHANGED input /\ step)
WithoutCapability ==
    WithMutation(child = {} /\ input.operation = "get" /\ Cardinality(Matches) = 1 /\ Launch)
WrongExit ==
    WithMutation(\E c \in child, r \in reply :
        r.shape = "silentWam" /\ MatchesIdentity(c, r) /\ Finish("ephemeralBearer"))
UnsafeBearer ==
    WithMutation(\E c \in child, r \in reply :
        r.exit = "0" /\ r.shape \in {"unsafeBearer", "wrongTokenType"}
        /\ MatchesIdentity(c, r) /\ Finish("ephemeralBearer"))
NonEphemeral ==
    WithMutation(\E c \in child, r \in reply : Accepts(c, r) /\ Finish("bearer"))

ConfiguredInvocation ==
    \A c \in child :
        /\ c.destination = input.target /\ c.scope = "ado-default" /\ c.strategy = "silentOnly"
        /\ \E b \in Configuration : b.organization = c.destination /\ b.email = c.email
                                    /\ b.profilePath = c.profile /\ b.tenant = c.tenant
CapabilityBeforeCall == child # {} => Eligible
CompleteSuccessBeforeReply ==
    [][(outcome = "pending" /\ outcome' \in BearerReplies) =>
       \E c \in child, r \in reply : r.exit = "0" /\ r.shape = "silentWam" /\ r.email = c.email /\ r.tenant = c.tenant]_Vars
BearerFieldIsSafe ==
    [][(outcome = "pending" /\ outcome' \in BearerReplies) =>
       \A r \in reply : r.shape \notin {"wrongTokenType", "unsafeBearer"}]_Vars
EphemeralOnly == outcome # "bearer"
SecondAccountNeverReceives ==
    ~(input.target = "shared" /\ input.username = "bob" /\ outcome = "ephemeralBearer"
      /\ \E c \in child : c.profile = "second-profile" /\ c.tenant = "tenant-two")
=============================================================================
