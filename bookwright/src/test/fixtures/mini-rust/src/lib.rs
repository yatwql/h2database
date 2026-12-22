//! Example crate used by the language-analyzer tests.

use crate::api::Engine as PublicEngine;
use crate::core::Engine;

/// A tiny widget with a name.
pub struct Widget {
    name: String,
}

/// Build and run a widget.
pub fn build(name: String) -> Widget {
    let widget = Widget { name };
    Engine::run(&widget);
    crate::core::Engine::boot(&widget);
    crate::core::run(&widget);
    widget
}
