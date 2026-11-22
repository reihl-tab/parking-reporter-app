package io.github.reihlinstinct.reporter.core

/** One reviewed photo: the immutable original and the exact outgoing derivative the person saw. */
data class ReviewedPhoto(val originalSha256: String, val outgoingSha256: String) {
    init {
        require(originalSha256.matches(HASH) && outgoingSha256.matches(HASH)) { "invalid photo hash" }
    }
    private companion object { val HASH = Regex("[a-f0-9]{64}") }
}

/**
 * The ordered set of outgoing photos bound to a draft. Send may only use it when it matches the draft's
 * photos one-to-one in the same order and no outgoing image appears twice, so a missing, reordered, extra
 * or swapped image refuses instead of being sent. Pure model: it sends nothing.
 * It holds no digest of its own: acceptance is [bindingDigest], which composes the existing draft binding.
 */
class ReviewedPhotoSet private constructor(val photos: List<ReviewedPhoto>) {
    /**
     * The ONE acceptance digest: [DraftPhotoSet.bindingDigest] over the draft's own digest (plate, address, text,
     * time, place, every photo) and the outgoing hash of each photo. Null when this set does not match the draft's
     * photos, so a reviewed set can never stand in for a changed draft or a changed photo list.
     */
    fun bindingDigest(draft: ReviewDraft): String? =
        if (!matches(draft)) null
        else draft.photoSet().bindingDigest(draft.digest(), photos.associate { it.originalSha256 to it.outgoingSha256 })
    fun matches(draft: ReviewDraft): Boolean =
        photos.map { it.originalSha256 } == draft.photoSet().photos.map { it.originalSha256 }

    companion object {
        /** Null unless every draft photo has exactly one outgoing image, in order, with distinct outgoing hashes. */
        fun of(draft: ReviewDraft, outgoing: List<ReviewedPhoto>): ReviewedPhotoSet? {
            val expected = draft.photoSet().photos.map { it.originalSha256 }
            if (outgoing.size != expected.size || outgoing.map { it.originalSha256 } != expected) return null
            if (outgoing.map { it.outgoingSha256 }.toSet().size != outgoing.size) return null
            return ReviewedPhotoSet(outgoing)
        }
    }
}
