package com.kamufirsat.app.core.diagnostics

/**
 * Uygulama içi kritik olmayan hata (non-fatal) ve iz (breadcrumb) bildirim arayüzü.
 *
 * KVKK VE GÜVENLİK KURALI:
 * - Bu arayüze ASLA kişisel veri (PII), erişim/yenileme anahtarı (JWT/token),
 *   parola veya ham e-posta adresi göndermeyin.
 * - Yalnızca anonim teknik etiketler, ekran/akış adları ve güvenli hata türleri kaydedilmelidir.
 */
interface AppCrashReporter {
    /**
     * Kritik olmayan teknik istisnayı kaydeder.
     *
     * @param tag Hatanın oluştuğu bileşeni tanımlayan kısa, PII içermeyen teknik etiket.
     * @param throwable Kaydedilecek teknik hata (mesajında token, parola veya e-posta olmamalıdır).
     */
    fun recordNonFatal(tag: String, throwable: Throwable)

    /**
     * Hata ayıklama akışı için kısa iz kaydı bırakır.
     *
     * @param message PII, token, parola veya ham e-posta içermeyen kısa olay özeti.
     */
    fun logBreadcrumb(message: String)
}

/**
 * Varsayılan güvenli no-op bildirimci.
 * Firebase veya üçüncü taraf SDK bağımlılığı olmadan tüm derleme ortamlarında güvenle çalışır.
 */
class NoOpCrashReporter : AppCrashReporter {
    override fun recordNonFatal(tag: String, throwable: Throwable) = Unit

    override fun logBreadcrumb(message: String) = Unit
}
