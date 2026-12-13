package com.kamufirsat.app.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.VerifiedUser
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.kamufirsat.app.ui.theme.KamuFirsatTokens
import com.kamufirsat.app.ui.theme.kamuColors

const val OFFICIAL_DISCLAIMER_TEXT =
    "Kamu Fırsat bağımsız bir bilgilendirme uygulamasıdır; hiçbir devlet kurumunu temsil etmez. " +
        "Tüm ilanlar kamuya açık resmî kaynaklardan doğrulanır."

@Composable
fun DisclaimerBanner(
    modifier: Modifier = Modifier,
    text: String = OFFICIAL_DISCLAIMER_TEXT,
) {
    val extendedColors = MaterialTheme.kamuColors
    Surface(
        modifier = modifier.fillMaxWidth(),
        color = extendedColors.surfaceSubtle,
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
        border = BorderStroke(KamuFirsatTokens.BorderHairline, extendedColors.hairline),
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.Top,
        ) {
            Icon(
                imageVector = Icons.Outlined.Info,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.primary,
                modifier = Modifier
                    .padding(top = 1.dp)
                    .size(16.dp),
            )
            Text(
                text = text.ifBlank { OFFICIAL_DISCLAIMER_TEXT },
                style = MaterialTheme.typography.bodySmall,
                color = extendedColors.textMuted,
            )
        }
    }
}

@Composable
fun DisclaimerCard(
    modifier: Modifier = Modifier,
    title: String = "Bağımsız Bilgilendirme Feragatnamesi",
    text: String = OFFICIAL_DISCLAIMER_TEXT,
    extraNotice: String? = null,
) {
    val extendedColors = MaterialTheme.kamuColors
    Card(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        colors = CardDefaults.cardColors(containerColor = extendedColors.surfaceSubtle),
        border = BorderStroke(KamuFirsatTokens.BorderHairline, extendedColors.hairline),
        elevation = CardDefaults.cardElevation(defaultElevation = 0.dp),
    ) {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Icon(
                    imageVector = Icons.Outlined.VerifiedUser,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(18.dp),
                )
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold,
                    color = MaterialTheme.colorScheme.onSurface,
                )
            }
            Text(
                text = text.ifBlank { OFFICIAL_DISCLAIMER_TEXT },
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            if (!extraNotice.isNullOrBlank()) {
                Text(
                    text = extraNotice,
                    style = MaterialTheme.typography.bodySmall,
                    color = extendedColors.textMuted,
                )
            }
        }
    }
}
