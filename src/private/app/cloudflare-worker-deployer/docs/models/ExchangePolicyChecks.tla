------------------------- MODULE ExchangePolicyChecks -----------------------
EXTENDS ExchangePolicy

VARIABLE sample
Claims == [valid : BOOLEAN, issuer : {"github", "other"}, audience : {"broker", "deployer"},
           job : {"publisher", "dedicated", "unrelated"}, protected : BOOLEAN]
AuthInit == sample \in [identity : Claims, t : 0..LastTick, start : 0..1, finish : 1..2]
AuthSpec == AuthInit /\ [][UNCHANGED sample]_sample
AuthAgrees ==
    LET r == [PublishRequest(ReadOps) EXCEPT !.identity = sample.identity,
                                             !.notBefore = sample.start, !.tokenEnd = sample.finish]
    IN PublisherAt(r, sample.t) = TrustedAt(r, sample.t)

ScopeInit == sample \in [bucket : {Bucket, "other"}, ops : SUBSET (ObjectOps \cup {"admin"}),
                         ttl : 0..(MaxTTL+1), rev : Policies \cup {NoPolicy}]
ScopeSpec == ScopeInit /\ [][UNCHANGED sample]_sample
ScopeAgrees ==
    LET p == ChoosePreset(sample, sample.rev) IN
    /\ (p # NoPreset) = (AllowedScope(sample, sample.rev) /\ sample.ops \in {ReadOps, ObjectOps})
    /\ p # NoPreset => PresetOps(p) = sample.ops
=============================================================================
