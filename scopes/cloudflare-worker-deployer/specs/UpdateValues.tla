---------------------------- MODULE UpdateValues ----------------------------
EXTENDS Sequences

CONSTANT Requests
Jobs == DOMAIN Requests
Broker == "broker"
Versions == {"v1", "v2"}
DeploymentIds == {"d1", "d2"}
NoVersion == "no-version"
BaseVersion == "v0"

Artifact(rev, bytes, config) == [revision |-> rev, bundle |-> bytes, config |-> config]
Base == Artifact("base", "base-bundle", "fixed")
A == Artifact("r1", "bundle-a", "fixed")
B == Artifact("r2", "bundle-b", "fixed")
Reviewed == {A, B}
EmptyArtifact == Artifact("none", "none", "none")

DeploymentIdentity == [valid |-> TRUE, issuer |-> "github", audience |-> "deployer",
                       job |-> "dedicated", protected |-> TRUE]
Request(a) == [identity |-> DeploymentIdentity, target |-> Broker, artifact |-> a]
Permitted(r) == r.identity = DeploymentIdentity /\ r.target = Broker /\ r.artifact \in Reviewed

\* Finite inputs. Each position is one call, including when two calls use the same revision.
Single == <<Request(A)>>
Concurrent == <<Request(A), Request(B)>>
SameRevision == <<Request(A), Request(A)>>
Mixed == <<Request(A), [Request(A) EXCEPT !.identity.job = "publisher"]>>
Rejected == <<[Request(A) EXCEPT !.identity.valid = FALSE],
              [Request(A) EXCEPT !.identity.issuer = "other"],
              [Request(A) EXCEPT !.identity.audience = "other"],
              [Request(A) EXCEPT !.identity.job = "publisher"],
              [Request(A) EXCEPT !.identity.protected = FALSE],
              [Request(A) EXCEPT !.target = "deployer"],
              [Request(A) EXCEPT !.artifact.bundle = B.bundle],
              [Request(A) EXCEPT !.artifact.config = "changed"]>>

Release(v, a) == [version |-> v, artifact |-> a]
BootstrapRelease == Release(BaseVersion, Base)
NoRelease == Release(NoVersion, EmptyArtifact)
Artifacts == Reviewed \cup {Requests[j].artifact : j \in Jobs}
Releases == [version : Versions, artifact : Artifacts]

UploadReply(j, r) == [job |-> j, release |-> r]
Applied(j, r, id) == [job |-> j, release |-> r, deployment |-> id]
Receipt(j, rev, v, id) == [job |-> j, revision |-> rev, version |-> v, deployment |-> id]
ReceiptFor(e) == Receipt(e.job, e.release.artifact.revision, e.release.version, e.deployment)
JobsIn(rows) == {row.job : row \in rows}
IdsIn(rows) == {row.deployment : row \in rows}
Command(target, v) == [target |-> target, version |-> v]
NoCommand == Command("none", NoVersion)
BlankCommands == [j \in Jobs |-> NoCommand]
=============================================================================
