--------------------------- MODULE ExchangePolicy ---------------------------
EXTENDS ExchangeValues

\* The verifier supplies authenticated, immutable claim classes with a validity window.
InWindow(r, t) == r.notBefore <= t /\ t < r.tokenEnd
PublisherAt(r, t) ==
    /\ r.identity.valid /\ r.identity.issuer = "github" /\ r.identity.audience = "broker"
    /\ r.identity.job = "publisher" /\ r.identity.protected /\ InWindow(r, t)

NoPreset == "unavailable"
ReadPreset == "object-read-only"
WritePreset == "object-read-write"
PresetOps(p) == CASE p = ReadPreset -> ReadOps [] p = WritePreset -> ObjectOps [] OTHER -> {}
ChoosePreset(r, rev) ==
    IF rev \notin Policies \/ r.bucket # Bucket \/ r.ttl \notin 1..MaxTTL
    THEN NoPreset
    ELSE LET exact == CASE r.ops = ReadOps -> ReadPreset
                         [] r.ops = ObjectOps -> WritePreset
                         [] OTHER -> NoPreset
         IN IF PresetOps(exact) \subseteq (PolicyOps(rev) \cap ParentOps) THEN exact ELSE NoPreset

\* The service derives a child from a server-held parent. Only abstract metadata cross this port.
ServiceAccepts(o) ==
    /\ o.bucket = Bucket /\ o.ops \in {ReadOps, ObjectOps}
    /\ o.ops \subseteq ParentOps /\ o.ttl \in 1..MaxTTL
ServiceGrant(i, o, t) == Grant("temporary", i, o.bucket, o.ops, t, t + o.ttl)
=============================================================================
