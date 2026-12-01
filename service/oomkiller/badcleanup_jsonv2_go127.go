//go:build badlinkname && go1.27 && goexperiment.jsonv2

package oomkiller

import (
	"sync"
	_ "unsafe"
)

// encoding/json/v2 became the default JSON engine in Go 1.27; its arshaler cache
// is no longer reachable through go:linkname. The contextjson caches below are
// still valid, so only the standard library cache is skipped.
//go:linkname contextJSONEncoderCache github.com/sagernet/sing/common/json/internal/contextjson.encoderCache
var contextJSONEncoderCache sync.Map

//go:linkname contextJSONFieldCache github.com/sagernet/sing/common/json/internal/contextjson.fieldCache
var contextJSONFieldCache sync.Map

func badCleanup() {
	contextJSONEncoderCache.Clear()
	contextJSONFieldCache.Clear()
}
