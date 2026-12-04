------------------------- MODULE RenderDecisionsCheck -------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS RenderDecisions

CONSTANTS AssumeDefaultsInstalled, PreferElementCacheSetting
VARIABLES probe, cacheSettings

PngRequest == [ExamplePdfRequest EXCEPT !.format = "png"]

Requests ==
    { ExamplePdfRequest, ExampleXeLatexRequest, PngRequest,
      [ExamplePdfRequest EXCEPT !.version = "v2"],
      [ExamplePdfRequest EXCEPT !.content = "formula-b"],
      [ExamplePdfRequest EXCEPT !.format = "svg"],
      [ExamplePdfRequest EXCEPT !.preamble = "preamble-b"],
      [ExamplePdfRequest EXCEPT !.fontSize = "12pt"],
      [ExamplePdfRequest EXCEPT !.entryType = "inline"],
      ExampleCommandOverride,
      [ExamplePdfRequest EXCEPT !.toolVersion = "tool-v2"],
      [ExamplePdfRequest EXCEPT !.ppi = 150],
      [PngRequest EXCEPT !.ppi = 150] }

Formats == {"pdf", "svg", "png"}
Defaults == {"dvisvgm", "pdf2svg", "pdftoppm", "magick", "gs"}
OverrideOptions(format) ==
    {ConverterOrder(format)[i] : i \in DOMAIN ConverterOrder(format)}
        \cup {Absent, "custom"}

ToolProbes ==
    UNION {[format : {format}, installed : SUBSET (Defaults \cup {"custom"}),
            override : OverrideOptions(format)] : format \in Formats}

CacheSettings == [noCache : BOOLEAN, element : {Absent, "on", "off"}, document : {Absent, "on", "off"}]
DefaultProbe == [format |-> "pdf", installed |-> {}, override |-> Absent]
DefaultCacheSettings == [noCache |-> FALSE, element |-> Absent, document |-> Absent]

Init ==
    \/ /\ probe \in ToolProbes
       /\ cacheSettings = DefaultCacheSettings
    \/ /\ probe = DefaultProbe
       /\ cacheSettings \in CacheSettings

FallbackOnly ==
    /\ probe = [format |-> "svg", installed |-> {"pdf2svg"}, override |-> Absent]
    /\ cacheSettings = DefaultCacheSettings

ConflictingCacheSettings ==
    /\ probe = DefaultProbe
    /\ cacheSettings = [noCache |-> TRUE, element |-> "on", document |-> Absent]

Next == UNCHANGED <<probe, cacheSettings>>

KeyMatchesCompatibility ==
    \A policy \in CachePolicies, requested, produced \in Requests :
        (CacheKey(policy, requested) = CacheKey(policy, produced))
            <=> Compatible(policy, requested, produced)

CachePoliciesAreIsolated ==
    \A left, right \in CachePolicies, requested, produced \in Requests :
        left # right => CacheKey(left, requested) # CacheKey(right, produced)

TargetStemCompatibility ==
    /\ TargetStem(CommandCache, ExamplePdfRequest) = TargetStem(CommandCache, PngRequest)
    /\ TargetStem(CommandCache, ExamplePdfRequest) =
         TargetStem(CommandCache, [ExamplePdfRequest EXCEPT !.version = "v2"])
    /\ TargetStem(CommandCache, PngRequest) #
         TargetStem(CommandCache, [PngRequest EXCEPT !.ppi = 150])
    /\ TargetStem(CommandCache, ExamplePdfRequest) # TargetStem(CommandCache, ExampleXeLatexRequest)
    /\ TargetStem(CommandCache, ExamplePdfRequest) # TargetStem(CommandCache, ExampleCommandOverride)

CheckedCacheEnabled(noCache, element, document) ==
    IF PreferElementCacheSetting /\ element # Absent
    THEN element = "on"
    ELSE CacheEnabled(noCache, element, document)

CacheOptionPrecedence ==
    LET noCache == cacheSettings.noCache
        element == cacheSettings.element
        document == cacheSettings.document
    IN
        CheckedCacheEnabled(noCache, element, document) =
            ( /\ ~noCache
              /\ element # "off"
              /\ (element = "on" \/ document # "off") )

DetectedTools ==
    IF AssumeDefaultsInstalled /\ probe.override = Absent
    THEN probe.installed \cup Defaults
    ELSE probe.installed

ConverterUsesInstalledTool ==
    LET selected == Converter(probe.format, DetectedTools, probe.override)
        order == ConverterOrder(probe.format)
    IN  CASE probe.format = "pdf" -> selected = Absent
          [] probe.override # Absent ->
                 selected = IF probe.override \in probe.installed THEN probe.override ELSE Absent
          [] selected = Absent -> \A i \in DOMAIN order : order[i] \notin probe.installed
          [] OTHER ->
                 \E i \in DOMAIN order :
                     /\ selected = order[i]
                     /\ selected \in probe.installed
                     /\ \A earlier \in 1..(i - 1) : order[earlier] \notin probe.installed

FormatStagePlan ==
    LET expected == [pdf |-> <<"compile">>, svg |-> <<"compile", "convert-svg">>,
                     png |-> <<"compile", "convert-png">>]
    IN Stages(probe.format) = expected[probe.format]

=============================================================================
