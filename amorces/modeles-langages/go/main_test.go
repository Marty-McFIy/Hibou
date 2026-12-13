package main

import "testing"

func TestAddition(t *testing.T) {
	if Addition(2, 3) != 5 {
		t.Fatal("2 + 3 doit valoir 5")
	}
}
