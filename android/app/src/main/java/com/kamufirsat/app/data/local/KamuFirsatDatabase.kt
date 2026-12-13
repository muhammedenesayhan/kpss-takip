package com.kamufirsat.app.data.local

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase
import com.kamufirsat.app.data.local.dao.BookmarkDao
import com.kamufirsat.app.data.local.dao.ListingDao
import com.kamufirsat.app.data.local.dao.NotificationDao
import com.kamufirsat.app.data.local.dao.PreferenceDao
import com.kamufirsat.app.data.local.dao.SyncMetadataDao
import com.kamufirsat.app.data.local.entity.BookmarkEntity
import com.kamufirsat.app.data.local.entity.ListingEntity
import com.kamufirsat.app.data.local.entity.NotificationEntity
import com.kamufirsat.app.data.local.entity.PreferenceEntity
import com.kamufirsat.app.data.local.entity.SyncMetadataEntity

@Database(
    entities = [
        ListingEntity::class,
        BookmarkEntity::class,
        PreferenceEntity::class,
        NotificationEntity::class,
        SyncMetadataEntity::class,
    ],
    version = 1,
    exportSchema = true,
)
abstract class KamuFirsatDatabase : RoomDatabase() {
    abstract fun listingDao(): ListingDao
    abstract fun bookmarkDao(): BookmarkDao
    abstract fun preferenceDao(): PreferenceDao
    abstract fun notificationDao(): NotificationDao
    abstract fun syncMetadataDao(): SyncMetadataDao

    companion object {
        const val DATABASE_NAME = "kamu_firsat_offline.db"

        fun build(context: Context): KamuFirsatDatabase =
            Room.databaseBuilder(
                context.applicationContext,
                KamuFirsatDatabase::class.java,
                DATABASE_NAME,
            ).build()
    }
}
