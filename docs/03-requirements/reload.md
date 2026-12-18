# A subscriber reading a watched file

Basis: [WebHDFS watching and recovery](https://github.com/hcoona/three/blob/bcfb0ca9d6bf7b82bc472216e605daabc3ad721c/src/public/lib/WebHdfs.Extensions.FileProviders/README.md#watching-for-changes) and [options change subscriptions](https://github.com/hcoona/three/blob/bcfb0ca9d6bf7b82bc472216e605daabc3ad721c/src/public/lib/MicrosoftExtensions.Options.DedupChangeExtensions/README.md#3-subscribe-with-onchangededup).

This is a derived interoperability case for two independent packages,
not a claim that their authors shipped a joint application. The provider
documents a live open, a one-shot token and recovery from observation
faults. The options library filters redundant notifications. The chosen
.NET monitor, file encoding and writer schedule are test assumptions.

## RELOAD-001

A service watches one configuration file and subscribes to its default
options. After successful registration, a refresh samples the file at
open, not at the earlier change signal or status lookup. Notify the
subscriber once per change in the **sampled values**, in order. Do not
notify on a failed poll or an equal sample. Writes between samples can
coalesce; a later sample can legitimately return to the starting value.

After the writer stops and metadata access recovers, the monitor must
eventually have read the last revision and the subscriber must see its
effective value. A write racing with a refresh must not be lost simply
because the old token already fired. This assumes distinguishable file
signatures, continuing polls, successful complete reads and returning,
non-overlapping callbacks. See the [bounds](../04-contracts/reload.md)
and [acceptance cases](../06-acceptance/reload.md#reload-001).
