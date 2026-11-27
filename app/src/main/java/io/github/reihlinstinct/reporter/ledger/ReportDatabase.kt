package io.github.reihlinstinct.reporter.ledger

import android.content.Context
import androidx.room.*
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

@Entity(tableName = "reports", indices = [Index(value = ["originalSha256"], unique = true)])
data class ReportRecord(
    @PrimaryKey val stableId: String,
    val originalSha256: String,
    val originalRelativePath: String,
    val revision: Long,
    val draftJson: String,
    /** Digest of the saved draft while it was send-ready; null while incomplete. */
    val reviewedDigest: String?,
)

/**
 * Ownership of a SECONDARY photo. The primary photo of a report stays in [ReportRecord] (and its unique
 * hash index). The primary key makes a second claim of the same original hash fail in SQLite, and
 * [ReportDao.addPhotos] / [ReportDao.reserveChecked] check the other table in the same transaction, so one
 * original can belong to only one report even when two imports race.
 */
@Entity(tableName = "photo_claims", indices = [Index(value = ["stableId"])])
data class PhotoClaim(
    @PrimaryKey val originalSha256: String,
    val stableId: String,
    val photoId: String,
    val originalRelativePath: String,
    val position: Int,
)

@Dao
abstract class ReportDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    abstract suspend fun reserve(record: ReportRecord)
    @Query("SELECT * FROM reports WHERE stableId = :id")
    abstract suspend fun find(id: String): ReportRecord?
    @Query("SELECT * FROM reports WHERE originalSha256 = :hash")
    abstract suspend fun findPhoto(hash: String): ReportRecord?
    @Query("SELECT * FROM reports ORDER BY stableId")
    abstract suspend fun all(): List<ReportRecord>
    @Query("UPDATE reports SET revision = revision + 1, draftJson = :json, reviewedDigest = :digest WHERE stableId = :id AND revision = :expectedRevision")
    abstract suspend fun store(id: String, expectedRevision: Long, json: String, digest: String?): Int

    @Insert(onConflict = OnConflictStrategy.ABORT)
    abstract suspend fun claim(claim: PhotoClaim)
    @Query("SELECT * FROM photo_claims WHERE originalSha256 = :hash")
    abstract suspend fun findClaim(hash: String): PhotoClaim?
    @Query("SELECT * FROM photo_claims WHERE stableId = :id ORDER BY position, originalSha256")
    abstract suspend fun claimsFor(id: String): List<PhotoClaim>
    @Query("SELECT * FROM photo_claims ORDER BY stableId, position")
    abstract suspend fun allClaims(): List<PhotoClaim>
    @Query("DELETE FROM photo_claims WHERE stableId = :id AND originalSha256 = :hash")
    abstract suspend fun release(id: String, hash: String): Int

    /** A new report's primary photo may not already be a secondary photo of another report. */
    @Transaction
    open suspend fun reserveChecked(record: ReportRecord) {
        check(findClaim(record.originalSha256) == null) { "photo already belongs to another report" }
        reserve(record)
    }

    /**
     * Claims the whole selection and stores the draft in one SQLite transaction, or changes nothing: a
     * duplicate (primary or secondary, any report), a stale revision or any failure rolls everything back.
     */
    @Transaction
    open suspend fun addPhotos(id: String, expectedRevision: Long, added: List<PhotoClaim>, json: String, digest: String?) {
        require(added.isNotEmpty() && added.all { it.stableId == id })
        // Local limit, counted inside the transaction so racing imports cannot exceed it together.
        check(1 + claimsFor(id).size + added.size <= io.github.reihlinstinct.reporter.core.DraftPhotoSet.MAX_PHOTOS) { "photo limit reached" }
        for (photo in added) {
            check(findPhoto(photo.originalSha256) == null) { "photo already belongs to a report" }
            claim(photo)
        }
        check(store(id, expectedRevision, json, digest) == 1) { "draft changed, refusing to add photos" }
    }

    /** Releases one secondary photo and stores the draft in one transaction (all or nothing). */
    @Transaction
    open suspend fun removePhoto(id: String, expectedRevision: Long, hash: String, json: String, digest: String?) {
        check(release(id, hash) == 1) { "photo is not owned by this report" }
        check(store(id, expectedRevision, json, digest) == 1) { "draft changed, refusing to remove photo" }
    }
}

@Database(entities = [ReportRecord::class, PhotoClaim::class], version = 2, exportSchema = true)
abstract class ReportDatabase : RoomDatabase() {
    abstract fun reports(): ReportDao

    companion object {
        /** Version 1 -> 2 only adds the empty secondary-photo ownership table. Existing rows stay as they are. */
        val MIGRATION_1_2 = object : Migration(1, 2) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL("CREATE TABLE IF NOT EXISTS `photo_claims` (`originalSha256` TEXT NOT NULL, `stableId` TEXT NOT NULL, `photoId` TEXT NOT NULL, `originalRelativePath` TEXT NOT NULL, `position` INTEGER NOT NULL, PRIMARY KEY(`originalSha256`))")
                db.execSQL("CREATE INDEX IF NOT EXISTS `index_photo_claims_stableId` ON `photo_claims` (`stableId`)")
            }
        }
        fun open(context: Context, name: String = "report-ledger.db"): ReportDatabase =
            Room.databaseBuilder(context, ReportDatabase::class.java, name).addMigrations(MIGRATION_1_2).build()
    }
}
