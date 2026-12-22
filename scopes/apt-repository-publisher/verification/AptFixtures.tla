---------------------------- MODULE AptFixtures ----------------------------
Portable == [suite |-> "stable", slots |-> {"main/amd64", "main/arm64"},
             id |-> "a_1_all", digest |-> "a"]
Native == [suite |-> "stable", slots |-> {"contrib/amd64"},
           id |-> "b_1_amd64", digest |-> "b"]
Existing == {[Native EXCEPT !.id = "base_1_amd64", !.digest = "base"]}

Concurrent == <<Portable, Native>>
Replay == <<Portable, Portable>>
AcrossSuites == <<Portable, [Portable EXCEPT !.suite = "testing"]>>
Conflicting == <<Portable, [Portable EXCEPT !.suite = "testing", !.digest = "other"]>>
=============================================================================
