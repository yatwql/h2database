package org.example;

/**
 * Edge cases for the Java analyzer: nested types and rule statements.
 */
public class Edge {
    // Edge must never expose its counter directly.
    private int counter;

    /** Reads the counter. */
    public int read() {
        assert counter >= 0 : "counter must not go negative";
        return counter;
    }

    /** Fails when the edge is broken. */
    public void check(String value) throws IllegalStateException {
        // throw new IllegalStateException("commented out");
        String hint = "throw inside a literal is ignored";
        if (value == null) {
            throw new IllegalStateException("Edge.check: missing value");
        }
    }

    /** Returns a hint that must not be read as code. */
    public String hint() {
        return """
                throw new IllegalStateException("inside text block");
                """;
    }
}
