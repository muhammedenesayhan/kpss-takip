package com.kamufirsat.app.core.security

import kotlinx.coroutines.channels.BufferOverflow
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.asSharedFlow

/**
 * Yenileme (refresh) başarısız olduğunda veya hesap silindiğinde UI katmanına
 * oturumun sona erdiğini bildiren olay akışı.
 */
sealed interface SessionEvent {
    data class SessionExpired(val reason: String) : SessionEvent
}

class SessionEventBus {
    private val _events = MutableSharedFlow<SessionEvent>(
        replay = 0,
        extraBufferCapacity = 4,
        onBufferOverflow = BufferOverflow.DROP_OLDEST,
    )
    val events: SharedFlow<SessionEvent> = _events.asSharedFlow()

    fun emitSessionExpired(reason: String) {
        _events.tryEmit(SessionEvent.SessionExpired(reason))
    }
}
