-------------------------- MODULE NuGetEntraChecks --------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS NuGetEntraRequest

ConfiguredCall ==
    \A c \in child :
        /\ c.source = input.source /\ c.scope = "ado-default"
        /\ c.gui = (~input.nonInteractive /\ input.canShowDialog)
        /\ \E b \in Config : b.source = c.source /\ b.email = c.email /\ b.profile = c.profile /\ b.tenant = c.tenant
\* A unique binding admits an acquisition on both initial and retry messages.
\* Local failure and cancellation remain possible before the child starts.
EligibleCallEnabled ==
    (outcome = "pending" /\ child = {} /\ \E b \in Matches : Matches = {b})
    => ENABLED (Next /\ child' # {})
SafeReply ==
    [][(outcome = "pending" /\ outcome' \in Delivered) =>
       /\ outcome' = "basic"
       /\ \E c \in child, r \in report :
            /\ r.exit = "0" /\ r.email = c.email /\ r.tenant = c.tenant
            /\ (r.frame = "silent" \/ (r.frame = "interactive" /\ ~input.nonInteractive /\ input.canShowDialog))
    ]_Vars

With(step) == Next \/ (outcome = "pending" /\ UNCHANGED <<input, operatorAccount>> /\ step)
HostOnly == With(\E b \in Config : Start(b, AllowUI))
AuthorityErased ==
    LET byIndex == {b \in Config : b.source.index = input.source.index /\ AccountMatches(b)}
    IN With(\E b \in byIndex : byIndex = {b} /\ Start(b, AllowUI))
IgnoresNonInteractive == With(\E b \in Matches : Matches = {b} /\ Start(b, input.canShowDialog))
AcceptsUnconfirmed == With(\E r \in report, c \in child : r.frame = "silent" /\ r.email = c.email
                           /\ r.tenant = c.tenant /\ Finish("basic"))
AnyAuthType == With(\E c \in child, r \in report : Usable(c, r) /\ c.email = r.email /\ Finish("unrestricted"))

NoSecondAccountRetry ==
    ~(input.source = SharedFeed /\ operatorAccount = "bob" /\ input.retry /\ input.nonInteractive
      /\ outcome = "basic" /\ \E c \in child : c.profile = "bob-profile" /\ c.tenant = "tenant-b" /\ ~c.gui)
NoPermittedPrompt ==
    [][~(outcome' = "basic" /\ interactive /\ AllowUI /\ \E r \in report : r.frame = "interactive")]_Vars
=============================================================================
