package com.kamufirsat.app.ui.auth

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.RadioButtonUnchecked
import androidx.compose.material.icons.outlined.Visibility
import androidx.compose.material.icons.outlined.VisibilityOff
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.kamufirsat.app.core.util.TurkeyProvinces
import com.kamufirsat.app.ui.components.DisclaimerBanner

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun AuthScreen(
    viewModel: AuthViewModel,
    onBack: () -> Unit,
    onAuthenticated: () -> Unit,
    onShowSnackbar: (String) -> Unit,
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    var passwordVisible by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        viewModel.events.collect { event ->
            when (event) {
                is AuthUiEvent.Authenticated -> onAuthenticated()
                is AuthUiEvent.ShowMessage -> onShowSnackbar(event.message)
            }
        }
    }

    val topTitle = when (state.mode) {
        AuthMode.LOGIN -> "Giriş Yap"
        AuthMode.REGISTER -> "Hesap Oluştur"
        AuthMode.FORGOT_PASSWORD -> "Şifre Sıfırlama"
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(topTitle) },
                navigationIcon = {
                    IconButton(
                        onClick = {
                            if (state.mode == AuthMode.FORGOT_PASSWORD) {
                                viewModel.setMode(AuthMode.LOGIN)
                            } else {
                                onBack()
                            }
                        },
                    ) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Outlined.ArrowBack,
                            contentDescription = "Geri",
                        )
                    }
                },
            )
        },
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            if (state.mode != AuthMode.FORGOT_PASSWORD) {
                SingleChoiceSegmentedButtonRow(modifier = Modifier.fillMaxWidth()) {
                    SegmentedButton(
                        selected = state.mode == AuthMode.LOGIN,
                        onClick = { viewModel.setMode(AuthMode.LOGIN) },
                        shape = SegmentedButtonDefaults.itemShape(index = 0, count = 2),
                    ) {
                        Text("Giriş Yap")
                    }
                    SegmentedButton(
                        selected = state.mode == AuthMode.REGISTER,
                        onClick = { viewModel.setMode(AuthMode.REGISTER) },
                        shape = SegmentedButtonDefaults.itemShape(index = 1, count = 2),
                    ) {
                        Text("Kayıt Ol")
                    }
                }
            }

            if (!state.infoMessage.isNullOrBlank()) {
                Card(
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.secondaryContainer,
                    ),
                ) {
                    Text(
                        text = state.infoMessage.orEmpty(),
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSecondaryContainer,
                        modifier = Modifier.padding(12.dp),
                    )
                }
            }

            if (!state.errorMessage.isNullOrBlank()) {
                Card(
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.errorContainer,
                    ),
                ) {
                    Text(
                        text = state.errorMessage.orEmpty(),
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onErrorContainer,
                        modifier = Modifier.padding(12.dp),
                    )
                }
            }

            if (state.mode == AuthMode.FORGOT_PASSWORD) {
                ForgotPasswordSection(
                    state = state,
                    passwordVisible = passwordVisible,
                    onTogglePasswordVisible = { passwordVisible = !passwordVisible },
                    onEmailChanged = viewModel::onEmailChanged,
                    onTokenChanged = viewModel::onResetTokenChanged,
                    onPasswordChanged = viewModel::onPasswordChanged,
                    onSwitchStep = viewModel::setResetStep,
                    onSubmit = viewModel::submit,
                    onBackToLogin = { viewModel.setMode(AuthMode.LOGIN) },
                )
            } else {
                if (state.mode == AuthMode.REGISTER) {
                    OutlinedTextField(
                        value = state.fullName,
                        onValueChange = viewModel::onFullNameChanged,
                        label = { Text("Ad Soyad") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                    )
                }

                OutlinedTextField(
                    value = state.email,
                    onValueChange = viewModel::onEmailChanged,
                    label = { Text("E-posta Adresi") },
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )

                OutlinedTextField(
                    value = state.password,
                    onValueChange = viewModel::onPasswordChanged,
                    label = { Text("Parola") },
                    visualTransformation = if (passwordVisible) VisualTransformation.None else PasswordVisualTransformation(),
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                    trailingIcon = {
                        IconButton(onClick = { passwordVisible = !passwordVisible }) {
                            Icon(
                                imageVector = if (passwordVisible) Icons.Outlined.VisibilityOff else Icons.Outlined.Visibility,
                                contentDescription = if (passwordVisible) "Parolayı gizle" else "Parolayı göster",
                            )
                        }
                    },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )

                if (state.mode == AuthMode.REGISTER) {
                    PasswordRulesCard(state)

                    Text("KPSS Bilgileri (İsteğe Bağlı)", style = MaterialTheme.typography.titleSmall)
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        TurkeyProvinces.KPSS_TYPES.forEach { code ->
                            FilterChip(
                                selected = state.kpssScoreType == code,
                                onClick = { viewModel.onKpssTypeChanged(if (state.kpssScoreType == code) null else code) },
                                label = { Text(if (code == "NONE") "KPSS Şartsız" else code) },
                            )
                        }
                    }

                    OutlinedTextField(
                        value = state.kpssScoreInput,
                        onValueChange = viewModel::onKpssScoreChanged,
                        label = { Text("KPSS Puanınız (Opsiyonel)") },
                        placeholder = { Text("Örn: 76.5") },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                    )

                    Text(
                        text = "Tercih Edilen İl (${state.preferredCity ?: "Seçilmedi"})",
                        style = MaterialTheme.typography.titleSmall,
                    )
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        item {
                            FilterChip(
                                selected = state.preferredCity == null,
                                onClick = { viewModel.onPreferredCityChanged(null) },
                                label = { Text("Tümü") },
                            )
                        }
                        items(TurkeyProvinces.ALL_81) { city ->
                            FilterChip(
                                selected = state.preferredCity == city,
                                onClick = {
                                    viewModel.onPreferredCityChanged(if (state.preferredCity == city) null else city)
                                },
                                label = { Text(city) },
                            )
                        }
                    }
                }

                Button(
                    onClick = viewModel::submit,
                    enabled = !state.isSubmitting,
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(48.dp),
                ) {
                    if (state.isSubmitting) {
                        CircularProgressIndicator(
                            modifier = Modifier.size(20.dp),
                            strokeWidth = 2.dp,
                            color = MaterialTheme.colorScheme.onPrimary,
                        )
                    } else {
                        Text(if (state.mode == AuthMode.LOGIN) "Giriş Yap" else "Hesap Oluştur")
                    }
                }

                if (state.mode == AuthMode.LOGIN) {
                    TextButton(
                        onClick = viewModel::openForgotPassword,
                        modifier = Modifier.align(Alignment.End),
                    ) {
                        Text("Şifremi Unuttum")
                    }
                }
            }

            Spacer(modifier = Modifier.height(6.dp))
            DisclaimerBanner()
        }
    }
}

