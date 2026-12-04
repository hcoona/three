--------------------------- MODULE RenderDecisions ---------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS Naturals, Sequences

Absent == "absent"
SharedCache == "shared"
EngineCache == "engine"
CommandCache == "command"
CachePolicies == {SharedCache, EngineCache, CommandCache}

EffectivePpi(request) == IF request.format = "png" THEN request.ppi ELSE 0

EngineIdentity(policy, request) ==
    [ family |-> IF policy = SharedCache THEN Absent ELSE request.engine,
      command |-> IF policy = CommandCache THEN request.command ELSE Absent ]

CacheKey(policy, request) ==
    [ base |-> <<request.version, request.content, request.format,
                 request.preamble, request.fontSize, EffectivePpi(request),
                 request.entryType>>,
      policy |-> policy,
      engine |-> EngineIdentity(policy, request) ]

TargetPpi(request) ==
    IF request.format = "png" /\ request.ppi # 300 THEN request.ppi ELSE 0

TargetStem(policy, request) ==
    <<request.content, request.preamble, request.fontSize, request.entryType,
      EngineIdentity(policy, request), TargetPpi(request)>>

\* Compare request semantics with production provenance independently of the key.
Compatible(policy, requested, produced) ==
    /\ requested.version = produced.version
    /\ requested.content = produced.content
    /\ requested.format = produced.format
    /\ requested.preamble = produced.preamble
    /\ requested.fontSize = produced.fontSize
    /\ requested.entryType = produced.entryType
    /\ (requested.format # "png" \/ requested.ppi = produced.ppi)
    /\ (policy = SharedCache \/ requested.engine = produced.engine)
    /\ (policy # CommandCache \/ requested.command = produced.command)

CacheEnabled(noCacheOption, elementSetting, documentSetting) ==
    CASE noCacheOption -> FALSE
      [] elementSetting # Absent -> elementSetting = "on"
      [] OTHER -> documentSetting # "off"

ConverterOrder(format) ==
    CASE format = "svg" -> <<"dvisvgm", "pdf2svg">>
      [] format = "png" -> <<"pdftoppm", "magick", "gs">>
      [] OTHER -> <<>>

Converter(format, installed, override) ==
    LET order == ConverterOrder(format)
        available == {i \in DOMAIN order : order[i] \in installed}
    IN  CASE format = "pdf" -> Absent
          [] override # Absent -> IF override \in installed THEN override ELSE Absent
          [] available = {} -> Absent
          [] OTHER -> order[CHOOSE i \in available : \A j \in available : i <= j]

Stages(format) ==
    CASE format = "svg" -> <<"compile", "convert-svg">>
      [] format = "png" -> <<"compile", "convert-png">>
      [] OTHER -> <<"compile">>

\* The finite configurations share these input representatives.
ExamplePdfRequest ==
    [ version |-> "v1", content |-> "formula-a", format |-> "pdf",
      preamble |-> "preamble-a", fontSize |-> "10pt", ppi |-> 300,
      entryType |-> "block", engine |-> "pdflatex", command |-> "pdf-default",
      toolVersion |-> "tool-v1" ]

ExampleXeLatexRequest ==
    [ExamplePdfRequest EXCEPT !.engine = "xelatex", !.command = "xe-default"]

ExampleCommandOverride == [ExamplePdfRequest EXCEPT !.command = "pdf-custom"]

=============================================================================
