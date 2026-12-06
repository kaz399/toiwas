package main

import "os"

const (
	continuousLight = 0
	spinSpeed       = 50
	spinDurationMS  = 700
	waitDurationMS  = 2_000
)

//go:wasmimport toio move
func move(left, right, durationMS int32) int32

//go:wasmimport toio set_light
func setLight(r, g, b, durationMS int32) int32

//go:wasmimport toio sleep_ms
func sleepMS(ms int32)

func main() {
	if setLight(0, 255, 0, continuousLight) != 0 {
		os.Exit(1)
	}
	if move(spinSpeed, -spinSpeed, spinDurationMS) != 0 {
		os.Exit(1)
	}

	sleepMS(waitDurationMS)

	// Match the C and WAT examples by treating the final LED update as best-effort.
	setLight(0, 0, 0, continuousLight)
}