@Composable
private fun ForgotPasswordSection(
    state: AuthUiState,
    passwordVisible: Boolean,
    onTogglePasswordVisible: () -> Unit,
    onEmailChanged: (String) -> Unit,
    onTokenChanged: (String) -> Unit,
    onPasswordChanged: (String) -> Unit,
    onSwitchStep: (PasswordResetStep) -> Unit,
    onSubmit: () -> Unit,
    onBackToLogin: () -> Unit,
) {
    if (state.resetStep == PasswordResetStep.REQUEST_EMAIL) {
        Text(
            text = "Kayıtlı e-posta adresinizi girin. Hesabınız mevcutsa tek kullanımlık şifre sıfırlama kodu gönderilecektir.",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        OutlinedTextField(
            value = state.email,
            onValueChange = onEmailChanged,
            label = { Text("E-posta Adresi") },
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        Button(
            onClick = onSubmit,
            enabled = !state.isSubmitting,
            modifier = Modifier
                .fillMaxWidth()
                .height(48.dp),
        ) {
            if (state.isSubmitting) {
                CircularProgressIndicator(
                    modifier = Modifier.size(20.dp),
                    strokeWidth = 2.dp,
                    color = MaterialTheme.colorScheme.onPrimary,
                )
            } else {
                Text("Sıfırlama Kodu İste")
            }
        }
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            TextButton(onClick = onBackToLogin) {
                Text("Giriş Ekranına Dön")
            }
            TextButton(onClick = { onSwitchStep(PasswordResetStep.CONFIRM_TOKEN) }) {
                Text("Kodum Zaten Var")
            }
        }
    } else {
        Text(
            text = "E-postanıza gelen tek kullanımlık sıfırlama kodunu ve yeni güçlü parolanızı girin.",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        OutlinedTextField(
            value = state.resetToken,
            onValueChange = onTokenChanged,
            label = { Text("Sıfırlama Kodu") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
            value = state.password,
            onValueChange = onPasswordChanged,
            label = { Text("Yeni Parola") },
            visualTransformation = if (passwordVisible) VisualTransformation.None else PasswordVisualTransformation(),
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
            trailingIcon = {
                IconButton(onClick = onTogglePasswordVisible) {
                    Icon(
                        imageVector = if (passwordVisible) Icons.Outlined.VisibilityOff else Icons.Outlined.Visibility,
                        contentDescription = if (passwordVisible) "Parolayı gizle" else "Parolayı göster",
                    )
                }
            },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        PasswordRulesCard(state)
        Button(
            onClick = onSubmit,
            enabled = !state.isSubmitting,
            modifier = Modifier
                .fillMaxWidth()
                .height(48.dp),
        ) {
            if (state.isSubmitting) {
                CircularProgressIndicator(
                    modifier = Modifier.size(20.dp),
                    strokeWidth = 2.dp,
                    color = MaterialTheme.colorScheme.onPrimary,
                )
            } else {
                Text("Parolayı Güncelle")
            }
        }
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            TextButton(onClick = { onSwitchStep(PasswordResetStep.REQUEST_EMAIL) }) {
                Text("Yeni Kod İste")
            }
            TextButton(onClick = onBackToLogin) {
                Text("Giriş Ekranına Dön")
            }
        }
    }
}

@Composable
private fun PasswordRulesCard(state: AuthUiState) {
    Card(
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.55f),
        ),
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            Text("Parola Güvenlik Kuralları", style = MaterialTheme.typography.labelLarge)
            PasswordRuleRow("En az 8 karakter (en fazla 128)", state.passwordValidation.hasMinLength && state.passwordValidation.withinMaxLength)
            PasswordRuleRow("En az bir büyük harf (A-Z)", state.passwordValidation.hasUppercase)
            PasswordRuleRow("En az bir küçük harf (a-z)", state.passwordValidation.hasLowercase)
            PasswordRuleRow("En az bir rakam (0-9)", state.passwordValidation.hasDigit)
        }
    }
}

@Composable
private fun PasswordRuleRow(label: String, satisfied: Boolean) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Icon(
            imageVector = if (satisfied) Icons.Outlined.CheckCircle else Icons.Outlined.RadioButtonUnchecked,
            contentDescription = null,
            tint = if (satisfied) MaterialTheme.colorScheme.secondary else MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.size(16.dp),
        )
        Text(
            text = label,
            style = MaterialTheme.typography.bodySmall,
            color = if (satisfied) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}
