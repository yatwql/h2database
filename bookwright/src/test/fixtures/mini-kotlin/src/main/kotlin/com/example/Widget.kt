/**
 * A widget that renders one row of the table.
 */
package com.example

import kotlinx.coroutines.launch

class Widget(private val name: String) {
    fun render(): String = name

    // Widget must never be empty.
    fun fail(): String = throw IllegalStateException("boom")

    fun check() {
        assert(name.isNotEmpty())
    }
}

fun helper(): Int = 1

object Registry {
    fun lookup(): String = "x"
}

private class Internal {
    fun label(): String = "internal"
}

fun helperCall(): String = Registry.lookup()
