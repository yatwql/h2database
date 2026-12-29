// Package widget renders table rows.
package widget

import (
	"fmt"
	"strings"
)

type Widget struct {
	Name string
}

type hidden struct{}

type Renderer struct{}

func (r *Renderer) Draw() string { return "row" }

func (w *Widget) Render() string { return fmt.Sprint(w.Name) }
func (w *Widget) Show(r *Renderer) string { return r.Draw() }
func reset(w *Widget)            { w.Name = strings.TrimSpace(w.Name) }

// Widget must never be nil.
func Fail() {
	panic("boom")
}
