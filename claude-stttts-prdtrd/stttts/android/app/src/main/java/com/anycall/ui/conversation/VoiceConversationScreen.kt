package com.anycall.ui.conversation

import android.Manifest
import android.content.pm.PackageManager
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material.icons.filled.Stop
import androidx.compose.material.icons.filled.VolumeUp
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.app.ActivityCompat
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.anycall.network.ApiService
import com.anycall.ui.theme.AnycallTheme
import com.anycall.ui.theme.LargeButtonShape
import com.anycall.ui.theme.SeniorBlue
import com.anycall.ui.theme.SeniorGreen
import com.anycall.ui.theme.SeniorRed
import com.anycall.ui.theme.SeniorWhite
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import org.json.JSONObject
import java.util.*

/**
 * ViewModel for managing voice conversation state
 */
class VoiceConversationViewModel(
    private val apiService: ApiService
) : ViewModel() {

    private val _uiState = MutableStateFlow(VoiceConversationUiState())
    val uiState: StateFlow<VoiceConversationUiState> = _uiState.asStateFlow()

    private var currentSessionId: String = ""
    private val userId: String = "test_user_${UUID.randomUUID().toString().substring(0, 8)}"

    init {
        checkBackendHealth()
    }

    fun checkBackendHealth() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true)

            apiService.checkHealth().collect { result ->
                result.onSuccess { healthResponse ->
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        isBackendConnected = healthResponse.status == "healthy",
                        statusMessage = "백엔드 서비스 연결됨"
                    )
                }.onFailure { error ->
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        isBackendConnected = false,
                        statusMessage = "백엔드 연결 실패: ${error.message}"
                    )
                }
            }
        }
    }

    fun startListening() {
        _uiState.value = _uiState.value.copy(
            isListening = true,
            statusMessage = "음성을 녹음 중입니다..."
        )
    }

    fun stopListening() {
        _uiState.value = _uiState.value.copy(
            isListening = false,
            statusMessage = "음성 처리 중..."
        )

        // Simulate audio processing
        processAudio()
    }

    private fun processAudio() {
        viewModelScope.launch {
            // Mock audio data for testing
            val mockAudioData = ByteArray(16000) { 0 } // 1 second of silence

            _uiState.value = _uiState.value.copy(isProcessing = true)

            apiService.transcribeAudio(mockAudioData, currentSessionId.ifEmpty { null }).collect { result ->
                result.onSuccess { transcriptionResponse ->
                    if (transcriptionResponse.success && transcriptionResponse.transcription.isNotEmpty()) {
                        _uiState.value = _uiState.value.copy(
                            userMessage = transcriptionResponse.transcription,
                            statusMessage = "사용자 말씀: ${transcriptionResponse.transcription}"
                        )

                        // Generate AI response
                        generateAIResponse(transcriptionResponse.transcription)
                    } else {
                        _uiState.value = _uiState.value.copy(
                            isProcessing = false,
                            statusMessage = "음성 인식 실패"
                        )
                    }
                }.onFailure { error ->
                    _uiState.value = _uiState.value.copy(
                        isProcessing = false,
                        statusMessage = "음성 처리 실패: ${error.message}"
                    )
                }
            }
        }
    }

    private fun generateAIResponse(userMessage: String) {
        viewModelScope.launch {
            apiService.sendChatMessage(
                message = userMessage,
                sessionId = currentSessionId.ifEmpty {
                    UUID.randomUUID().toString().also { currentSessionId = it }
                },
                userId = userId
            ).collect { result ->
                result.onSuccess { chatResponse ->
                    if (chatResponse.success) {
                        _uiState.value = _uiState.value.copy(
                            aiResponse = chatResponse.response,
                            statusMessage = if (chatResponse.isEmergency) {
                                "⚠️ 응급 상황이 감지되었습니다!"
                            } else {
                                "AI 응답: ${chatResponse.response}"
                            },
                            isProcessing = false
                        )

                        // Synthesize speech
                        synthesizeSpeech(chatResponse.response)
                    } else {
                        _uiState.value = _uiState.value.copy(
                            isProcessing = false,
                            statusMessage = "AI 응답 생성 실패"
                        )
                    }
                }.onFailure { error ->
                    _uiState.value = _uiState.value.copy(
                        isProcessing = false,
                        statusMessage = "AI 응답 실패: ${error.message}"
                    )
                }
            }
        }
    }

    private fun synthesizeSpeech(text: String) {
        viewModelScope.launch {
            apiService.synthesizeSpeech(
                text = text,
                userId = userId,
                sessionId = currentSessionId
            ).collect { result ->
                result.onSuccess { synthesisResponse ->
                    _uiState.value = _uiState.value.copy(
                        audioUrl = synthesisResponse.audioUrl,
                        statusMessage = "음성 생성 완료 - 재생 준비"
                    )
                }.onFailure { error ->
                    _uiState.value = _uiState.value.copy(
                        statusMessage = "음성 생성 실패: ${error.message}"
                    )
                }
            }
        }
    }

    fun playAudio() {
        _uiState.value = _uiState.value.copy(
            isPlaying = true,
            statusMessage = "음성 재생 중..."
        )

        // Simulate audio playback
        viewModelScope.launch {
            kotlinx.coroutines.delay(3000) // Simulate 3 seconds of playback
            _uiState.value = _uiState.value.copy(
                isPlaying = false,
                statusMessage = "음성 재생 완료"
            )
        }
    }

    fun resetConversation() {
        currentSessionId = ""
        _uiState.value = VoiceConversationUiState(
            isBackendConnected = _uiState.value.isBackendConnected,
            statusMessage = "새로운 대화를 시작합니다"
        )
    }
}

