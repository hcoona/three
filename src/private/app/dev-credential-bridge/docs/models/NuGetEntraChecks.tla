-------------------------- MODULE NuGetEntraChecks --------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS NuGetEntraRequest

ConfiguredCall ==
    \A c \in child :
        /\ c.source = input.source /\ c.scope = "ado-default"
        /\ c.gui = (~input.nonInteractive /\ input.canShowDialog)
        /\ c.renew = input.retry
        /\ (input.retry => SupportsRenewal)
        /\ \E b \in Config : b.source = c.source /\ b.email = c.email /\ b.profile = c.profile /\ b.tenant = c.tenant
SafeReply ==
    [][(outcome = "pending" /\ outcome' \in Delivered) =>
       /\ outcome' = "basic"
       /\ \E c \in child, r \in report :
            /\ r.exit = "0" /\ r.email = c.email /\ r.tenant = c.tenant
            /\ (r.frame = "silent" \/ (r.frame = "interactive" /\ ~input.nonInteractive /\ input.canShowDialog))
    ]_Vars

With(step) == Next \/ (outcome = "pending" /\ UNCHANGED <<input, operatorAccount>> /\ step)
HostOnly == With(\E b \in Config : Start(b, AllowUI, input.retry))
RetryReuses == With(\E b \in Matches : Matches = {b} /\ Start(b, AllowUI, FALSE))
IgnoresCapability == With(\E b \in Matches : Matches = {b} /\ Start(b, AllowUI, input.retry))
IgnoresNonInteractive == With(\E b \in Matches : Matches = {b} /\ Start(b, input.canShowDialog, input.retry))
AcceptsUnconfirmed == With(\E r \in report, c \in child : r.frame = "silent" /\ r.email = c.email
                           /\ r.tenant = c.tenant /\ Finish("basic"))
AnyAuthType == With(\E c \in child, r \in report : Usable(c, r) /\ c.email = r.email /\ Finish("unrestricted"))

NoSecondAccountRetry ==
    ~(input.source = "shared-feed" /\ operatorAccount = "bob" /\ input.retry /\ input.nonInteractive
      /\ outcome = "basic" /\ \E c \in child : c.profile = "bob-profile" /\ c.tenant = "tenant-b" /\ c.renew /\ ~c.gui)
NoPermittedPrompt ==
    [][~(outcome' = "basic" /\ interactive /\ AllowUI /\ \E r \in report : r.frame = "interactive")]_Vars
=============================================================================
