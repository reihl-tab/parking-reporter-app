package io.github.reihlinstinct.reporter.municipal

import java.io.File
import java.nio.file.Files
import org.junit.Assert.*
import org.junit.Test

class ApprovedReportCiBridgeTest {
    private class Client(var refuseCreate: Boolean = false, var refusePhoto: Boolean = false) : MunicipalClient {
        val calls = mutableListOf<String>()
        var payload: Map<String, Any?>? = null
        override fun login(): String { calls += "login"; return "synthetic-token" }
        override fun subjectCategories(token: String): List<io.github.reihlinstinct.reporter.core.MunicipalSubject> =
            error("A catalog fetch is not a known-category submission prerequisite")
        override fun upsertContact(token: String, contact: LinkedHashMap<String, Any?>): Map<String, Any?> {
            calls += "contact"; return mapOf("ContactIdInCRM" to "synthetic-contact")
        }
        override fun createCase(token: String, contact: LinkedHashMap<String, Any?>, report: LinkedHashMap<String, Any?>): Map<String, Any?> {
            calls += "create"; payload = report.toMap()
            check(!refuseCreate)
            return mapOf("CaseIdInCRM" to "00000000-0000-0000-0000-000000000000", "WebCaseIdInCRM" to "synthetic-web", "CaseNumberInCRM" to null)
        }
        override fun attachPhoto(token: String, caseIdInCRM: String, webCaseIdInCRM: String, fileName: String, jpeg: ByteArray) {
            assertEquals("00000000-0000-0000-0000-000000000000", caseIdInCRM)
            assertEquals("synthetic-web", webCaseIdInCRM)
            calls += "attach:$fileName"; check(!refusePhoto)
        }
    }

    private fun report(root: File, count: Int = 2): Map<String, Any?> {
        val photos = (1..count).map { index ->
            val file = File(root, "photos/approved-$index.jpg"); file.parentFile.mkdirs()
            val image = java.awt.image.BufferedImage(12, 12, java.awt.image.BufferedImage.TYPE_INT_RGB)
            val graphics = image.createGraphics()
            graphics.color = java.awt.Color((index * 400001) and 0xFFFFFF)
            graphics.fillRect(0, 0, 12, 12); graphics.dispose()
            javax.imageio.ImageIO.write(image, "jpg", file); image.flush()
            val hash = java.security.MessageDigest.getInstance("SHA-256").digest(file.readBytes()).joinToString("") { "%02x".format(it) }
            mapOf("path" to "photos/approved-$index.jpg", "sha256" to hash)
        }
        return mapOf("reportId" to "synthetic-data", "text" to "  Exact synthetic approved wording.\n", "subjectCode" to "7654321",
            "streetCode" to "", "streetName" to "", "houseNumber" to "", "locationDescription" to "Opposite a synthetic landmark",
            "coordinateX" to 220000, "coordinateY" to 630000, "photos" to photos)
    }

    private fun prepare(bridge: ApprovedReportCiBridge, report: Map<String, Any?>) {
        bridge.call(mapOf("operation" to "prepare", "report" to report))
        bridge.call(mapOf("operation" to "login"))
    }

    @Test fun knownNumericCategoryAndApprovedWordingRemainDataWithoutCatalogFetch() {
        val root=Files.createTempDirectory("approved-data").toFile()
        try {
            for (code in listOf("1280", "1145", "7654321", "987654321012")) {
                val report=report(root)+( "subjectCode" to code)
                val client=Client(); val bridge=ApprovedReportCiBridge(client,linkedMapOf(),root)
                prepare(bridge,report)
                bridge.call(mapOf("operation" to "create","report" to report))
                assertEquals(code,client.payload!!["CaseSubjectCode"])
                assertEquals(report["text"],client.payload!!["CaseDescription"])
                assertEquals("",client.payload!!["CaseHouseNumber"])
                assertEquals(report["locationDescription"],client.payload!!["CaseAddressText"])
                assertEquals(listOf("login","contact","create"),client.calls)
            }
        } finally { root.deleteRecursively() }
    }

    @Test fun allApprovedPhotosAttachExactlyOnceToOneReturnedReference() {
        val root=Files.createTempDirectory("approved-photos").toFile()
        try {
            val report=report(root,4);val client=Client();val bridge=ApprovedReportCiBridge(client,linkedMapOf(),root)
            prepare(bridge,report)
            val case=bridge.call(mapOf("operation" to "create","report" to report))["case"]
            @Suppress("UNCHECKED_CAST") val photos=report["photos"] as List<Map<String,Any?>>
            photos.forEach { bridge.call(mapOf("operation" to "attach","case" to case,"photo" to it)) }
            assertEquals(1,client.calls.count { it=="create" })
            assertEquals(4,client.calls.count { it.startsWith("attach:") })
            assertThrows(IllegalStateException::class.java) { bridge.call(mapOf("operation" to "attach","case" to case,"photo" to photos[0])) }
            assertThrows(IllegalStateException::class.java) { bridge.call(mapOf("operation" to "create","report" to report)) }
        } finally { root.deleteRecursively() }
    }