/**
 * UI State for voice conversation
 */
data class VoiceConversationUiState(
    val isLoading: Boolean = false,
    val isBackendConnected: Boolean = false,
    val isListening: Boolean = false,
    val isProcessing: Boolean = false,
    val isPlaying: Boolean = false,
    val statusMessage: String = "시작하려면 마이크 버튼을 누르세요",
    val userMessage: String = "",
    val aiResponse: String = "",
    val audioUrl: String = ""
)

/**
 * Voice Conversation Screen Composable
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun VoiceConversationScreen(
    viewModel: VoiceConversationViewModel = viewModel()
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val context = LocalContext.current

    // Permission launcher
    val permissionLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestPermission()
    ) { isGranted ->
        if (isGranted) {
            viewModel.startListening()
        } else {
            // Handle permission denial
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(Color(0xFFF5F5F5))
            .padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(24.dp)
    ) {
        // Status Bar
        ConnectionStatusBar(
            isConnected = uiState.isBackendConnected,
            statusMessage = uiState.statusMessage
        )

        // Conversation Display
        ConversationDisplay(
            userMessage = uiState.userMessage,
            aiResponse = uiState.aiResponse,
            isLoading = uiState.isLoading || uiState.isProcessing
        )

        Spacer(modifier = Modifier.weight(1f))

        // Control Buttons
        Row(
            horizontalArrangement = Arrangement.spacedBy(16.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            // Reset Button
            OutlinedButton(
                onClick = { viewModel.resetConversation() },
                modifier = Modifier
                    .size(80.dp)
                    .shadow(4.dp, RoundedCornerShape(40.dp)),
                shape = RoundedCornerShape(40.dp),
                colors = ButtonDefaults.outlinedButtonColors(
                    contentColor = SeniorRed
                )
            ) {
                Text("초기화", fontSize = 12.sp)
            }

            // Main Mic Button
            MainMicButton(
                isListening = uiState.isListening,
                isProcessing = uiState.isProcessing,
                onClick = {
                    if (uiState.isListening) {
                        viewModel.stopListening()
                    } else {
                        if (ActivityCompat.checkSelfPermission(
                                context,
                                Manifest.permission.RECORD_AUDIO
                            ) == PackageManager.PERMISSION_GRANTED
                        ) {
                            viewModel.startListening()
                        } else {
                            permissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
                        }
                    }
                }
            )

            // Play Button
            PlayButton(
                isPlaying = uiState.isPlaying,
                hasAudio = uiState.audioUrl.isNotEmpty(),
                onClick = { viewModel.playAudio() }
            )
        }
    }
}

@Composable
fun ConnectionStatusBar(
    isConnected: Boolean,
    statusMessage: String
) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .shadow(4.dp, RoundedCornerShape(12.dp)),
        shape = RoundedCornerShape(12.dp),
        colors = CardDefaults.cardColors(
            containerColor = if (isConnected) SeniorGreen else SeniorRed
        )
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            horizontalArrangement = Arrangement.Center,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = statusMessage,
                color = SeniorWhite,
                fontSize = 16.sp,
                fontWeight = FontWeight.Medium
            )
        }
    }
}

@Composable
fun ConversationDisplay(
    userMessage: String,
    aiResponse: String,
    isLoading: Boolean
) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .weight(1f)
            .shadow(6.dp, RoundedCornerShape(16.dp)),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = SeniorWhite)
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            // User Message
            if (userMessage.isNotEmpty()) {
                MessageBubble(
                    message = userMessage,
                    isUser = true,
                    modifier = Modifier.fillMaxWidth()
                )
            }

            // Loading Indicator
            if (isLoading) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.Center
                ) {
                    CircularProgressIndicator(
                        modifier = Modifier.size(24.dp),
                        color = SeniorBlue
                    )
                    Spacer(modifier = Modifier.width(12.dp))
                    Text(
                        text = "처리 중...",
                        color = Color.Gray,
                        fontSize = 16.sp
                    )
                }
            }

            // AI Response
            if (aiResponse.isNotEmpty()) {
                MessageBubble(
                    message = aiResponse,
                    isUser = false,
                    modifier = Modifier.fillMaxWidth()
                )
            }
        }
    }
}

@Composable
fun MessageBubble(
    message: String,
    isUser: Boolean,
    modifier: Modifier = Modifier
) {
    Card(
        modifier = modifier,
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = if (isUser) SeniorBlue else Color(0xFFE8F4FD)
        )
    ) {
        Text(
            text = message,
            modifier = Modifier.padding(16.dp),
            color = if (isUser) SeniorWhite else Color.Black,
            fontSize = 18.sp,
            lineHeight = 26.sp
        )
    }
}

@Composable
fun MainMicButton(
    isListening: Boolean,
    isProcessing: Boolean,
    onClick: () -> Unit
) {
    Button(
        onClick = onClick,
        modifier = Modifier
            .size(120.dp)
            .shadow(
                elevation = 12.dp,
                shape = RoundedCornerShape(60.dp)
            ),
        shape = RoundedCornerShape(60.dp),
        colors = ButtonDefaults.buttonColors(
            containerColor = when {
                isListening -> SeniorRed
                isProcessing -> Color.Gray
                else -> SeniorBlue
            }
        ),
        enabled = !isProcessing
    ) {
        Icon(
            imageVector = if (isListening) Icons.Default.Stop else Icons.Default.Mic,
            contentDescription = if (isListening) "녹음 중지" else "녹음 시작",
            modifier = Modifier.size(48.dp),
            tint = SeniorWhite
        )
    }
}

@Composable
fun PlayButton(
    isPlaying: Boolean,
    hasAudio: Boolean,
    onClick: () -> Unit
) {
    Button(
        onClick = onClick,
        modifier = Modifier
            .size(80.dp)
            .shadow(
                elevation = 6.dp,
                shape = RoundedCornerShape(40.dp)
            ),
        shape = RoundedCornerShape(40.dp),
        colors = ButtonDefaults.buttonColors(
            containerColor = if (hasAudio) SeniorGreen else Color.Gray
        ),
        enabled = hasAudio && !isPlaying
    ) {
        Icon(
            imageVector = Icons.Default.VolumeUp,
            contentDescription = "음성 재생",
            modifier = Modifier.size(32.dp),
            tint = SeniorWhite
        )
    }
}