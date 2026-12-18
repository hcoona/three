# WebHdfs.Extensions.FileProviders requirements

Basis: [Inherited WebHdfs.Extensions.FileProviders contract](https://github.com/hcoona/three/blob/bcfb0ca9d6bf7b82bc472216e605daabc3ad721c/src/public/lib/WebHdfs.Extensions.FileProviders/README.md). This is a prior product baseline, not a new user decision.

## WEBHDFS-001

Under the supported WebHDFS protocol, a lookup must preserve the distinction between a file, a directory and a missing path. The default check must not require a cluster.
