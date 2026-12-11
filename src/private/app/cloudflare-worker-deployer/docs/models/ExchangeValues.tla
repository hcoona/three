--------------------------- MODULE ExchangeValues ---------------------------
EXTENDS Naturals, Sequences

CONSTANTS Calls, ParentOps
CallIds == DOMAIN Calls
Policies == {"base", "r1", "r2"}
NoPolicy == "no-policy"
Bucket == "publish-bucket"
ReadOps == {"read", "list"}
ObjectOps == ReadOps \cup {"put", "other-write"}
AptOps == {"read", "put"}
PolicyOps(rev) == IF rev = "r1" THEN (ReadOps \cup AptOps) ELSE ReadOps
MaxTTL == 2
LastTick == 3

Publisher == [valid |-> TRUE, issuer |-> "github", audience |-> "broker",
              job |-> "publisher", protected |-> TRUE]
PublishRequest(ops) ==
    [identity |-> Publisher, bucket |-> Bucket, ops |-> ops,
     ttl |-> 2, notBefore |-> 0, tokenEnd |-> 2]
WriteCall == <<PublishRequest(AptOps)>>
ReadCall == <<PublishRequest(ReadOps)>>
PutCall == <<PublishRequest({"put"})>>
TwoCalls == <<PublishRequest(AptOps), PublishRequest(ReadOps)>>
MixedCalls == <<PublishRequest(ReadOps),
                [PublishRequest(ReadOps) EXCEPT !.identity.job = "dedicated",
                                                !.identity.audience = "deployer"]>>

\* The exchange contract states the predicates independently of the adapter's preset selection.
TrustedAt(r, t) == r.identity = Publisher /\ r.notBefore <= t /\ t < r.tokenEnd
AllowedScope(r, rev) ==
    /\ rev \in Policies /\ r.bucket = Bucket /\ r.ttl \in 1..MaxTTL
    /\ r.ops # {}
    /\ r.ops \subseteq PolicyOps(rev) /\ r.ops \subseteq ParentOps

Grant(kind, call, bucket, ops, start, finish) ==
    [kind |-> kind, call |-> call, bucket |-> bucket, ops |-> ops, born |-> start, ends |-> finish]
NoGrant == Grant("none", 0, "none", {}, 0, 0)
Expected(i, t) == Grant("temporary", i, Calls[i].bucket, Calls[i].ops, t, t + Calls[i].ttl)
Usable(g, t, bucket, op) ==
    g.kind = "temporary" /\ g.born <= t /\ t < g.ends /\ g.bucket = bucket /\ op \in g.ops

Order(bucket, ops, ttl, at) == [bucket |-> bucket, ops |-> ops, ttl |-> ttl, at |-> at]
NoOrder == Order("none", {}, 0, 0)
OrderFor(i, t) == Order(Calls[i].bucket, Calls[i].ops, Calls[i].ttl, t)
Entry(phase, pin, order, issued, reply) ==
    [phase |-> phase, pin |-> pin, order |-> order, issued |-> issued, reply |-> reply]
EmptyEntry == Entry("idle", NoPolicy, NoOrder, NoGrant, NoGrant)
=============================================================================
