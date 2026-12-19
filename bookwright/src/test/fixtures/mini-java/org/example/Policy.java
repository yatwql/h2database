package org.example;

/**
 * Policy for accepting widgets.
 */
public interface Policy {
    /** Whether the widget is accepted. */
    boolean accept(Widget widget);

    /** Default label for the policy. */
    default String label() {
        return "policy";
    }

    /** Implementation detail, not part of the public surface. */
    private String hidden() {
        return "hidden";
    }
}
