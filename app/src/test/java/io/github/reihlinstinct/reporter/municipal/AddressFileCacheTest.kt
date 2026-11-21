package io.github.reihlinstinct.reporter.municipal

import org.junit.Assert.*
import org.junit.Test
import java.io.File
import java.nio.file.Files

class AddressFileCacheTest {
    private fun withCache(action: (AddressFileCache, File) -> Unit) {
        val root = Files.createTempDirectory("address-cache-test").toFile()
        try { action(AddressFileCache(root), root) } finally { root.deleteRecursively() }
    }
    private fun fixture() = File("src/main/assets/addresses.json")

    @Test fun emptyCacheDoesNotPretendOfflineSupport() = withCache { cache, _ ->
        assertFalse(cache.available())
        assertThrows(IllegalStateException::class.java) { cache.verifiedFile() }
    }
    @Test fun exactFileCanBeReadOfflineThenRemoved() = withCache { cache, _ ->
        fixture().inputStream().use { cache.store(it) }
        assertTrue(cache.available())
        assertEquals(fixture().length(), cache.verifiedFile().length())
        cache.clear()
        assertFalse(cache.available())
    }
    @Test fun badImportNeverReplacesGoodCacheOrLeavesPartialFile() = withCache { cache, root ->
        fixture().inputStream().use { cache.store(it) }
        assertThrows(AddressLookupMismatchException::class.java) { cache.store("wrong dataset".byteInputStream()) }
        assertTrue(cache.available())
        assertEquals(listOf("addresses-v1.json"), root.listFiles()!!.map { it.name })
    }
    @Test fun interruptedReadKeepsPreviousGoodCache() = withCache { cache, root ->
        fixture().inputStream().use { cache.store(it) }
        val broken = object : java.io.InputStream() { override fun read(): Int = throw java.io.IOException("synthetic") }
        assertThrows(java.io.IOException::class.java) { cache.store(broken) }
        assertTrue(cache.available())
        assertEquals(1, root.listFiles()!!.size)
    }
    @Test fun oversizedInputIsBoundedAndNeverCached() = withCache { cache, root ->
        val input = object : java.io.InputStream() { override fun read() = 65 }
        assertThrows(IllegalArgumentException::class.java) { cache.store(input) }
        assertFalse(cache.available())
        assertTrue(root.listFiles()!!.isEmpty())
    }
    @Test fun snapshotOpensOnceAndVerifiesTheReturnedBytesNotAReopenedFile() {
        val root = Files.createTempDirectory("snapshot-open-test").toFile()
        try {
            fixture().copyTo(File(root, "addresses-v1.json"))
            var opens = 0
            val original = fixture().readBytes()
            val cache = AddressFileCache(root, openSnapshot = { file ->
                opens++
                // Replace disk contents after the opener has acquired its bytes.
                val captured = file.readBytes()
                file.writeText("replacement at open boundary")
                captured.inputStream()
            })
            assertArrayEquals(original, cache.verifiedBytes())
            assertEquals(1, opens)
            assertThrows(AddressLookupMismatchException::class.java) { cache.verifiedBytes() }
            assertEquals(2, opens)
        } finally { root.deleteRecursively() }
    }
    @Test fun verifiedSnapshotSurvivesFileReplacementAndTamperingRefuses() = withCache { cache, _ ->
        fixture().inputStream().use { cache.store(it) }
        val bytes = cache.verifiedBytes()
        cache.verifiedFile().writeText("replaced after snapshot")
        assertArrayEquals(fixture().readBytes(), bytes)
        assertThrows(AddressLookupMismatchException::class.java) { cache.verifiedBytes() }
    }
    @Test fun snapshotReaderIsBoundedWithoutTrustingALengthPrecheck() = withCache { cache, _ ->
        val snapshot = AddressFileCache::class.java.getDeclaredMethod("snapshot", java.io.InputStream::class.java)
        snapshot.isAccessible = true
        var consumed = 0L
        val growing = object : java.io.InputStream() {
            override fun read(): Int { consumed++; return 65 }
            override fun read(bytes: ByteArray): Int {
                bytes.fill(65); consumed += bytes.size; return bytes.size
            }
        }
        val error = assertThrows(java.lang.reflect.InvocationTargetException::class.java) {
            snapshot.invoke(cache, growing)
        }
        assertTrue(error.cause is IllegalArgumentException)
        assertTrue(consumed <= AddressFileCache.MAX_BYTES + 8192)
    }
    @Test fun verificationItselfIsBoundedEvenForGrowingStream() = withCache { cache, _ ->
        // Exercise the digest loop independently of a racy file-length precheck.
        val verify = AddressFileCache::class.java.getDeclaredMethod("verify", java.io.InputStream::class.java)
        verify.isAccessible = true
        var consumed = 0L
        val growing = object : java.io.InputStream() {
            override fun read(): Int { consumed++; return 65 }
            override fun read(bytes: ByteArray): Int {
                bytes.fill(65); consumed += bytes.size; return bytes.size
            }
        }
        val error = assertThrows(java.lang.reflect.InvocationTargetException::class.java) {
            verify.invoke(cache, growing)
        }
        assertTrue(error.cause is IllegalArgumentException)
        assertTrue(consumed <= AddressFileCache.MAX_BYTES + 8192)
    }
    @Test fun tamperedPersistedFileIsNotAnOfflineHit() = withCache { cache, _ ->
        fixture().inputStream().use { cache.store(it) }
        cache.verifiedFile().appendText("tampered")
        assertFalse(cache.available())
    }
}
