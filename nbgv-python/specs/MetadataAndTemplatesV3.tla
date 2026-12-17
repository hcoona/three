----------------------- MODULE MetadataAndTemplatesV3 -----------------------
EXTENDS NbgvPep440Rules

\* One observation per state. Use A's actual projection on tokenized facts.
VARIABLES example, outcome
vars == <<example, outcome>>
A == INSTANCE VersionProjectionV3

Names == {"SemVer2", "semver2", "NpmPackageVersion", "npm-package-version",
          "NuGetPackageVersion", "nuget_package_version", "SimpleVersion",
          "simple_version", "Version", "version", "SemVer1",
          "AssemblyInformationalVersion", "Custom", "pep440"}
Field(s) ==
    CASE s = "semver2" -> "SemVer2"
      [] s = "npm-package-version" -> "NpmPackageVersion"
      [] s = "nuget_package_version" -> "NuGetPackageVersion"
      [] s = "simple_version" -> "SimpleVersion"
      [] s = "version" -> "Version"
      [] OTHER -> s
NuGetModes == {"v1", "v1-revision", "v2", "v2-build", "v2-minor", "v2-revision"}
Choices == {x \in [name : Names, mode : NuGetModes] :
              Field(x.name) = "NuGetPackageVersion" \/ x.mode = "v2"}
Plain(core) == [core |-> core, pre |-> <<>>, build |-> <<>>]
NuGet(j, mode) ==
    LET v == IF mode \in {"v1", "v1-revision"} THEN 1 ELSE 2
        precision == IF mode \in {"v1-revision", "v2-revision"} THEN "revision" ELSE "build"
        ng == EvalNuGetField(j, v, precision)
    IN  IF mode = "v2-minor" THEN [ng EXCEPT !.core[3] = 0] ELSE ng
Raw(j, choice) ==
    CASE Field(choice.name) = "SimpleVersion" -> Plain(j.simpleVersion)
      [] Field(choice.name) = "Version" -> Plain(j.version)
      [] Field(choice.name) = "NuGetPackageVersion" -> NuGet(j, choice.mode)
      [] Field(choice.name) = "SemVer1" -> j.semVer1
      [] Field(choice.name) = "AssemblyInformationalVersion" -> j.infoVersion
      [] OTHER -> j.semVer2  \* Even a byte-identical custom field is unsupported.

\* The input adapter owns presence, JSON types, unambiguous lookup and lexing.
\* Represent an unavailable required fact with ready = FALSE.
Payload(c) ==
    LET j == EvalNbgvJson(c.shape, c.recipe, c.height, c.offset, c.pub, "digit-sha", c.meta)
        r == Raw(j, c.choice)
        k == CASE c.fault = "no-file" -> [j EXCEPT !.versionFileFound = FALSE]
               [] c.fault = "core" -> [j EXCEPT !.versionMinor = 9]
               [] c.fault = "height" -> [j EXCEPT !.versionHeight = 9]
               [] c.fault = "metadata" -> [j EXCEPT !.buildMetadata = <<StrV("meta")>>]
               [] c.fault = "prefix" -> [j EXCEPT !.commitPrefix = "u"]
               [] c.fault = "pre" -> [j EXCEPT !.prereleaseNoHyphen = A!Numbered("rc", 2)]
               [] OTHER -> j
        value == IF c.fault = "selected" THEN [r EXCEPT !.core[1] = 9] ELSE r
    IN  [source |-> IF Field(c.choice.name) = "SemVer2" THEN [k EXCEPT !.semVer2 = value] ELSE k,
         ready |-> c.fault \notin {"missing", "ambiguous"}, selected |-> value]

