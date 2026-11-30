package io.github.reihlinstinct.reporter.municipal

import io.github.reihlinstinct.reporter.security.ReporterSettings
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class PassportDerivedIdTest {
    private fun israeliValid(id: String): Boolean {
        if (!id.matches(Regex("[0-9]{9}"))) return false
        var total = 0
        id.forEachIndexed { i, ch ->
            val p = (ch - '0') * (if (i % 2 == 0) 1 else 2)
            total += if (p > 9) p - 9 else p
        }
        return total % 10 == 0
    }

    @Test fun knownVectorsMatchTheDocumentedScheme() {
        // Vectors computed independently with Python hashlib (SHA-256, first 8 bytes mod 10^7).
        assertEquals("48463665", PassportSubmission.derivedEightDigits("SYNTHETIC-PASSPORT"))
        assertEquals("52870227", PassportSubmission.derivedEightDigits("AB1234567"))
        assertEquals("56275944", PassportSubmission.derivedEightDigits("12345678"))
        assertEquals("17123746", PassportSubmission.derivedEightDigits("ABC"))
    }

    @Test fun deterministicAndNormalizedSoFormattingDoesNotChangeTheValue() {
        val a = PassportSubmission.derivedEightDigits("SYNTHETIC-PASSPORT")
        repeat(5) { assertEquals(a, PassportSubmission.derivedEightDigits("SYNTHETIC-PASSPORT")) }
        for (variant in listOf("synthetic passport", " Synthetic-Passport ", "SYNTHETIC PASSPORT", "ＳＹＮＴＨＥＴＩＣ-ＰＡＳＳＰＯＲＴ")) {
            assertEquals(a, PassportSubmission.derivedEightDigits(variant))
        }
    }

    @Test fun differentPassportsGiveDifferentValuesAndWholeStringIsHashed() {
        val values = listOf("AB1234567", "AB1234568", "BA1234567", "AB12345670", "XY1234567").map(PassportSubmission::derivedEightDigits)
        assertEquals(values.size, values.toSet().size)
        assertNotEquals(PassportSubmission.derivedEightDigits("AB1234567"), PassportSubmission.derivedEightDigits("1234567"))
    }

    @Test fun outputIsEightDigitsAndPaddedFormPassesTheIsraeliCheck() {
        for (i in 0 until 2000) {
            val eight = PassportSubmission.derivedEightDigits("P" + i * 7919)
            assertTrue(eight.matches(Regex("[0-9]{8}")))
            assertTrue(israeliValid("0$eight"))
        }
    }

    @Test fun checkDigitKnownValues() {
        assertEquals(2, PassportSubmission.israeliCheckDigit("12345678"))
        assertEquals(8, PassportSubmission.israeliCheckDigit("00000001"))
    }

    @Test fun payloadUsesTheDerivedIdNotThePlaceholder() {
        val s = ReporterSettings(firstName = "Test", lastName = "User", phone = "0501234567", idNumber = "", email = "t@example.com", passportMode = true, passportNumber = "SYNTHETIC-PASSPORT")
        assertEquals("048463665", PassportSubmission.idForPayload(s))
        assertTrue(PassportSubmission.disclosure(s).contains("(048463665)"))
        assertTrue(!PassportSubmission.disclosure(s).contains("123456782"))
        assertTrue(!PassportSubmission.disclosure(s).contains("SYNTHETIC-PASSPORT"))
    }

    @Test fun passportWithoutLettersOrDigitsIsRejected() {
        assertTrue(!PassportSubmission.validPassport("---"))
        assertTrue(runCatching { PassportSubmission.derivedEightDigits("- -") }.isFailure)
    }
}
