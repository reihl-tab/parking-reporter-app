package io.github.reihlinstinct.reporter.core

import java.security.MessageDigest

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
 */
class ReviewedPhotoSet private constructor(val photos: List<ReviewedPhoto>) {
    /** Changes when any original, any outgoing byte hash or the order changes. */
    fun digest(): String {
        val canonical = (listOf("reviewed-photos-v1", photos.size.toString()) +
            photos.flatMap { listOf(it.originalSha256, it.outgoingSha256) })
            .joinToString("") { "${it.toByteArray(Charsets.UTF_8).size}:$it" }
        return MessageDigest.getInstance("SHA-256").digest(canonical.toByteArray(Charsets.UTF_8))
            .joinToString("") { "%02x".format(it) }
    }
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
