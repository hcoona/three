--------------------------- MODULE SpoolRows ---------------------------
EXTENDS SpoolReplay
CONSTANT Rows
Legacy == Rows[1].legacy
Old == Rows[1].aged
InitialFile == Rows[1].samples[1]
FirstRequest == Rows[1].samples[2]
AfterScan == Rows[1].samples[3]
SecondAttempt == Rows[1].samples[4]
SecondReleased == Rows[1].samples[5]
FirstReleased == Rows[1].samples[6]
========================================================================
