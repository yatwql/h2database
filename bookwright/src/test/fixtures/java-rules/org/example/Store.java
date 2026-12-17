package org.example;

/** A store that keeps its rules in comments. */
public class Store {
    // The store must never hand out null rows.
    private String row;

    /** Opens the store and checks the helper. */
    public void open() {
        Helper.check(row);
    }

    /** Puts a value, requiring it to be set. */
    public void put(String value) {
        // throw new IllegalStateException("commented out, not a site");
        assert value != null : "value required";
        this.row = value;
    }
}
