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
        // Vectors computed independently with Python hashlib (SHA-256 of the v5 domain + normalized text, first 8 bytes mod 5*10^7).
        assertEquals("722019239", PassportSubmission.derivedId("SYNTHETIC-PASSPORT"))
        assertEquals("879757409", PassportSubmission.derivedId("AB1234567"))
        assertEquals("504963125", PassportSubmission.derivedId("12345678"))
        assertEquals("667384440", PassportSubmission.derivedId("ABC"))
    }

    private fun sharedVectors(): List<List<String>> {
        val text = javaClass.classLoader!!.getResourceAsStream("passport/normalization-vectors.json")!!
            .readBytes().toString(Charsets.UTF_8)
        val array = org.json.JSONObject(text).getJSONArray("vectors")
        return (0 until array.length()).map { i ->
            val o = array.getJSONObject(i)
            listOf(o.getString("input"), o.getString("normalized"), o.getString("derived"))
        }
    }

    @Test fun sharedAsciiOnlyVectorsMatchKotlin() {
        val rows = sharedVectors()
        assertTrue(rows.size >= 10)
        assertTrue(rows.any { row -> row[0].any { it.code > 127 } })
        for (row in rows) {
            assertEquals(3, row.size)
            assertEquals(row[1], PassportSubmission.normalizePassport(row[0]))
            assertEquals(row[2], PassportSubmission.derivedId(row[0]))
        }
    }

    @Test fun normalizationKeepsOnlyAsciiLettersAndDigits() {
        assertEquals("AB12345", PassportSubmission.normalizePassport("ab-123 45"))
        assertEquals("", PassportSubmission.normalizePassport("\u05d3\u05e8\u05db\u05d5\u05df"))
        assertEquals("1X2", PassportSubmission.normalizePassport("\u01c51x2"))
        assertEquals("K77", PassportSubmission.normalizePassport("K\u212a77"))
    }

    @Test fun deterministicAndNormalizedSoFormattingDoesNotChangeTheValue() {
        val a = PassportSubmission.derivedId("SYNTHETIC-PASSPORT")
        repeat(5) { assertEquals(a, PassportSubmission.derivedId("SYNTHETIC-PASSPORT")) }
        for (variant in listOf("synthetic passport", " Synthetic-Passport ", "SYNTHETIC PASSPORT",)) {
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
        assertEquals("722019239", PassportSubmission.idForPayload(s))
        assertTrue(!PassportSubmission.disclosure(s).contains("722019239"))
        assertTrue(!PassportSubmission.disclosure(s).contains("123456782"))
        assertTrue(!PassportSubmission.disclosure(s).contains("SYNTHETIC-PASSPORT"))
    }

    @Test fun passportWithoutLettersOrDigitsIsRejected() {
        assertTrue(!PassportSubmission.validPassport("---"))
        assertTrue(runCatching { PassportSubmission.derivedId("- -") }.isFailure)
    }

    @Test fun passportWithoutThreeAsciiCharactersIsRejected() {
        assertTrue(!PassportSubmission.validPassport("\u05d3\u05e8\u05db\u05d5\u05df"))
        assertTrue(!PassportSubmission.validPassport("A-B"))
        assertTrue(PassportSubmission.validPassport("ABC"))
    }

    @Test fun disclosureSaysTheNumberCanCoincideWithARealId() {
        val s = ReporterSettings(firstName = "Test", lastName = "User", phone = "0501234567", idNumber = "", email = "t@example.com", passportMode = true, passportNumber = "SYNTHETIC-PASSPORT")
        assertTrue(PassportSubmission.disclosure(s).contains("ייתכן שהמספר חופף במקרה למספר תעודת זהות אמיתי"))
        assertTrue(PassportSubmission.disclosure(s).contains("אין למזג או להחליף"))
    }
}
