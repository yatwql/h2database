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
                // must not become a rule row
                """;
    }

    /** Builds a builder through a typed local. */
    public Builder builderStyle() {
        Builder builder = new Builder();
        builder.append();
        return builder;
    }

    /** Builds a builder through a static factory. */
    public static Builder chain() {
        return new Builder();
    }

    /** Uses a constructor receiver and a factory chain. */
    public void chained() {
        new Builder().append();
        Edge.chain().append();
    }

    /** A nested type keeps its methods out of the outer API. */
    public static class Builder {
        /** Not an Edge method. */
        public void append() {}

        /** Nested calls belong to the nested method, not Edge. */
        public void hiddenFromOuter() { Other.go(); }
    }
}
