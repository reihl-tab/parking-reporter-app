package io.github.reihlinstinct.reporter.core

import io.github.reihlinstinct.reporter.ledger.DraftCodec
import org.junit.Assert.*
import org.junit.Test

/** Synthetic metadata only. No private photos, user locations, or municipal traffic. */
class ReviewDraftPhotosTest {
    private fun ev(id: String, c: Char) = Evidence(id, c.toString().repeat(64), "2026-01-01T12:00:00Z", 31.0, 35.0)
    private fun extra(id: String, c: Char) = ExtraPhoto(ev(id, c), "originals/$id.jpg")
    private val base = ReviewDraft(ev("report-1", 'a'), "", "addr", "subject", "text", emptySet())

    @Test fun legacySingleDraftDigestAndJsonAreUnchanged() {
        assertEquals(1, base.photoCount)
        assertFalse(DraftCodec.encode(base).contains("photos"))
        assertEquals(base, DraftCodec.decode(DraftCodec.encode(base)))
    }
    @Test fun addingPhotosKeepsReportIdOrderAndChangesDigest() {
        val d = base.addPhotos(listOf(extra("p2", 'b'), extra("p3", 'c')))
        assertEquals("report-1", d.photoSet().reportId)
        assertEquals(listOf("report-1", "p2", "p3"), d.photoSet().photos.map { it.stableId })
        assertNotEquals(base.digest(), d.digest())
        assertEquals(d, DraftCodec.decode(DraftCodec.encode(d)))
        assertEquals(d.digest(), DraftCodec.decode(DraftCodec.encode(d)).digest())
    }
    @Test fun reorderChangesDigest() {
        val a = base.addPhotos(listOf(extra("p2", 'b'), extra("p3", 'c')))
        val b = base.addPhotos(listOf(extra("p3", 'c'), extra("p2", 'b')))
        assertNotEquals(a.digest(), b.digest())
    }
    @Test fun invalidSelectionIsAllOrNothing() {
        val d = base.addPhotos(listOf(extra("p2", 'b')))
        assertThrows(IllegalArgumentException::class.java) { d.addPhotos(listOf(extra("p3", 'c'), extra("p4", 'b'))) }
        assertThrows(IllegalArgumentException::class.java) { d.addPhotos(listOf(extra("p5", 'a'))) }
        assertEquals(2, d.photoCount)
    }
    @Test fun photoOwnedByAnotherReportIsRefused() {
        assertThrows(IllegalArgumentException::class.java) { base.addPhotos(listOf(extra("p2", 'b')), setOf("b".repeat(64))) }
    }
    @Test fun removeSecondaryKeepsIdentityAndPrimaryRefuses() {
        val d = base.addPhotos(listOf(extra("p2", 'b'), extra("p3", 'c')))
        val r = d.removePhoto("p2")
        assertEquals(listOf("report-1", "p3"), r.photoSet().photos.map { it.stableId })
        assertThrows(IllegalArgumentException::class.java) { d.removePhoto("report-1") }
        assertThrows(IllegalArgumentException::class.java) { d.removePhoto("nope") }
        assertEquals(base.digest(), d.removePhoto("p2").removePhoto("p3").digest())
    }
    @Test fun editsAndConfirmationKeepPhotos() {
        val d = base.addPhotos(listOf(extra("p2", 'b'))).edit(address = "other")
        assertEquals(2, d.photoCount)
        assertEquals(2, d.confirmEvidence("t", 1.0, 2.0).photoCount)
    }
    @Test fun unsafePathsAreRefused() {
        for (p in listOf("../x.jpg", "/abs.jpg", "originals/../x", "originals/", "other/x.jpg"))
            assertThrows(IllegalArgumentException::class.java) { ExtraPhoto(ev("p", 'b'), p) }
    }

    @Test fun localLimitIsFiveTotalIncludingPrimary() {
        val four = base.addPhotos(listOf(extra("p2", 'b'), extra("p3", 'c'), extra("p4", 'd'), extra("p5", 'e')))
        assertEquals(5, four.photoCount)
        assertThrows(IllegalArgumentException::class.java) { four.addPhotos(listOf(extra("p6", 'f'))) }
        assertThrows(IllegalArgumentException::class.java) {
            base.addPhotos(listOf("b", "c", "d", "e", "f").mapIndexed { i, c -> extra("q$i", c[0]) }) }
        assertEquals(4, four.removePhoto("p5").photoCount)
        assertEquals(5, four.removePhoto("p5").addPhotos(listOf(extra("p9", '1'))).photoCount)
    }
}
