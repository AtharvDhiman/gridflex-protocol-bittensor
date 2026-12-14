package dispatch_audit

import (
	"strings"
	"testing"
)

const sample = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"

func TestAdvance(t *testing.T) {
	first := advance(receipt{}, 2, 150, sample)
	if first.digest != sample || first.block != 150 || first.netuid != 2 {
		t.Fatal("first commitment was not recorded")
	}
	second := advance(first, 2, 151, sample)
	if second.block != 151 {
		t.Fatal("latest block did not advance")
	}
}

func expectPanic(t *testing.T, fn func()) {
	t.Helper()
	defer func() {
		if recover() == nil {
			t.Error("expected rejection")
		}
	}()
	fn()
}

func TestInvalidReceipt(t *testing.T) {
	first := advance(receipt{}, 2, 150, sample)
	expectPanic(t, func() { advance(first, 2, 150, sample) })
	expectPanic(t, func() { advance(first, 3, 151, sample) })
	expectPanic(t, func() { advance(first, 2, 151, strings.ToUpper(sample)) })
	expectPanic(t, func() { advance(first, 2, 151, "123") })
	expectPanic(t, func() { advance(receipt{}, 0, 0, sample) })
}

func TestEmptyProvenance(t *testing.T) {
	for _, mode := range []string{"bittensor-localnet", "bittensor-testnet"} {
		if page := Render(mode); !strings.Contains(page, mode) || !strings.Contains(page, "Awaiting") {
			t.Fatal("unpublished provenance should be visible", page)
		}
	}
}
