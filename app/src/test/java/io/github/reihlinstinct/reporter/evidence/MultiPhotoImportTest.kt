package io.github.reihlinstinct.reporter.evidence

import io.github.reihlinstinct.reporter.core.Evidence
import io.github.reihlinstinct.reporter.evidence.MultiPhotoImport.Prepared
import io.github.reihlinstinct.reporter.evidence.MultiPhotoImport.Reason
import org.junit.Assert.*
import org.junit.Test
import java.io.File

/** Synthetic names and hashes only; no real image is read. */
class MultiPhotoImportTest {
    private val deleted = mutableListOf<String>()
    private fun hash(c: Char) = c.toString().repeat(64)
    private fun run(picks: List<Char>, current: Set<String> = setOf(hash('a')), owned: Set<String> = emptySet(),
                    failCopy: Char? = null, failRead: Char? = null): Prepared = MultiPhotoImport.prepare(
        picks, current, { it in owned.map { h -> h } },
        copy = { c -> if (c == failCopy) throw java.io.IOException("x") else File("originals/$c.jpg") },
        read = { f -> val c = f.name[0]; if (c == failRead) throw IllegalStateException("x") else Evidence("id-$c", hash(c), null, null, null) },
        delete = { deleted += it.name; true })
    private fun ready(p: Prepared) = p as Prepared.Ready
    private fun refused(p: Prepared) = (p as Prepared.Refused).reason

    @Test fun addsWholeSelectionInOrder() {
        val r = ready(run(listOf('b', 'c', 'd')))
        assertEquals(listOf("id-b", "id-c", "id-d"), r.photos.map { it.evidence.stableId })
        assertEquals(0, r.trimmedBy); assertTrue(deleted.isEmpty())
    }
    @Test fun trimsToCapacityAndReportsIt() {
        val r = ready(run(listOf('b', 'c', 'd', 'e', 'f', '1')))
        assertEquals(4, r.photos.size); assertEquals(2, r.trimmedBy)
    }
    @Test fun noCapacityRefusesWithoutCopying() {
        val cur = "abcde".map { hash(it) }.toSet()
        assertEquals(Reason.NO_CAPACITY, refused(run(listOf('f'), cur)))
        assertTrue(deleted.isEmpty())
    }
    @Test fun anyFailureDeletesEveryCopyAndRefusesAll() {
        assertEquals(Reason.UNREADABLE, refused(run(listOf('b', 'c', 'd'), failRead = 'd')))
        assertEquals(listOf("b.jpg", "c.jpg", "d.jpg"), deleted)
        deleted.clear()
        assertEquals(Reason.UNREADABLE, refused(run(listOf('b', 'c'), failCopy = 'c')))
        assertEquals(listOf("b.jpg"), deleted)
    }
    @Test fun duplicatesAndOwnershipRefuseTheWholeSelection() {
        assertEquals(Reason.DUPLICATE_IN_SELECTION, refused(run(listOf('b', 'b'))))
        assertEquals(Reason.ALREADY_IN_REPORT, refused(run(listOf('b', 'a'))))
        assertEquals(Reason.OWNED_BY_OTHER_REPORT, refused(run(listOf('b', 'c'), owned = setOf(hash('c')))))
        assertEquals(Reason.EMPTY, refused(run(emptyList())))
    }
    @Test fun discardRemovesEveryCopyOfAReadySelection() {
        val r = ready(run(listOf('b', 'c')))
        r.discard { deleted += it.name; true }
        assertEquals(listOf("b.jpg", "c.jpg"), deleted)
    }
    @Test fun capacityCountsThePrimary() {
        assertEquals(4, MultiPhotoImport.capacity(1)); assertEquals(0, MultiPhotoImport.capacity(5)); assertEquals(0, MultiPhotoImport.capacity(7))
    }
}
