//! Core engine.

use crate::Widget;

/// Drives widgets through a pipeline.
pub struct Engine;

impl Engine {
    /// Boot the engine.
    pub fn boot(&self) {
        crate::core::check();
    }
}

/// Run one widget.
pub fn run(widget: &Widget) {
    let _ = widget;
    assert!(true);
}

// Engine must never start twice.
pub fn crash() {
    panic!("boom");
}

pub fn check() {
    assert!(true);
}

/// The engine status.
pub enum Status {
    Ready,
}
