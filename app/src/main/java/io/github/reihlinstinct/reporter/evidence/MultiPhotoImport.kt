package io.github.reihlinstinct.reporter.evidence

import io.github.reihlinstinct.reporter.core.DraftPhotoSet
import io.github.reihlinstinct.reporter.core.Evidence
import io.github.reihlinstinct.reporter.core.ExtraPhoto
import java.io.File

/**
 * Whole-selection import of additional photos into the CURRENT draft. Pure orchestration with injected I/O,
 * so it is tested on the JVM. It never groups by time or place, never converts an original, and leaves no
 * copied original behind unless the caller then owns it through the ledger claim.
 */
object MultiPhotoImport {
    sealed class Prepared {
        /** Copied originals, in selection order. The caller claims them atomically, or calls [discard]. */
        class Ready(val photos: List<ExtraPhoto>, val files: List<File>, val trimmedBy: Int) : Prepared() {
            fun discard(delete: (File) -> Boolean) { files.forEach { delete(it) } }
        }
        class Refused(val reason: Reason) : Prepared()
    }
    enum class Reason { NO_CAPACITY, UNREADABLE, DUPLICATE_IN_SELECTION, ALREADY_IN_REPORT, OWNED_BY_OTHER_REPORT, EMPTY }

    /** How many of [selected] fit: the local limit counts the primary photo. */
    fun capacity(currentCount: Int): Int = (DraftPhotoSet.MAX_PHOTOS - currentCount).coerceAtLeast(0)

    /**
     * Copies and reads the first capacity() picks. Any failure, duplicate or ownership clash refuses the WHOLE
     * selection and deletes every copy made. A selection larger than the capacity is trimmed, never silently:
     * [Prepared.Ready.trimmedBy] reports how many were dropped so the UI can say so.
     */
    fun <T> prepare(
        picks: List<T>,
        currentHashes: Set<String>,
        ownedElsewhere: (String) -> Boolean,
        copy: (T) -> File,
        read: (File) -> Evidence,
        delete: (File) -> Boolean,
    ): Prepared {
        if (picks.isEmpty()) return Prepared.Refused(Reason.EMPTY)
        val room = capacity(currentHashes.size)
        if (room == 0) return Prepared.Refused(Reason.NO_CAPACITY)
        val taken = picks.take(room)
        val copied = mutableListOf<File>()
        fun refuse(reason: Reason): Prepared { copied.forEach { delete(it) }; return Prepared.Refused(reason) }
        val photos = mutableListOf<ExtraPhoto>()
        for (pick in taken) {
            val file = try { copy(pick) } catch (_: Exception) { return refuse(Reason.UNREADABLE) }
            copied += file
            val evidence = try { read(file) } catch (_: Exception) { return refuse(Reason.UNREADABLE) }
            val hash = evidence.originalSha256
            when {
                hash in currentHashes -> return refuse(Reason.ALREADY_IN_REPORT)
                photos.any { it.evidence.originalSha256 == hash } -> return refuse(Reason.DUPLICATE_IN_SELECTION)
                ownedElsewhere(hash) -> return refuse(Reason.OWNED_BY_OTHER_REPORT)
            }
            photos += try { ExtraPhoto(evidence, "originals/${file.name}") } catch (_: Exception) { return refuse(Reason.UNREADABLE) }
        }
        return Prepared.Ready(photos, copied, picks.size - taken.size)
    }
}