Select(x, choice, channel, ep) ==
    LET j == x.source
        f == Field(choice.name)
        h == IF j.versionHeight = 0 THEN 0 ELSE j.versionHeight + j.versionHeightOffset
        base == A!Project(j, A!Standard, channel, ep)
        core == <<j.versionMajor, j.versionMinor, j.buildNumber>>
        final == j.publicRelease /\ j.prereleaseNoHyphen = <<>> /\ j.buildMetadata = <<>>
        numeric == Append(core, j.versionRevision)
    IN  IF ~x.ready \/ j.semVer2.core # core \/ j.semVer2.build # j.buildMetadata
           \/ (j.heightPosition = PosBuild /\ j.buildNumber # h)
        THEN Reject("facts")
        ELSE IF ~base.ok THEN base
        ELSE IF f \in {"SemVer2", "NpmPackageVersion", "NuGetPackageVersion"} THEN
            IF x.selected # j.semVer2 THEN Reject("mismatch")
            ELSE IF f = "NuGetPackageVersion" /\ choice.mode \notin {"v2", "v2-build"}
                 THEN Reject("nuget")
                 ELSE base
        ELSE IF f = "SimpleVersion" /\ final /\ x.selected = Plain(core) THEN base
        ELSE IF f = "Version" /\ final /\ x.selected = Plain(numeric) /\ j.versionRevision >= 0
                /\ (j.heightPosition = PosNone \/ (j.heightPosition = PosRevision /\ j.versionRevision = h))
             THEN FinalPep440(base.epoch, numeric)
        ELSE Reject("selector")

Matrix == [kind : {"select"}, choice : Choices, shape : CoreShapes,
           recipe : {"none", "beta-h", "dev-h", "beta-1-dev-h"}, pub : BOOLEAN,
           meta : BOOLEAN, channel : {"local", "public-index"}, height : {2},
           offset : {0}, fault : {"none"}, epoch : EpochConfigs]
Seed == [kind |-> "fault", choice |-> [name |-> "SemVer2", mode |-> "v2"],
         shape |-> "three-part", recipe |-> "none", pub |-> TRUE, meta |-> FALSE,
         channel |-> "local", height |-> 1, offset |-> 0, fault |-> "none", epoch |-> "unset"]
Faults ==
    {[Seed EXCEPT !.choice = s, !.fault = fault] :
        s \in Choices, fault \in {"no-file", "missing", "ambiguous", "core", "selected", "metadata", "pre"}}
    \cup {[Seed EXCEPT !.choice = s, !.pub = FALSE, !.fault = "prefix"] : s \in Choices}
    \cup {[Seed EXCEPT !.choice = s, !.shape = "two-part", !.fault = "height"] : s \in Choices}
    \cup {[Seed EXCEPT !.choice.name = "Version", !.fault = "height"]}
    \cup {[Seed EXCEPT !.choice = s, !.offset = -2] : s \in Choices}
Clamp == {[Seed EXCEPT !.kind = "clamp", !.shape = shape, !.height = 0,
                       !.offset = -2, !.choice = s] : shape \in CoreShapes, s \in Choices}

\* Values below denote imported Python elements. Spelling and escaping of
\* source literals must be exercised separately through the real writer.
Display == {"auto", "always", "never"}
PreText(p) ==
    CASE p = SomePre("a", 0) -> "a0" [] p = SomePre("b", 1) -> "b1"
      [] p = SomePre("b", 2) -> "b2" [] p = SomePre("rc", 1) -> "rc1"
LocalText(ts) ==
    CASE ts = <<StrV("g0481029"), StrV("meta")>> -> "g0481029.meta"
      [] ts = <<IntV(481029)>> -> "481029"
      [] Len(ts) = 1 /\ ts[1].kind = "str" -> ts[1].s
PepTuple(v, display) ==
    (IF display = "always" \/ (display = "auto" /\ v.epoch # 0) THEN <<IntV(v.epoch)>> ELSE <<>>)
    \o [i \in 1..Len(v.release) |-> IntV(v.release[i])]
    \o (IF v.pre.present THEN <<StrV(PreText(v.pre))>> ELSE <<>>)
    \o (IF v.post >= 0 THEN <<StrV("post"), IntV(v.post)>> ELSE <<>>)
    \o (IF v.dev >= 0 THEN <<StrV("dev"), IntV(v.dev)>> ELSE <<>>)
    \o (IF v.local # <<>> THEN <<StrV("+"), StrV(LocalText(v.local))>> ELSE <<>>)

ZeroCore == FinalPep440(0, <<1, 2, 0>>)
Checkout == "0481029000000000000000000000000000000000"
Bind(x, v) ==
    LET j == x.source
        m == [Version |-> Plain(j.version), version |-> Plain(j.version),
              GitCommitId |-> Checkout, PublicRelease |-> j.publicRelease]
        keys == DOMAIN m \cup {"normalized_version", "version_tuple"}
        fields == [k \in keys |->
                       CASE k = "version" -> x.selected
                         [] k = "normalized_version" -> v
                         [] k = "version_tuple" -> PepTuple(v, "auto")
                         [] OTHER -> m[k]]
    IN  [metadata |-> m, template |-> fields, normalized |-> v]

Selection(c, ep) ==
    LET x == Payload(c)
        v == Select(x, c.choice, c.channel, ep)
    IN  IF v.ok THEN Bind(x, v) ELSE [normalized |-> v]

PepExamples == {
    [input |-> ZeroCore, body |-> <<IntV(1), IntV(2), IntV(0)>>],
    [input |-> FinalPep440(2, <<1, 2, 3, 0>>), body |-> <<IntV(1), IntV(2), IntV(3), IntV(0)>>],
    [input |-> [ZeroCore EXCEPT !.dev = 2], body |-> <<IntV(1), IntV(2), IntV(0), StrV("dev"), IntV(2)>>],
    [input |-> [ZeroCore EXCEPT !.pre = SomePre("b", 2), !.dev = 0, !.epoch = 2,
                                !.local = <<StrV("g0481029"), StrV("meta")>>],
     body |-> <<IntV(1), IntV(2), IntV(0), StrV("b2"), StrV("dev"), IntV(0),
               StrV("+"), StrV("g0481029.meta")>>],
    [input |-> [ZeroCore EXCEPT !.post = 1, !.dev = 0,
                                !.local = <<CanonicalPep440LocalSeg(StrV("0481029"))>>],
     body |-> <<IntV(1), IntV(2), IntV(0), StrV("post"), IntV(1), StrV("dev"), IntV(0),
               StrV("+"), StrV("481029")>>]}
PepCases == [kind : {"pep"}, sample : PepExamples, display : Display]

\* Standalone callers may supply an unrelated Python version. Configured
\* profiles are exercised through Hatch with the phase from A's projection.
PreExamples == {
    [text |-> "", ts |-> <<>>, profile |-> A!Standard, expected |-> ""],
    [text |-> "alpha", ts |-> <<StrV("alpha")>>, profile |-> A!Bare, expected |-> "a0"],
    [text |-> "beta.1", ts |-> A!Numbered("beta", 1), profile |-> A!Standard, expected |-> "b1"],
    [text |-> "preview.2", ts |-> A!Numbered("preview", 2), profile |-> A!Preview, expected |-> "b2"],
    [text |-> "dev.2", ts |-> A!Numbered("dev", 2), profile |-> A!Standard, expected |-> "dev2"],
    [text |-> "beta.1.dev.2", ts |-> PrereleaseTokens("beta-1-dev-h", 2),
     profile |-> A!Standard, expected |-> "reject"]}
PreField == "PrereleaseVersionNoLeadingHyphen"
Alias == "prerelease_version_no_leading_hyphen"
TupleFields == {<<"short">>, <<"blank", "null">>, <<"missing">>,
                <<"short", "number", "flag", PreField, "blank", "null">>, <<Alias, "short", Alias>>}
Standalone == {s \in PreExamples : s.profile = A!Standard}
HatchPhase(c) ==
    LET j == A!IdentityInput([checkout |-> "digit-sha", tag |-> "g0481029", prefix |-> "g",
                              pre |-> c.sample.ts, meta |-> FALSE])
        public == [j EXCEPT !.publicRelease = TRUE, !.semVer2.pre = c.sample.ts]
        v == A!Project(IF c.flag THEN public ELSE j, c.sample.profile, "local", "unset")
    IN  PreText(v.pre)
NativeCases ==
    [kind : {"native"}, sample : Standalone, normalize : BOOLEAN, flag : BOOLEAN,
     fields : TupleFields, pythonPre : {"", "rc1"}]
    \cup {[c EXCEPT !.pythonPre = HatchPhase(c)] :
          c \in [kind : {"native"}, sample : PreExamples \ Standalone, normalize : BOOLEAN,
                 flag : BOOLEAN, fields : TupleFields, pythonPre : {""}]}
SourceText(d) == CASE d.pre.present -> PreText(d.pre) [] d.dev = 2 -> "dev2" [] d.dev = -1 -> ""
NativeTuple(c) ==
    LET d == A!Decode(c.sample.profile, c.sample.ts)
        replace == c.normalize /\ \E i \in 1..Len(c.fields) : c.fields[i] \in {Alias, PreField}
        pre == IF replace THEN SourceText(d) ELSE c.sample.text
        m == [short |-> StrV("0481029"), number |-> IntV(1), flag |-> BoolV(c.flag),
              blank |-> StrV(""), null |-> SkipV]
        get(f) == IF f \in {Alias, PreField} THEN StrV(pre) ELSE m[f]
    IN  IF (replace /\ ~d.ok) \/ "missing" \in {c.fields[i] : i \in 1..Len(c.fields)}
        THEN [ok |-> FALSE]
        ELSE [ok |-> TRUE, elements |-> SelectSeq([i \in 1..Len(c.fields) |-> get(c.fields[i])],
                                                    LAMBDA t : t # SkipV /\ t # StrV(""))]

Init ==
    \/ /\ example \in Matrix \cup Faults \cup Clamp
       /\ outcome = Selection(example, example.epoch)
    \/ /\ example \in PepCases /\ outcome = PepTuple(example.sample.input, example.display)
    \/ /\ example \in NativeCases /\ outcome = NativeTuple(example)
Spec == Init /\ [][UNCHANGED vars]_vars

\* Independent admission table over scenarios, before tokenization.
AdmissionLaw ==
    example.kind \in {"select", "clamp", "fault"} =>
        LET c == example
            name == c.choice.name
            clean == c.pub /\ c.recipe = "none" /\ ~c.meta
            full == name \in {"SemVer2", "semver2", "NpmPackageVersion", "npm-package-version"}
                    \/ (name \in {"NuGetPackageVersion", "nuget_package_version"} /\
                        c.choice.mode \in {"v2", "v2-build"})
            simple == name \in {"SimpleVersion", "simple_version"}
            dotnet == name \in {"Version", "version"}
            available == c.kind # "fault" /\ c.recipe # "beta-1-dev-h"
                         /\ (c.pub \/ c.recipe # "dev-h")
                         /\ (c.channel = "local" \/ (c.pub /\ ~c.meta))
            v == outcome.normalized
        IN  /\ (v.ok <=> available /\ (full \/ (clean /\ (simple \/ (dotnet /\ c.shape # "two-part")))))
            /\ (v.ok =>
                /\ Pep440Valid(v) /\ v.epoch = ResolveEpoch(c.epoch)
                /\ IF dotnet THEN v = FinalPep440(v.epoch, <<1, 2, 3, IF c.shape = "four-part" THEN 4 ELSE c.height>>)
                   ELSE v = A!Project(Payload(c).source, A!Standard, c.channel, c.epoch))

BindingLaw ==
    example.kind \in {"select", "clamp"} /\ outcome.normalized.ok =>
        LET x == Payload(example)
            v == outcome.normalized
            parts == outcome.template.version_tuple
            offset == IF example.epoch = "two" THEN 1 ELSE 0
        IN  /\ outcome.template.version = x.selected
            /\ outcome.template.normalized_version = v
            /\ (offset = 1 => parts[1] = IntV(2))
            /\ \A i \in 1..Len(v.release) : parts[i + offset] = IntV(v.release[i])
            /\ (~example.pub => parts[Len(parts)] =
                    StrV(IF example.meta THEN "g0481029.meta" ELSE "g0481029"))
            /\ outcome.template.Version = Plain(x.source.version)
            /\ outcome.metadata.version = outcome.template.Version
            /\ outcome.metadata.GitCommitId = Checkout
            /\ outcome.metadata.PublicRelease = example.pub
            /\ outcome.template.GitCommitId = Checkout /\ outcome.template.PublicRelease = example.pub
            /\ Selection(example, "zero") = Selection(example, "unset")

PepTupleLaw ==
    example.kind = "pep" =>
        LET e == example.sample.input.epoch
            withEpoch == IF e = 0 THEN {"always"} ELSE {"always", "auto"}
        IN  outcome = IF example.display \in withEpoch THEN <<IntV(e)>> \o example.sample.body
                      ELSE example.sample.body

NativeTupleLaw ==
    example.kind = "native" =>
        LET c == example
            pre == IF c.normalize THEN c.sample.expected ELSE c.sample.text
            part == IF pre = "" THEN <<>> ELSE <<StrV(pre)>>
            short == <<StrV("0481029")>>
            pair == Len(c.fields) = 3
            full == Len(c.fields) = 6
        IN  /\ (c.sample \notin Standalone => c.pythonPre = c.sample.expected)
            /\ (outcome.ok <=> c.fields # <<"missing">> /\ ~((pair \/ full) /\ pre = "reject"))
            /\ (outcome.ok =>
                  outcome.elements = CASE pair -> part \o short \o part
                                      [] full -> short \o <<IntV(1), BoolV(c.flag)>> \o part
                                      [] c.fields = <<"short">> -> short
                                      [] OTHER -> <<>>)

\* Deliberately false alternatives for regression controls.
CoreAloneIsSafe ==
    example.kind = "select" /\ example.choice.name = "SimpleVersion" /\
    example.pub /\ example.recipe = "beta-h" /\ ~example.meta =>
        LET j == Payload(example).source
        IN  Pep440Less(FinalPep440(0, j.simpleVersion), FinalPep440(0, j.semVer2.core))

AliasesLastIsSafe ==
    example.kind = "select" /\ outcome.normalized.ok =>
        [outcome.template EXCEPT !.version = outcome.metadata.version].version = Payload(example).selected
DigitCoercionIsSafe ==
    example.kind = "native" /\ example.fields = <<"short">> =>
        outcome.elements = <<IntV(481029)>>
SelectedPreIsSafe ==
    example.kind = "native" /\ example.normalize /\ example.sample.text = "beta.1" /\
    example.pythonPre = "rc1" /\ example.fields = <<Alias, "short", Alias>> =>
        outcome.elements[1] = StrV(example.pythonPre)
=============================================================================
