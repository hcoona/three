------------------------- MODULE VersionProjectionV3 -------------------------
EXTENDS NbgvPep440Rules

\* Selected 3.0 projection. The older TargetProject and its channel experiments
\* remain separate. Records here stand for already tokenized NBGV facts.
VARIABLES example, outcome
vars == <<example, outcome>>

Standard == [alpha |-> "alpha", beta |-> "beta", rc |-> "rc", implicit |-> FALSE]
Preview  == [Standard EXCEPT !.beta = "preview"]
Bare     == [Standard EXCEPT !.implicit = TRUE]
Reserved == {"dev", "post", "r", "rev"}
Labels == {"alpha", "beta", "ci", "pre", "preview", "rc"} \cup Reserved
\* Resolved configuration after overlaying user entries on Standard.
ValidProfile(p) ==
    /\ {p.alpha, p.beta, p.rc} \subseteq (Labels \ Reserved)
    /\ StrRank(p.alpha) < StrRank(p.beta) /\ StrRank(p.beta) < StrRank(p.rc)
    /\ p.implicit \in BOOLEAN

Phase(p, s) ==
    CASE s = p.alpha -> "a" [] s = p.beta -> "b" [] s = p.rc -> "rc" [] OTHER -> ""

Decode(p, ts) ==
    LET label == IF Len(ts) > 0 /\ ts[1].kind = "str" THEN ts[1].s ELSE ""
        tag   == Phase(p, label)
        index == IF Len(ts) = 2 /\ ts[2].kind = "int" THEN ts[2].n ELSE -1
    IN  IF ts = <<>> THEN [ok |-> TRUE, pre |-> NoPre, dev |-> -1]
        ELSE IF label = "dev" /\ index >= 0 THEN [ok |-> TRUE, pre |-> NoPre, dev |-> index]
        ELSE IF tag # "" /\ Len(ts) = 1 /\ p.implicit THEN
            [ok |-> TRUE, pre |-> SomePre(tag, 0), dev |-> -1]
        ELSE IF tag # "" /\ index >= (IF p.implicit THEN 1 ELSE 0) THEN
            [ok |-> TRUE, pre |-> SomePre(tag, index), dev |-> -1]
        ELSE [ok |-> FALSE, pre |-> NoPre, dev |-> -1]

\* The version commit may differ from the checkout commit under path filters.
\* Finite representatives for one prefix + hexadecimal token, including both
\* mixed IDs whose letters and digits separately concatenate to the same values.
GTags == {"g0481029", "gbe27895", "gccf1759", "gfc6527dd99", "gfcdd652799"}
UTags == {"u0481029", "uccf1759"}
Tags(prefix) == CASE prefix = "g" -> GTags [] prefix = "u" -> UTags [] OTHER -> {}
SourceAgrees(j) ==
    LET ts == j.semVer2.pre
        base == j.prereleaseNoHyphen
    IN  IF j.publicRelease THEN ts = base
        ELSE /\ Len(ts) = Len(base) + 1
             /\ SubSeq(ts, 1, Len(base)) = base
             /\ ts[Len(ts)] \in {StrV(s) : s \in Tags(j.commitPrefix)}

RevisionDev(j) ==
    IF j.heightPosition = PosRevision /\ j.versionHeight > 0
    THEN j.versionHeight + j.versionHeightOffset ELSE 0

