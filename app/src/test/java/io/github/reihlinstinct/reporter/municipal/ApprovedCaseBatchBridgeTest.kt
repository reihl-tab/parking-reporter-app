package io.github.reihlinstinct.reporter.municipal

import java.io.File
import java.nio.file.Files
import org.junit.Assert.*
import org.junit.Test
import io.github.reihlinstinct.reporter.core.MunicipalSubject

class ApprovedCaseBatchBridgeTest {
    private class Client(val failCreate: Int? = null, val failAttach: Boolean = false,
                         val categoryPresent: Boolean = true) : MunicipalClient {
        val calls = mutableListOf<String>()
        var count = 0
        override fun login(): String { calls.add("login"); return "synthetic-token" }
        override fun subjectCategories(token: String): List<MunicipalSubject> {
            calls.add("catalog")
            return if (categoryPresent) listOf(MunicipalSubject("1145", "synthetic", emptyList(), true)) else emptyList()
        }
        override fun upsertContact(token: String, contact: LinkedHashMap<String, Any?>): Map<String, Any?> {
            calls.add("contact"); return mapOf("ContactIdInCRM" to "synthetic-contact")
        }
        override fun createCase(token: String, contact: LinkedHashMap<String, Any?>,
                                report: LinkedHashMap<String, Any?>): Map<String, Any?> {
            count += 1; calls.add("create$count")
            if (count == failCreate) error("synthetic ambiguous create")
            return mapOf("CaseIdInCRM" to "00000000-0000-0000-0000-000000000000",
                         "WebCaseIdInCRM" to "synthetic-web$count", "CaseNumberInCRM" to null)
        }
        override fun attachPhoto(token: String, caseIdInCRM: String, webCaseIdInCRM: String,
                                 fileName: String, jpeg: ByteArray) {
            assertEquals("synthetic-web$count", webCaseIdInCRM)
            calls.add("attach$count")
            if (failAttach) error("synthetic ambiguous attachment")
        }
    }

    private fun report(root: File, id: String, colour: Int = 0): Map<String, Any?> {
        val f = File(root, "reports/$id/photos/approved.jpg"); f.parentFile.mkdirs()
        val im = java.awt.image.BufferedImage(4, 4, java.awt.image.BufferedImage.TYPE_INT_RGB)
        im.setRGB(0, 0, colour); javax.imageio.ImageIO.write(im, "jpg", f); im.flush()
        val hash = java.security.MessageDigest.getInstance("SHA-256").digest(f.readBytes())
            .joinToString("") { "%02x".format(it) }
        return linkedMapOf("reportId" to id, "text" to "synthetic vehicle1234567 $id", "plate" to "1234567",
            "subjectCode" to "1145", "streetCode" to "123", "streetName" to "synthetic street",
            "houseNumber" to "8", "coordinateX" to 220000, "coordinateY" to 630000,
            "photos" to listOf(mapOf("path" to "photos/approved.jpg", "sha256" to hash)))
    }

    private fun prepared(root: File, client: Client, reports: List<Map<String, Any?>>): ApprovedCaseBatchBridge {
        val bridge = ApprovedCaseBatchBridge(client, linkedMapOf(), root)
        reports.forEach { bridge.call(mapOf("operation" to "prepare", "report" to it)) }
        assertTrue(client.calls.isEmpty())
        bridge.call(mapOf("operation" to "login"))
        return bridge
    }

    @Suppress("UNCHECKED_CAST")
    private fun create(bridge: ApprovedCaseBatchBridge, report: Map<String, Any?>): Map<String, Any?> =
        bridge.call(mapOf("operation" to "create", "report" to report))["case"] as Map<String, Any?>

    @Suppress("UNCHECKED_CAST")
    private fun attach(bridge: ApprovedCaseBatchBridge, case: Map<String, Any?>, report: Map<String, Any?>) =
        bridge.call(mapOf("operation" to "attach", "case" to case,
            "photo" to (report["photos"] as List<Map<String, Any?>>).single()))

    @Test fun threeSeparateCasesShareOneLoginAndCatalog() {
        val root = Files.createTempDirectory("synthetic-approved-batch").toFile()
        try {
            val c = Client(); val reports = (1..3).map { report(root, "case$it", it*255) }
            val b = prepared(root, c, reports)
            reports.forEach { attach(b, create(b, it), it) }
            assertEquals(listOf("login", "catalog", "contact", "create1", "attach1",
                "contact", "create2", "attach2", "contact", "create3", "attach3"), c.calls)
            assertThrows(IllegalStateException::class.java) { create(b, reports.last()) }
        } finally { root.deleteRecursively() }
    }

