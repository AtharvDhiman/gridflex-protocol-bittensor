package dispatch_audit

import (
	"chain/runtime/unsafe"
	"strconv"
)

type receipt struct {
	block  int
	netuid int
	digest string
}

var publisher address
var local receipt
var testnet receipt

func init() {
	publisher = unsafe.PreviousRealm().Address()
}

// Publish records the latest evidence digest for one Bittensor environment.
func Publish(cur realm, network string, netuid, block int, digest string) {
	if !cur.IsCurrent() || !cur.Previous().IsUserCall() || cur.Previous().Address() != publisher {
		panic("publisher signature required")
	}
	next := advance(read(network), netuid, block, digest)
	if network == "bittensor-testnet" {
		testnet = next
	} else {
		local = next
	}
}

func advance(previous receipt, netuid, block int, digest string) receipt {
	if netuid < 1 || netuid > 65535 || block < 1 {
		panic("invalid NetUID or block")
	}
	if previous.netuid != 0 && (netuid != previous.netuid || block <= previous.block) {
		panic("expected a later block for the same subnet")
	}
	if len(digest) != 64 {
		panic("expected a SHA-256 hex digest")
	}
	for _, ch := range digest {
		if !(ch >= '0' && ch <= '9') && !(ch >= 'a' && ch <= 'f') {
			panic("expected a lowercase SHA-256 hex digest")
		}
	}
	return receipt{block: block, netuid: netuid, digest: digest}
}

func read(network string) receipt {
	switch network {
	case "bittensor-localnet":
		return local
	case "bittensor-testnet":
		return testnet
	default:
		panic("unknown Bittensor environment")
	}
}

// Render shows the latest commitment for the requested source network.
func Render(path string) string {
	if path == "" {
		return "# GridFlex Dispatch Audit\n\nPublisher: `" + string(publisher) +
			"`\n\n[Public testnet](:bittensor-testnet) · [Local development](:bittensor-localnet)\n\n" +
			"Commitments identify evaluation records published by the operator. " +
			"GridFlex validators verify energy schedules off-chain."
	}
	if path != "bittensor-localnet" && path != "bittensor-testnet" {
		return "Choose bittensor-localnet or bittensor-testnet."
	}
	row := read(path)
	if row.block == 0 {
		return "# " + path + "\n\nAwaiting the first dispatch commitment."
	}
	return "# " + path + "\n\nNetUID " + strconv.Itoa(row.netuid) +
		" · Block " + strconv.Itoa(row.block) + "\n\nSHA-256: `" + row.digest + "`"
}
