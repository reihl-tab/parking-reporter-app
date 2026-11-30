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
        assertEquals("510753056", PassportSubmission.derivedId("SYNTHETIC-PASSPORT"))
        assertEquals("607021300", PassportSubmission.derivedId("AB1234567"))
        assertEquals("972659338", PassportSubmission.derivedId("12345678"))
        assertEquals("937917854", PassportSubmission.derivedId("ABC"))
    }

    @Test fun deterministicAndNormalizedSoFormattingDoesNotChangeTheValue() {
        val a = PassportSubmission.derivedId("SYNTHETIC-PASSPORT")
        repeat(5) { assertEquals(a, PassportSubmission.derivedId("SYNTHETIC-PASSPORT")) }
        for (variant in listOf("synthetic passport", " Synthetic-Passport ", "SYNTHETIC PASSPORT", "ＳＹＮＴＨＥＴＩＣ-ＰＡＳＳＰＯＲＴ")) {
            assertEquals(a, PassportSubmission.derivedId(variant))
        }
    }

    @Test fun differentPassportsGiveDifferentValuesAndWholeStringIsHashed() {
        val values = listOf("AB1234567", "AB1234568", "BA1234567", "AB12345670", "XY1234567").map(PassportSubmission::derivedId)
        assertEquals(values.size, values.toSet().size)
        assertNotEquals(PassportSubmission.derivedId("AB1234567"), PassportSubmission.derivedId("1234567"))
    }

    @Test fun outputIsNineDigitsAndPassesTheIsraeliCheck() {
        for (i in 0 until 2000) {
            val id = PassportSubmission.derivedId("P" + i * 7919)
            assertTrue(id.matches(Regex("[0-9]{9}")))
            assertTrue(israeliValid(id))
        }
    }

    @Test fun firstDigitIsAlwaysFiveToNine() {
        for (i in 0 until 5000) assertTrue(PassportSubmission.derivedId("Q" + i)[0] in '5'..'9')
    }

    @Test fun checkDigitKnownValues() {
        assertEquals(2, PassportSubmission.israeliCheckDigit("12345678"))
        assertEquals(8, PassportSubmission.israeliCheckDigit("00000001"))
    }

    @Test fun payloadUsesTheDerivedIdNotThePlaceholder() {
        val s = ReporterSettings(firstName = "Test", lastName = "User", phone = "0501234567", idNumber = "", email = "t@example.com", passportMode = true, passportNumber = "SYNTHETIC-PASSPORT")
        assertEquals("510753056", PassportSubmission.idForPayload(s))
        assertTrue(PassportSubmission.disclosure(s).contains("(510753056)"))
        assertTrue(!PassportSubmission.disclosure(s).contains("123456782"))
        assertTrue(!PassportSubmission.disclosure(s).contains("SYNTHETIC-PASSPORT"))
    }

    @Test fun passportWithoutLettersOrDigitsIsRejected() {
        assertTrue(!PassportSubmission.validPassport("---"))
        assertTrue(runCatching { PassportSubmission.derivedId("- -") }.isFailure)
    }

    @Test fun nonLatinSharpSAndDottedIAreFoldedConsistently() {
        assertEquals(PassportSubmission.derivedId("STRASSE1"), PassportSubmission.derivedId("Straße1"))
        assertEquals("960997880", PassportSubmission.derivedId("Straße1"))
        assertEquals("800996738", PassportSubmission.derivedId("İSTANBUL1"))
        assertEquals("551703630", PassportSubmission.derivedId("דרכון12"))
    }

    @Test fun disclosureSaysTheNumberCanCoincideWithARealId() {
        val s = ReporterSettings(firstName = "Test", lastName = "User", phone = "0501234567", idNumber = "", email = "t@example.com", passportMode = true, passportNumber = "SYNTHETIC-PASSPORT")
        assertTrue(PassportSubmission.disclosure(s).contains("ייתכן שהמספר חופף במקרה למספר תעודת זהות אמיתי"))
    }
}
