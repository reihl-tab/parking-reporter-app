package io.github.reihlinstinct.reporter.municipal

import io.github.reihlinstinct.reporter.security.ReporterSettings

/** Explicit owner-approved compatibility mode, not a verified municipal passport contract. */
object PassportSubmission {
    // TODO: remove once a verified municipal passport contact type is supported.
    /**
     * Deterministic stand-in for the city ID field, derived from the whole passport number.
     *
     * Scheme (v5): normalize = keep only ASCII A-Z, a-z and 0-9, upper-case the letters (no Unicode
     * folding, so Kotlin and Swift cannot disagree; every other character is dropped).
     * Hash = SHA-256 of "reporter-passport-id-v5:" + normalized, first 8 bytes as an unsigned
     * big-endian number, modulo 5*10^7. The quotient by 10^7 (0..4) plus 5 is the first digit (5 to 9,
     * no rejection loop); the remainder (zero-filled to 7 places) is the other 7 digits. Check digit = the
     * standard Israeli ID check digit over the 8 digits. Result: a 9-digit value that passes the city's
     * check-digit validation. It is a hash, not a real ID, and is disclosed as such. The leading digit is
     * not a claim about any reserved or unassigned range. Shared vectors: app/src/test/resources/passport/normalization-vectors.json.
     */
    private const val ID_DERIVATION_DOMAIN = "reporter-passport-id-v5:"
    fun normalizePassport(number: String): String = buildString {
        for (ch in number) when (ch) {
            in 'A'..'Z', in '0'..'9' -> append(ch)
            in 'a'..'z' -> append(ch - 32)
        }
    }
    /** Israeli ID check digit for the first 8 digits of a 9-digit ID. */
    fun israeliCheckDigit(first8: String): Int {
        require(first8.length == 8 && first8.all { it in '0'..'9' })
        var total = 0
        first8.forEachIndexed { i, ch ->
            val product = (ch - '0') * (if (i % 2 == 0) 1 else 2)
            total += if (product > 9) product - 9 else product
        }
        return (10 - total % 10) % 10
    }
    /** The 9-digit derived ID: 8 hash digits followed by the Israeli check digit. */
    fun derivedId(passportNumber: String): String {
        val normalized = normalizePassport(passportNumber)
        require(normalized.isNotEmpty())
        val digest = java.security.MessageDigest.getInstance("SHA-256")
            .digest((ID_DERIVATION_DOMAIN + normalized).toByteArray(Charsets.UTF_8))
        var value = 0L
        for (i in 0 until 8) value = (value shl 8) or (digest[i].toLong() and 0xff)
        val v = java.lang.Long.remainderUnsigned(value, 50_000_000L)
        val core = (5 + v / 10_000_000L).toString() + (v % 10_000_000L).toString().padStart(7, '0')
        return core + israeliCheckDigit(core)
    }
    /** The 9-digit value sent in the city ID field for a passport holder. */
    fun idForPayload(settings: ReporterSettings): String {
        require(validPassport(settings.passportNumber))
        return derivedId(settings.passportNumber)
    }
    // User-chosen: user states the 057 prefix is unassigned; unverified by us.
    // TODO remove with native international support.
    const val INTERNATIONAL_PHONE_PLACEHOLDER = "0571234567"
    fun isIsraeliPhone(phone: String): Boolean = try {
        MunicipalPayloads.normalizePhone(phone).matches(Regex("05[0-9]{8}"))
    } catch (_: Exception) { false }
    private val disclosurePrefixes = listOf("הדיווח נשלח על ידי בעל/ת דרכון שמספרו ", "מספר הטלפון של המדווח/ת ליצירת קשר הוא ")
    private fun isLeadingInvisible(ch: Char): Boolean =
        ch.isWhitespace() || Character.getType(ch) == Character.FORMAT.toInt()
    private fun stripLeadingInvisibles(line: String): String =
        line.dropWhile(::isLeadingInvisible)
    private fun hasLeadingBidiControl(line: String): Boolean =
        line.takeWhile(::isLeadingInvisible).any { it in '\u202a'..'\u202e' }
    private fun isDisclosureLine(line: String): Boolean =
        disclosurePrefixes.any { prefix -> stripLeadingInvisibles(line).startsWith(prefix) }
    fun reconcileDisclosure(text: String, settings: ReporterSettings): String {
        require(validProfile(settings))
        val base = text.lines().filterNot(::isDisclosureLine).joinToString("\n").trimEnd()
        val current = disclosure(settings)
        return if (current.isEmpty()) base else base + "\n\n" + current
    }
    fun isSupportedPhone(phone: String): Boolean = try {
        val normalized = MunicipalPayloads.normalizePhone(phone)
        isIsraeliPhone(normalized) || (normalized.matches(Regex("\\+[1-9][0-9]{7,14}")) && !normalized.startsWith("+972"))
    } catch (_: Exception) { false }
    fun validProfile(settings: ReporterSettings): Boolean =
        (!settings.passportMode || validPassport(settings.passportNumber)) &&
        isSupportedPhone(settings.phone)
    // Owner ruling: phone compatibility applies independently of passport mode.
    // Foreign contact numbers use the shared phone placeholder only after
    // exact report disclosure approval; national-ID reporters keep their actual ID.
    fun phoneForPayload(settings: ReporterSettings): String {
        require(isSupportedPhone(settings.phone))
        return if (isIsraeliPhone(settings.phone)) MunicipalPayloads.normalizePhone(settings.phone) else INTERNATIONAL_PHONE_PLACEHOLDER
    }
    fun validPassport(number: String): Boolean = number.trim().matches(Regex("[\\p{L}\\p{N} -]{3,40}")) && number.trim().last().isLetterOrDigit() &&
        normalizePassport(number).length >= 3
    fun disclosure(settings: ReporterSettings): String {
        require(validProfile(settings))
        val passport = settings.passportNumber.trim()
        val suffix = passport.takeLast(minOf(3, (passport.length - 1).coerceAtLeast(0)))
        val passportLine = if (settings.passportMode) "הדיווח נשלח על ידי בעל/ת דרכון שמספרו xxxxx" + suffix +
            "; המדווח/ת אינו/ה מחזיק/ה בתעודת זהות ישראלית. בשדה תעודת הזהות בממשק נשלח מספר מזהה שנגזר מהדרכון בגיבוב, ולא מספר תעודת זהות של המדווח/ת. ייתכן שהמספר חופף במקרה למספר תעודת זהות אמיתי של אדם אחר; אין למזג או להחליף בעקבות דיווח זה רשומת איש קשר קיימת, ובמקרה של התאמה יש לפנות למדווח/ת לפני כל פעולה." else ""
        val phoneLine = if (!isIsraeliPhone(settings.phone)) "מספר הטלפון של המדווח/ת ליצירת קשר הוא " + MunicipalPayloads.normalizePhone(settings.phone) +
            ". בשדה הטלפון בממשק נשלח מספר מציין מקום " + INTERNATIONAL_PHONE_PLACEHOLDER + ", ולא מספר הטלפון של המדווח/ת." else ""
        return listOf(passportLine, phoneLine).filter { it.isNotEmpty() }.joinToString("\n")
    }
    fun hasReviewedDisclosure(text: String, settings: ReporterSettings): Boolean =
        validProfile(settings) && run {
            val expected = disclosure(settings).lines().filter { it.isNotEmpty() }
            // Detection stays broad so reconciliation also removes hidden stale lines.
            val recognized = text.lines().filter(::isDisclosureLine)
            val actual = recognized.map(::stripLeadingInvisibles)
            recognized.none(::hasLeadingBidiControl) &&
                actual.size == expected.size && actual.toSet() == expected.toSet()
        }
}
