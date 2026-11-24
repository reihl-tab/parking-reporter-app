package io.github.reihlinstinct.reporter.core

import org.junit.Assert.*
import org.junit.Test

class ReportIssueIdentityTest {
    private val photo = "a".repeat(64)
    private val seed = ByteArray(32) { it.toByte() }
    private fun car(plate: String = "1234567", category: String = "1145") =
        ReportIssueIdentity.identity(photo, "test-v1", seed, ReportIssueIdentity.Kind.VEHICLE, category, realPlate = plate)
    private fun issue(id: String = "synthetic-issue", category: String = "1280") =
        ReportIssueIdentity.identity(photo, "test-v1", seed, ReportIssueIdentity.Kind.NONVEHICLE, category, issueId = id)
    @Test fun samePlateNormalizedButDifferentVehiclesStayDistinct() {
        assertEquals("618326999da3fb1f1785430ee2a38696959b6436b489a00cb86ff1bbe406ab82", car());
        assertEquals(car(), car("12-345-67")); assertNotEquals(car(), car("1234568"))
        assertEquals(car(), car(category = "1144"))
    }
    @Test fun issuesStayPlateFreeAndDistinctEvenInSameCategory() {
        assertNotEquals(issue(), issue("second-issue")); assertEquals(issue(), issue(category = "17841"))
        assertNotEquals(car(), issue("1234567"))
    }
    @Test fun nonparkingReuseWarnsThenAllowsBoundAcknowledgment() {
        val kind = ReportIssueIdentity.Kind.NONVEHICLE
        val first = ReportIssueIdentity.admit(kind, photo, issue(), "b".repeat(64), "c".repeat(64), true, false)
        assertFalse(first.mayReserve); assertEquals("REUSED_PHOTO", first.warning!!.code)
        assertTrue(ReportIssueIdentity.admit(kind, photo, issue(), "b".repeat(64), "c".repeat(64), true, false, first.warning).mayReserve)
        assertFalse(ReportIssueIdentity.admit(kind, photo, issue(), "b".repeat(64), "d".repeat(64), true, false, first.warning).mayReserve)
    }
    @Test fun sameIssueHoldCannotBeAcknowledgedAway() {
        val warning = ReportIssueIdentity.ReuseWarning(photo, issue(), "b".repeat(64), "c".repeat(64))
        assertThrows(IllegalStateException::class.java) {
            ReportIssueIdentity.admit(ReportIssueIdentity.Kind.NONVEHICLE, photo, issue(), "b".repeat(64), "c".repeat(64), true, true, warning)
        }
    }
    @Test fun parkingCannotPretendToBeNonvehicle() {
        assertThrows(IllegalArgumentException::class.java) { issue(category = "1145") }
        assertThrows(IllegalArgumentException::class.java) {
            ReportIssueIdentity.identity(photo, "test-v1", seed, ReportIssueIdentity.Kind.NONVEHICLE, "1280", realPlate = "1234567", issueId = "x")
        }
    }
    @Test fun noncanonicalCategoryAliasesRefuseBeforeIdentity() {
        for (category in listOf("01144", "001145", "01280", "0", "00", "١٢٨٠", "1280\n")) {
            assertThrows(IllegalArgumentException::class.java) { issue(category = category) }
        }
    }
}
