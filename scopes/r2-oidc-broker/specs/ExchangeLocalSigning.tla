----------------------- MODULE ExchangeLocalSigning ------------------------
EXTENDS BrokerExchangeProtocol

\* Local APT design. Keep the existing exchange view for composition.
\* A logical issue fixes the input to asynchronous signing. Only Finish
\* produces a signed result. Failure after that boundary can always Lose.
VARIABLE signatures
localVars == <<vars, signatures>>

\* The parent identifier is public metadata in a child. The confidential
\* key used for HMAC is abstracted by the trust assumption on Finish.
ClaimsFor(o) ==
    [alg |-> "HS256", typ |-> "JWT", iss |-> "parent-id", sub |-> "account",
     aud |-> "account.r2.cloudflarestorage.com", bucket |-> o.bucket,
     actions |-> o.ops, iat |-> o.at, exp |-> o.at + o.ttl]
Unsigned == [claims |-> ClaimsFor(NoOrder), at |-> 0]
EmptySignatures == [i \in CallIds |-> Unsigned]
LocalInit == Init /\ signatures = EmptySignatures
Overlapping == <<PublishRequest(AptOps), PublishRequest(AptOps)>>
LocalPrepare(i) ==
    PrepareWith(i, IF ChoosePreset(Calls[i], lanes[i].pin) = WritePreset
                   THEN WritePreset ELSE NoPreset)

\* Submit and Freeze split one synchronous capture for refinement. A tick
\* between the two can only abandon that input, never rebase its lifetime.
Freeze(i) ==
    LET o == lanes[i].order IN
    /\ lanes[i].phase = "submitted" /\ clock = o.at
    /\ lanes' = [lanes EXCEPT ![i].phase = "issued",
                  ![i].issued = Grant("temporary", i, o.bucket, o.ops, o.at, o.at + o.ttl)]
    /\ UNCHANGED clock
FinishWith(i, c) ==
    /\ lanes[i].phase = "issued" /\ signatures[i] = Unsigned
    /\ signatures' = [signatures EXCEPT ![i] = [claims |-> c, at |-> clock]]
    /\ UNCHANGED vars
Finish(i) == FinishWith(i, ClaimsFor(lanes[i].order))
Commit(i) == signatures[i] # Unsigned /\ Deliver(i)
LocalStep(i) ==
    \/ (Verify(i) \/ LocalPrepare(i) \/ Submit(i) \/ Freeze(i) \/ Commit(i))
       /\ UNCHANGED signatures
    \/ Finish(i)
LocalInternal ==
    \/ Tick /\ UNCHANGED signatures
    \/ \E i \in CallIds : LocalStep(i) \/ ((Unavailable(i) \/ Lose(i)) /\ UNCHANGED signatures)
LocalStart(i, rev) == Start(i, rev) /\ UNCHANGED signatures
LocalNext == LocalInternal \/ \E i \in CallIds, rev \in Policies : LocalStart(i, rev)
LocalSpec == LocalInit /\ [][LocalNext]_localVars

\* Independent of the encoder. The observed signature must bind the exact
\* configured target, approved actions and original authorization instant.
LocalAuthority ==
    \A i \in CallIds :
        LET o == lanes[i].order
            g == lanes[i].issued
            s == signatures[i]
        IN /\ o # NoOrder => o.ops = AptOps
           /\ g # NoGrant => g.born = o.at /\ TrustedAt(Calls[i], g.born)
           /\ s # Unsigned =>
               /\ g # NoGrant /\ g.born <= s.at /\ s.at <= clock
               /\ s.claims = [alg |-> "HS256", typ |-> "JWT",
                              iss |-> "parent-id", sub |-> "account",
                              aud |-> "account.r2.cloudflarestorage.com",
                              bucket |-> Bucket, actions |-> AptOps,
                              iat |-> g.born, exp |-> g.ends]
           /\ lanes[i].phase = "delivered" => s # Unsigned
LocalSafety == ScopedIssuance /\ PrivateParent /\ LocalAuthority

LocalProgress(i) == LocalStart(i, "r1") \/ LocalStep(i)
LocalResponsive == LocalInit /\ [][\E i \in CallIds : LocalProgress(i)]_localVars
                   /\ \A i \in CallIds : WF_localVars(LocalProgress(i))
=============================================================================