    @Test fun invalidLastPhotoStopsBeforeLoginAndPoisonsWholeBridge() {
        val root = Files.createTempDirectory("synthetic-approved-batch").toFile()
        try {
            val c = Client(); val b = ApprovedCaseBatchBridge(c, linkedMapOf(), root)
            val first = report(root, "first"); val last = report(root, "last")
            b.call(mapOf("operation" to "prepare", "report" to first))
            File(root, "reports/last/photos/approved.jpg").writeBytes(byteArrayOf(1, 2, 3))
            assertThrows(IllegalArgumentException::class.java) { b.call(mapOf("operation" to "prepare", "report" to last)) }
            assertThrows(IllegalStateException::class.java) { b.call(mapOf("operation" to "login")) }
            assertTrue(c.calls.isEmpty())
        } finally { root.deleteRecursively() }
    }

    @Test fun laterCreateFailureNeverContinuesOrRelogsIn() {
        val root = Files.createTempDirectory("synthetic-approved-batch").toFile()
        try {
            val c = Client(failCreate=2); val reports = (1..3).map { report(root, "case$it") }
            val b = prepared(root, c, reports)
            attach(b, create(b, reports[0]), reports[0])
            assertThrows(IllegalStateException::class.java) { create(b, reports[1]) }
            assertThrows(IllegalStateException::class.java) { create(b, reports[2]) }
            assertThrows(IllegalStateException::class.java) { b.call(mapOf("operation" to "login")) }
            assertEquals(2, c.count); assertEquals(1, c.calls.count { it == "login" })
        } finally { root.deleteRecursively() }
    }

    @Test fun wrongCasePhotoOrderOrChangedPayloadPoisonsInsteadOfSwitchingCase() {
        for (failure in listOf("case", "photo", "order", "payload")) {
            val root = Files.createTempDirectory("synthetic-approved-batch").toFile()
            try {
                val c = Client(); val first = report(root, "first"); val last = report(root, "last", 0xffffff)
                val b = prepared(root, c, listOf(first, last))
                when (failure) {
                    "order" -> assertThrows(IllegalArgumentException::class.java) { create(b, last) }
                    "payload" -> assertThrows(IllegalArgumentException::class.java) { create(b, first + ("text" to "changed1234567")) }
                    "case" -> {
                        val receipt = create(b, first)
                        assertThrows(IllegalArgumentException::class.java) { attach(b, receipt + ("WebCaseIdInCRM" to "another"), first) }
                    }
                    "photo" -> {
                        val receipt = create(b, first)
                        assertThrows(IllegalArgumentException::class.java) { attach(b, receipt, last) }
                    }
                }
                assertThrows(IllegalStateException::class.java) { create(b, last) }
                assertTrue(c.calls.none { it.startsWith("attach") })
            } finally { root.deleteRecursively() }
        }
    }

    @Test fun absentCategoryAndAttachmentFailureBlockAllLaterWrites() {
        val root = Files.createTempDirectory("synthetic-approved-batch").toFile()
        try {
            val r = report(root, "first"); val next = report(root, "next")
            val absent = Client(categoryPresent=false)
            assertThrows(IllegalArgumentException::class.java) { prepared(root, absent, listOf(r, next)) }
            assertEquals(listOf("login", "catalog"), absent.calls)
            val c = Client(failAttach=true); val b = prepared(root, c, listOf(r, next))
            val receipt = create(b, r)
            assertThrows(IllegalStateException::class.java) { attach(b, receipt, r) }
            assertThrows(IllegalStateException::class.java) { create(b, next) }
            assertEquals(1, c.count)
        } finally { root.deleteRecursively() }
    }

    @Test fun traversalDuplicateIdentityAndNonSidewalkTopicNeverLogin() {
        for (failure in listOf("path", "duplicate", "topic", "empty")) {
            val root = Files.createTempDirectory("synthetic-approved-batch").toFile()
            try {
                val c = Client(); val b = ApprovedCaseBatchBridge(c, linkedMapOf(), root)
                val r = report(root, "first")
                when (failure) {
                    "path" -> assertThrows(IllegalArgumentException::class.java) { b.call(mapOf("operation" to "prepare", "report" to r + ("reportId" to "../escape"))) }
                    "topic" -> assertThrows(IllegalArgumentException::class.java) { b.call(mapOf("operation" to "prepare", "report" to r + ("subjectCode" to "1068"))) }
                    "empty" -> assertThrows(IllegalStateException::class.java) { b.call(mapOf("operation" to "login")) }
                    "duplicate" -> {
                        b.call(mapOf("operation" to "prepare", "report" to r))
                        assertThrows(IllegalArgumentException::class.java) { b.call(mapOf("operation" to "prepare", "report" to r)) }
                    }
                }
                assertTrue(c.calls.isEmpty())
            } finally { root.deleteRecursively() }
        }
    }
}