    @Test fun changedTextCategoryOrPhotoSetCannotUsePreparedPermission() {
        val root=Files.createTempDirectory("approved-freeze").toFile()
        try {
            val report=report(root);val client=Client();val bridge=ApprovedReportCiBridge(client,linkedMapOf(),root)
            prepare(bridge,report)
            for(change in listOf(mapOf("text" to "changed"),mapOf("subjectCode" to "1280"),mapOf("photos" to emptyList<Any>()))) {
                assertThrows(IllegalArgumentException::class.java) { bridge.call(mapOf("operation" to "create","report" to report+change)) }
            }
            assertEquals(listOf("login"),client.calls)
        } finally { root.deleteRecursively() }
    }

    @Test fun structuralFailuresAndWrongOptionalVehicleIdentityRefuseBeforeLogin() {
        val root=Files.createTempDirectory("approved-structure").toFile()
        try {
            val report=report(root)
            for(change in listOf(mapOf("subjectCode" to "not-a-code"),mapOf("subjectCode" to 1280),
                mapOf("coordinateX" to 220000.5),mapOf("coordinateY" to true),mapOf("streetCode" to "123"),
                mapOf("plate" to "1234567"),mapOf("text" to " "),mapOf("locationDescription" to ""),
                mapOf("houseNumber" to "invented number"),mapOf("routingOverride" to "not allowed"))) {
                val client=Client();val bridge=ApprovedReportCiBridge(client,linkedMapOf(),root)
                assertThrows(Exception::class.java) { bridge.call(mapOf("operation" to "prepare","report" to report+change)) }
                assertTrue(client.calls.isEmpty())
            }
            val withPlate=report+mapOf("plate" to "1234567","text" to "Synthetic vehicle 1234567.")
            assertEquals(withPlate["text"],ApprovedReportCiBridge.payload(withPlate)["CaseDescription"])
        } finally { root.deleteRecursively() }
    }

    @Test fun duplicateTamperedOrUnapprovedPhotoRefuses() {
        val root=Files.createTempDirectory("approved-image").toFile()
        try {
            val report=report(root)
            @Suppress("UNCHECKED_CAST") val photos=report["photos"] as List<Map<String,Any?>>
            for(wrong in listOf(listOf(photos[0],photos[0]),listOf(photos[0]+("path" to "../outside.jpg")),
                listOf(photos[0]+("sha256" to "f".repeat(64))),emptyList())) {
                val client=Client();val bridge=ApprovedReportCiBridge(client,linkedMapOf(),root)
                assertThrows(Exception::class.java) { bridge.call(mapOf("operation" to "prepare","report" to report+("photos" to wrong))) }
                assertTrue(client.calls.isEmpty())
            }
            val client=Client();val bridge=ApprovedReportCiBridge(client,linkedMapOf(),root)
            prepare(bridge,report)
            val case=bridge.call(mapOf("operation" to "create","report" to report))["case"]
            assertThrows(IllegalArgumentException::class.java) { bridge.call(mapOf("operation" to "attach","case" to case,"photo" to photos[0]+("path" to "photos/other.jpg"))) }
            assertThrows(IllegalArgumentException::class.java) { bridge.call(mapOf("operation" to "attach","case" to mapOf("WebCaseIdInCRM" to "other"),"photo" to photos[0])) }
        } finally { root.deleteRecursively() }
    }

    @Test fun cityCreateAndAddFileFailuresNeverEnableTheSameWriteAgain() {
        val root=Files.createTempDirectory("approved-uncertain").toFile()
        try {
            val report=report(root);val refused=Client(refuseCreate=true);val createBridge=ApprovedReportCiBridge(refused,linkedMapOf(),root)
            prepare(createBridge,report)
            repeat(2) { assertThrows(IllegalStateException::class.java) { createBridge.call(mapOf("operation" to "create","report" to report)) } }
            assertEquals(1,refused.calls.count { it=="create" })
            val uncertain=Client(refusePhoto=true);val photoBridge=ApprovedReportCiBridge(uncertain,linkedMapOf(),root)
            prepare(photoBridge,report)
            val case=photoBridge.call(mapOf("operation" to "create","report" to report))["case"]
            @Suppress("UNCHECKED_CAST") val first=(report["photos"] as List<Map<String,Any?>>)[0]
            repeat(2) { assertThrows(IllegalStateException::class.java) { photoBridge.call(mapOf("operation" to "attach","case" to case,"photo" to first)) } }
            assertEquals(1,uncertain.calls.count { it.startsWith("attach:") })
        } finally { root.deleteRecursively() }
    }
}
