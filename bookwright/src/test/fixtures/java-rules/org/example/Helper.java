package org.example;

/** Shared helpers for the rule fixture. */
public class Helper {
    /** Fail when the state is missing. */
    public static void check(Object value) {
        if (value == null) {
            throw new IllegalStateException("Store.check: missing state");
        }
    }
}