Project(j, p, channel, ep) ==
    LET d == Decode(p, j.prereleaseNoHyphen)
        height == j.versionHeight + j.versionHeightOffset
        used == j.heightPosition = PosPrerelease \/
                (j.heightPosition \in {PosBuild, PosRevision} /\ j.versionHeight > 0)
        public == j.publicRelease
        meta == j.semVer2.build
    IN  IF ~ValidProfile(p) THEN Reject("profile")
        ELSE IF ~j.versionFileFound \/ (used /\ height < 0) THEN Reject("source")
        ELSE IF ~SourceAgrees(j) THEN Reject("identity")
        ELSE IF ~d.ok THEN Reject("prerelease")
        ELSE IF channel = "public-index" /\ (~public \/ meta # <<>>) THEN Reject("channel")
        ELSE IF ~public /\ d.dev >= 0 THEN Reject("dev-slot")
        ELSE LET local == IF public THEN meta ELSE <<j.semVer2.pre[Len(j.semVer2.pre)]>> \o meta
             IN  [FinalPep440(ResolveEpoch(ep), j.semVer2.core) EXCEPT
                      !.pre = d.pre, !.dev = IF public THEN d.dev ELSE RevisionDev(j),
                      !.local = [i \in 1..Len(local) |-> CanonicalPep440LocalSeg(local[i])]]

\* A finite profile table states expected validity independently of the guard.
Good == {Standard, Preview, [Standard EXCEPT !.beta = "ci"], [Standard EXCEPT !.beta = "pre"]}
Bad  == {[Standard EXCEPT !.alpha = "beta"], [Standard EXCEPT !.beta = "rc"],
         [Standard EXCEPT !.alpha = "beta", !.beta = "alpha"],
         [Standard EXCEPT !.beta = "rc", !.rc = "preview"],
         [Standard EXCEPT !.alpha = ""]} \cup
        {[Standard EXCEPT !.beta = s] : s \in Reserved}
Profiles == {[q EXCEPT !.implicit = b] : q \in Good \cup Bad, b \in BOOLEAN}
ExpectedProfiles == {[q EXCEPT !.implicit = b] : q \in Good, b \in BOOLEAN}
Numbers == {0, 1, 2, 9, 10}
Numbered(s, n) == <<StrV(s), IntV(n)>>
Inputs == {<<>>, <<IntV(1)>>, <<StrV("beta"), IntV(1), IntV(0)>>,
           <<StrV("beta"), IntV(1), StrV("dev"), IntV(2)>>} \cup
          {<<StrV(s)>> : s \in Labels} \cup {Numbered(s, n) : s \in Labels, n \in Numbers}
ExpectedPhaseInputs(p) ==
    LET labels == {p.alpha, p.beta, p.rc}
        first == IF p.implicit THEN 1 ELSE 0
    IN  {<<>>} \cup {Numbered(s, n) : s \in labels, n \in {x \in Numbers : x >= first}}
        \cup (IF p.implicit THEN {<<StrV(s)>> : s \in labels} ELSE {})

Fixed == EvalNbgvJson("three-part", "none", 1, 0, TRUE, "alpha-sha", FALSE)
PublicInput(ts) == [Fixed EXCEPT !.prereleaseNoHyphen = ts, !.semVer2.pre = ts]
PublicResult(p, ts) == Project(PublicInput(ts), p, "public-index", "unset")
VocabularyCases == [kind : {"mapping"}, profile : Profiles, tokens : Inputs]

\* Sample all producer shapes, including zero, negative offsets and the
\* unspecified revision sentinel. Other labels are covered in VocabularyCases.
BuildCases == {c \in [kind : {"build"}, shape : CoreShapes,
                      recipe : {"none", "alpha-h", "beta-1", "dev-h", "preview-h"},
                      height : RawHeights, offset : HeightOffsets, pub : BOOLEAN,
                      meta : BOOLEAN, channel : {"local", "public-index"}] :
                   ValidNbgvHeight(c.shape, c.recipe, c.height, c.offset)}
BuildInput(c, pub, sha) ==
    EvalNbgvJson(c.shape, c.recipe, c.height, c.offset, pub, sha, c.meta)
BuildProfile(c) == IF c.recipe = "preview-h" THEN Preview ELSE Standard
BuildResult(c) == Project(BuildInput(c, c.pub, "alpha-sha"), BuildProfile(c), c.channel, "two")

IdentityCases == [kind : {"identity"}, checkout : Commits, tag : GTags \cup UTags,
                  prefix : {"g", "u"}, pre : {<<>>, Numbered("beta", 1)}, meta : BOOLEAN]
IdentityInput(c) ==
    LET j == EvalNbgvJsonWithPrefix("three-part", "none", 1, 0, FALSE, c.checkout, c.meta, c.prefix)
    IN  [j EXCEPT !.prereleaseNoHyphen = c.pre, !.semVer2.pre = Append(c.pre, StrV(c.tag))]
IdentityResult(c) == Project(IdentityInput(c), Standard, "local", "unset")

Init ==
    \/ /\ example \in VocabularyCases /\ outcome = PublicResult(example.profile, example.tokens)
    \/ /\ example \in BuildCases /\ outcome = BuildResult(example)
    \/ /\ example \in IdentityCases /\ outcome = IdentityResult(example)
Spec == Init /\ [][UNCHANGED vars]_vars

AdmissionLaw ==
    example.kind = "mapping" =>
        LET p == example.profile
            ts == example.tokens
            devs == {Numbered("dev", n) : n \in Numbers}
        IN  /\ (ValidProfile(p) <=> p \in ExpectedProfiles)
            /\ (outcome.ok <=> p \in ExpectedProfiles /\ ts \in (ExpectedPhaseInputs(p) \cup devs))
            /\ (p \notin ExpectedProfiles => outcome.reason = "profile")
            /\ (outcome.ok => /\ outcome.local = <<>> /\ outcome.release = <<1, 2, 3>>
                               /\ (ts = <<>> => outcome = FinalPep440(0, <<1, 2, 3>>))
                               /\ (ts \in devs => outcome.dev = ts[2].n /\ outcome.pre = NoPre)
                               /\ (ts # <<>> /\ ts \notin devs =>
                                     LET tag == CASE ts[1].s = p.alpha -> "a" [] ts[1].s = p.beta -> "b"
                                                  [] OTHER -> "rc"
                                     IN outcome.pre = SomePre(tag, IF Len(ts) = 1 THEN 0 ELSE ts[2].n)
                                        /\ outcome.dev = -1))

OrderLaw ==
    example.kind = "mapping" /\ outcome.ok =>
        LET p == example.profile
            x == PublicInput(example.tokens).semVer2
        IN  /\ (outcome.dev = -1 =>
                 \A ts \in ExpectedPhaseInputs(p) :
                     LET y == PublicInput(ts).semVer2
                         v == PublicResult(p, ts)
                     IN  /\ v.ok
                         /\ (SemVerLess(x, y) <=> Pep440Less(outcome, v))
                         /\ (SemVerEq(x, y) <=> Pep440Eq(outcome, v)))
            /\ (outcome.dev >= 0 =>
                 /\ Pep440Less(outcome, [FinalPep440(0, x.core) EXCEPT !.pre = SomePre("a", 0)])
                 /\ \A n \in Numbers : (outcome.dev < n <=> Pep440Less(outcome, PublicResult(p, Numbered("dev", n)))))

PolarityLaw ==
    outcome.ok =>
        /\ Pep440Valid(outcome) /\ outcome.post = -1
        /\ ((outcome.pre.present \/ outcome.dev >= 0) =>
                Pep440Less(outcome, FinalPep440(outcome.epoch, outcome.release)))

ChannelAndPromotionLaw ==
    example.kind = "build" =>
        LET c == example
            j == BuildInput(c, c.pub, "alpha-sha")
            h == c.height + c.offset
            usesMacro == c.recipe \in {"alpha-h", "preview-h", "dev-h"}
            negative == h < 0 /\ (usesMacro \/ (c.shape # "four-part" /\ c.height > 0))
            available == ~negative /\ (c.pub \/ c.recipe # "dev-h")
            expectedDev == IF c.pub THEN (IF c.recipe = "dev-h" THEN h ELSE -1)
                           ELSE IF c.shape = "three-part" /\ ~usesMacro /\ c.height > 0 THEN h ELSE 0
            expectedPre == CASE c.recipe = "alpha-h" -> SomePre("a", h)
                            [] c.recipe = "preview-h" -> SomePre("b", h)
                            [] c.recipe = "beta-1" -> SomePre("b", 1)
                            [] OTHER -> NoPre
        IN  /\ (outcome.ok <=> available /\ (c.channel = "local" \/ (c.pub /\ ~c.meta)))
            /\ (outcome.ok =>
                /\ outcome.epoch = 2 /\ outcome.release = j.semVer2.core
                /\ outcome.dev = expectedDev /\ outcome.pre = expectedPre
                /\ outcome.local = ((IF c.pub THEN <<>> ELSE <<StrV("gccf1759")>>) \o
                                      (IF c.meta THEN <<StrV("meta")>> ELSE <<>>))
                /\ (c.channel = "public-index" => IsPublicPep440(outcome))
                /\ (~c.pub =>
                    LET promoted == BuildResult([c EXCEPT !.pub = TRUE])
                    IN promoted.ok /\ Pep440Less(outcome, promoted)))

HeightLaw ==
    example.kind = "build" /\ outcome.ok /\ ~example.pub =>
        LET c == example
            j == BuildInput(c, FALSE, "alpha-sha")
            carry(k) == IF k.heightPosition \in {PosBuild, PosRevision} /\ k.versionHeight = 0
                        THEN 0 ELSE k.versionHeight + k.versionHeightOffset
        IN  j.heightPosition # PosNone =>
            \A h \in RawHeights :
                ValidNbgvHeight(c.shape, c.recipe, h, c.offset) =>
                    LET k == BuildInput([c EXCEPT !.height = h], FALSE, "digit-sha")
                        later == Project(k, BuildProfile(c), c.channel, "two")
                        earlier == IF j.heightPosition = PosRevision THEN outcome
                                   ELSE BuildResult([c EXCEPT !.pub = TRUE])
                    IN  (later.ok /\ carry(j) < carry(k)) => Pep440Less(earlier, later)

IdentityLaw ==
    example.kind = "identity" =>
        LET c == example
            j == IdentityInput(c)
            p == Project([j EXCEPT !.commitShort = "0481029"], Standard, "local", "zero")
            reject(x) == ~Project(x, Standard, "local", "unset").ok
        IN  /\ (outcome.ok <=> c.tag \in (IF c.prefix = "g" THEN GTags ELSE UTags))
            /\ outcome = p
            /\ reject([j EXCEPT !.versionFileFound = FALSE])
            /\ reject([j EXCEPT !.semVer2.pre = c.pre])
            /\ reject([j EXCEPT !.semVer2.pre = Append(@, StrV("meta"))])
            /\ reject([j EXCEPT !.publicRelease = TRUE])
            /\ reject([j EXCEPT !.prereleaseNoHyphen = Numbered("alpha", 1)])
            /\ (outcome.ok =>
                /\ outcome.local = (<<StrV(c.tag)>> \o j.semVer2.build)
                /\ outcome.dev = 1
                /\ \A s \in Tags(c.prefix) \ {c.tag} :
                    LET other == IdentityResult([c EXCEPT !.tag = s])
                    IN  /\ other.ok /\ ~Pep440Eq(outcome, other)
                        /\ [outcome EXCEPT !.local = <<>>] = [other EXCEPT !.local = <<>>])

\* Deliberately false alternatives. Each negative configuration exercises a
\* specific competing interpretation of the same input.
PepFirstPreservesPolarity ==
    example.kind = "mapping" /\ example.profile = Standard /\
    example.tokens \in {<<IntV(1)>>, Numbered("post", 1)} =>
        LET final == FinalPep440(0, <<1, 2, 3>>)
        IN  Pep440Less([final EXCEPT !.post = 1], final)

AliasCoexistencePreservesOrder ==
    example.kind = "mapping" /\ example.profile = Preview /\ example.tokens = Numbered("preview", 1) =>
        LET old == PublicResult(Standard, Numbered("beta", 2))
        IN  SemVerLess(PublicInput(Numbered("beta", 2)).semVer2, PublicInput(example.tokens).semVer2)
            => Pep440Less(old, outcome)

CheckoutIdentifiesVersion ==
    example.kind = "identity" /\ outcome.ok /\ example.tag = "gbe27895" =>
        outcome.local[1] = StrV(PrefixedCommitId(example.prefix, CommitRawHex(example.checkout)))
=============================================================================
