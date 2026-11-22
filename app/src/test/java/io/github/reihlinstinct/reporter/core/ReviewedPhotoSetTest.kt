package io.github.reihlinstinct.reporter.core

import org.junit.Assert.*
import org.junit.Test

/** Synthetic hashes only. */
class ReviewedPhotoSetTest {
    private fun h(c: Char) = c.toString().repeat(64)
    private fun ev(id: String, c: Char) = Evidence(id, h(c), null, null, null)
    private val draft = ReviewDraft(ev("r", 'a'), "", "addr", "s", "t", emptySet())
        .addPhotos(listOf(ExtraPhoto(ev("p2", 'b'), "originals/p2.jpg"), ExtraPhoto(ev("p3", 'c'), "originals/p3.jpg")))
    private fun rp(o: Char, x: Char) = ReviewedPhoto(h(o), h(x))
    private val good = listOf(rp('a', '1'), rp('b', '2'), rp('c', '3'))

    @Test fun exactOrderedSetIsAccepted() {
        val set = ReviewedPhotoSet.of(draft, good)!!
        assertTrue(set.matches(draft))
        assertEquals(64, set.bindingDigest(draft)!!.length)
    }
    @Test fun missingExtraReorderedOrDuplicateOutgoingIsRefused() {
        assertNull(ReviewedPhotoSet.of(draft, good.take(2)))
        assertNull(ReviewedPhotoSet.of(draft, good + rp('d', '4')))
        assertNull(ReviewedPhotoSet.of(draft, listOf(good[1], good[0], good[2])))
        assertNull(ReviewedPhotoSet.of(draft, listOf(rp('a', '1'), rp('b', '1'), rp('c', '3'))))
        assertNull(ReviewedPhotoSet.of(draft, listOf(rp('a', '1'), rp('b', '2'), rp('d', '3'))))
    }
    @Test fun bindingChangesWithAnyOutgoingHashAndWithAnyDraftEdit() {
        val base = ReviewedPhotoSet.of(draft, good)!!.bindingDigest(draft)!!
        assertEquals(base, ReviewedPhotoSet.of(draft, good)!!.bindingDigest(draft))
        assertNotEquals(base, ReviewedPhotoSet.of(draft, listOf(rp('a', '1'), rp('b', '2'), rp('c', '4')))!!.bindingDigest(draft))
        // A plate, address or text edit must invalidate the review even though the photos are unchanged.
        val set = ReviewedPhotoSet.of(draft, good)!!
        assertNotEquals(base, set.bindingDigest(draft.edit(address = "other address")))
        assertNotEquals(base, set.bindingDigest(draft.edit(text = "other text")))
    }
    @Test fun draftWithAnotherPhotoNoLongerMatches() {
        val set = ReviewedPhotoSet.of(draft, good)!!
        assertNull(set.bindingDigest(draft.removePhoto("p3")))
        assertFalse(set.matches(draft.removePhoto("p3")))
        assertFalse(set.matches(draft.addPhotos(listOf(ExtraPhoto(ev("p4", 'd'), "originals/p4.jpg")))))
    }
    @Test fun badHashesAreRejected() {
        assertThrows(IllegalArgumentException::class.java) { ReviewedPhoto("xyz", h('1')) }
    }
}
