module HostedFixture

sig Item {}

some_item: run { some Item } for 1 expect 1
contradiction: run { no Item and some Item } for 1 expect 0
