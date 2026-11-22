package io.github.reihlinstinct.reporter.ledger

import android.content.Context
import android.database.sqlite.SQLiteDatabase
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.*
import org.junit.After
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

/** Synthetic rows only. Real Room/SQLite: atomic cross-report photo ownership and the v1 upgrade. */
@RunWith(AndroidJUnit4::class)
class PhotoClaimLedgerTest {
    private lateinit var db: ReportDatabase
    private val dao get() = db.reports()
    private fun h(c: Char) = c.toString().repeat(64)
    private fun report(id: String, c: Char) = ReportRecord(id, h(c), "originals/$id.jpg", 0, "{}", null)
    private fun claim(id: String, c: Char, pos: Int = 1) = PhotoClaim(h(c), id, "photo-$c", "originals/$c.jpg", pos)

    @Before fun open() {
        db = Room.inMemoryDatabaseBuilder(ApplicationProvider.getApplicationContext<Context>(), ReportDatabase::class.java).build()
    }
    @After fun close() { db.close() }

    @Test fun selectionIsClaimedAtomicallyWithTheDraft(): Unit = runBlocking {
        dao.reserveChecked(report("r1", 'a'))
        dao.addPhotos("r1", 0, listOf(claim("r1", 'b'), claim("r1", 'c', 2)), "{\"v\":1}", null)
        assertEquals(listOf(h('b'), h('c')), dao.claimsFor("r1").map { it.originalSha256 })
        assertEquals(1L, dao.find("r1")!!.revision)
    }
    @Test fun duplicateAnywhereRollsBackTheWholeSelection(): Unit = runBlocking {
        dao.reserveChecked(report("r1", 'a')); dao.reserveChecked(report("r2", 'd'))
        dao.addPhotos("r2", 0, listOf(claim("r2", 'e')), "{}", null)
        for (dup in listOf('a', 'd', 'e')) {
            val before = dao.find("r1")!!
            assertThrows(Exception::class.java) { runBlocking { dao.addPhotos("r1", 0, listOf(claim("r1", 'f'), claim("r1", dup, 2)), "{\"x\":1}", null) } }
            assertEquals(before, dao.find("r1")); assertTrue(dao.claimsFor("r1").isEmpty())
        }
    }
    @Test fun staleRevisionRollsBackClaims(): Unit = runBlocking {
        dao.reserveChecked(report("r1", 'a'))
        assertThrows(Exception::class.java) { runBlocking { dao.addPhotos("r1", 5, listOf(claim("r1", 'b')), "{}", null) } }
        assertTrue(dao.claimsFor("r1").isEmpty())
    }
    @Test fun newReportCannotTakeASecondaryPhoto(): Unit = runBlocking {
        dao.reserveChecked(report("r1", 'a')); dao.addPhotos("r1", 0, listOf(claim("r1", 'b')), "{}", null)
        assertThrows(Exception::class.java) { runBlocking { dao.reserveChecked(report("r2", 'b')) } }
        assertNull(dao.find("r2"))
    }
    @Test fun racingImportsOfTheSamePhotoLeaveExactlyOneOwner(): Unit = runBlocking {
        dao.reserveChecked(report("r1", 'a')); dao.reserveChecked(report("r2", 'd'))
        val results = listOf("r1", "r2").map { id ->
            async(Dispatchers.IO) { runCatching { dao.addPhotos(id, 0, listOf(claim(id, 'z')), "{}", null) }.isSuccess }
        }.awaitAll()
        assertEquals(1, results.count { it })
        assertEquals(1, dao.allClaims().size)
    }
    @Test fun localLimitOfFivePhotosIncludingPrimaryHoldsAcrossRacingImports(): Unit = runBlocking {
        dao.reserveChecked(report("r1", 'a'))
        val letters = "bcdef1"
        val results = letters.mapIndexed { i, c ->
            async(Dispatchers.IO) { runCatching { dao.addPhotos("r1", 0, listOf(claim("r1", c, i + 1)), "{}", null) }.isSuccess }
        }.awaitAll()
        assertEquals(1, results.count { it }) // revision check lets exactly one writer win
        dao.addPhotos("r1", 1, listOf(claim("r1", 'h'), claim("r1", 'i', 2), claim("r1", 'j', 3)), "{}", null)
        assertEquals(4, 1 + dao.claimsFor("r1").size)
        assertThrows(Exception::class.java) { runBlocking { dao.addPhotos("r1", 2, listOf(claim("r1", 'k'), claim("r1", 'l', 2)), "{}", null) } }
        assertEquals(4, 1 + dao.claimsFor("r1").size)
    }
    @Test fun removeReleasesOwnershipAndAllowsReuse(): Unit = runBlocking {
        dao.reserveChecked(report("r1", 'a')); dao.addPhotos("r1", 0, listOf(claim("r1", 'b')), "{}", null)
        dao.removePhoto("r1", 1, h('b'), "{}", null)
        assertTrue(dao.claimsFor("r1").isEmpty())
        dao.addPhotos("r1", 2, listOf(claim("r1", 'b')), "{}", null)
        assertThrows(Exception::class.java) { runBlocking { dao.removePhoto("r2", 0, h('b'), "{}", null) } }
    }
    @Test fun version1DatabaseUpgradesAndKeepsLegacyRows() {
        val context = ApplicationProvider.getApplicationContext<Context>()
        context.deleteDatabase("claims-upgrade.db")
        val raw = SQLiteDatabase.openOrCreateDatabase(context.getDatabasePath("claims-upgrade.db"), null)
        raw.execSQL("CREATE TABLE IF NOT EXISTS `reports` (`stableId` TEXT NOT NULL, `originalSha256` TEXT NOT NULL, `originalRelativePath` TEXT NOT NULL, `revision` INTEGER NOT NULL, `draftJson` TEXT NOT NULL, `reviewedDigest` TEXT, PRIMARY KEY(`stableId`))")
        raw.execSQL("CREATE UNIQUE INDEX IF NOT EXISTS `index_reports_originalSha256` ON `reports` (`originalSha256`)")
        raw.execSQL("CREATE TABLE IF NOT EXISTS room_master_table (id INTEGER PRIMARY KEY,identity_hash TEXT)")
        raw.execSQL("INSERT OR REPLACE INTO room_master_table (id,identity_hash) VALUES(42, '54340c9bf76fd96e24f7fd16eee41624')")
        raw.execSQL("INSERT INTO reports VALUES('legacy','${h('a')}','originals/legacy.jpg',3,'{}',NULL)")
        raw.version = 1; raw.close()
        val upgraded = ReportDatabase.open(context, "claims-upgrade.db")
        try {
            runBlocking {
                assertEquals(3L, upgraded.reports().find("legacy")!!.revision)
                upgraded.reports().addPhotos("legacy", 3, listOf(claim("legacy", 'b')), "{}", null)
                assertThrows(Exception::class.java) { runBlocking { upgraded.reports().addPhotos("legacy", 4, listOf(claim("legacy", 'a')), "{}", null) } }
            }
        } finally { upgraded.close(); context.deleteDatabase("claims-upgrade.db") }
    }
}
