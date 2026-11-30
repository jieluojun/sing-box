package tun

import (
	"runtime"

	"github.com/sagernet/sing-tun"
)

const (
	androidReservedMarkMask = 0xE31FFFFF
	// androidAutoRedirectOutputMark is the value sing-tun uses for
	// DefaultAutoRedirectOutputMarkAndroid, which the reF1nd sing-tun fork
	// does not export.
	androidAutoRedirectOutputMark = 0x2021
)

// autoRedirectOutputMark returns the output mark sing-tun applies for
// auto-redirect, so the network manager marks outbound sockets with the same
// value.
func autoRedirectOutputMark(options *tun.Options) uint32 {
	value := options.AutoRedirectOutputMark
	if runtime.GOOS == "android" {
		if value != 0 && value&androidReservedMarkMask == 0 {
			return value
		}
		return androidAutoRedirectOutputMark
	}
	if value != 0 {
		return value
	}
	return tun.DefaultAutoRedirectOutputMark
}
