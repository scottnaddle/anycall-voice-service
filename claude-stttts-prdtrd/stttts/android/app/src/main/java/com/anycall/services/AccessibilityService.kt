package com.anycall.services

import android.accessibilityservice.AccessibilityService
import android.content.Context
import android.content.Intent
import android.os.Build
import android.provider.Settings
import android.speech.tts.TextToSpeech
import android.view.accessibility.AccessibilityManager
import androidx.core.content.ContextCompat
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import timber.log.Timber
import java.util.*
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Accessibility service for senior users
 * Manages TalkBack, high contrast, and other accessibility features
 */
@Singleton
class AccessibilityService @Inject constructor(
    @ApplicationContext private val context: Context
) {
    private val accessibilityManager: AccessibilityManager by lazy {
        ContextCompat.getSystemService(context, AccessibilityManager::class.java)!!
    }

    private val _accessibilityState = MutableStateFlow<AccessibilityState>(AccessibilityState.Unknown)
    val accessibilityState: StateFlow<AccessibilityState> = _accessibilityState.asStateFlow()

    private val _textToSpeechReady = MutableStateFlow(false)
    val textToSpeechReady: StateFlow<Boolean> = _textToSpeechReady.asStateFlow()

    private var textToSpeech: TextToSpeech? = null
    private val speakQueue: Queue<String> = LinkedList()

    init {
        initializeAccessibilityServices()
    }

    private fun initializeAccessibilityServices() {
        // Check TalkBack status
        checkTalkBackStatus()

        // Initialize Text-to-Speech for accessibility announcements
        initializeTextToSpeech()

        // Check other accessibility features
        checkOtherAccessibilityFeatures()
    }

    private fun checkTalkBackStatus() {
        val isTalkBackEnabled = accessibilityManager.isEnabled &&
            accessibilityManager.getEnabledAccessibilityList(null)
                .any { it.resolveInfo.serviceInfo.packageName == "com.google.android.marvin.talkback" }

        _accessibilityState.value = if (isTalkBackEnabled) {
            AccessibilityState.TalkBackEnabled
        } else {
            AccessibilityState.TalkBackDisabled
        }

        Timber.d("TalkBack status: $isTalkBackEnabled")
    }

    private fun initializeTextToSpeech() {
        textToSpeech = TextToSpeech(context) { status ->
            if (status == TextToSpeech.SUCCESS) {
                _textToSpeechReady.value = true
                Timber.d("Text-to-speech initialized successfully")

                // Process any queued speech
                processSpeakQueue()
            } else {
                _textToSpeechReady.value = false
                Timber.e("Failed to initialize text-to-speech")
            }
        }

        // Set Korean language for TTS
        textToSpeech?.language = Locale.KOREAN
    }

    private fun processSpeakQueue() {
        while (speakQueue.isNotEmpty()) {
            val text = speakQueue.poll()
            text?.let { speak(it, false) }
        }
    }

    private fun checkOtherAccessibilityFeatures() {
        // Check high contrast mode
        val highContrastMode = Settings.System.getInt(
            context.contentResolver,
            Settings.System.HIGH_CONTRAST_MODE,
            0
        ) == 1

        // Check font scale
        val fontScale = Settings.System.getFloat(
            context.contentResolver,
            Settings.System.FONT_SCALE,
            1.0f
        )

        Timber.d("Accessibility features - High Contrast: $highContrastMode, Font Scale: $fontScale")
    }

    fun speak(text: String, queue: Boolean = true) {
        if (!_textToSpeechReady.value) {
            if (queue) {
                speakQueue.offer(text)
            }
            return
        }

        textToSpeech?.let { tts ->
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
                tts.speak(text, TextToSpeech.QUEUE_ADD, null, null)
            } else {
                tts.speak(text, TextToSpeech.QUEUE_ADD, null)
            }
        }
    }

    fun stopSpeaking() {
        textToSpeech?.stop()
        speakQueue.clear()
    }

    fun openAccessibilitySettings(): Boolean {
        return try {
            val intent = Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)
            intent.flags = Intent.FLAG_ACTIVITY_NEW_TASK
            context.startActivity(intent)
            true
        } catch (e: Exception) {
            Timber.e(e, "Failed to open accessibility settings")
            false
        }
    }

    fun openTalkBackSettings(): Boolean {
        return try {
            val intent = Intent().apply {
                action = "com.google.android.marvin.talkback.TALKBACK_SETTINGS"
                addCategory(Intent.CATEGORY_DEFAULT)
            }

            if (intent.resolveActivity(context.packageManager) != null) {
                intent.flags = Intent.FLAG_ACTIVITY_NEW_TASK
                context.startActivity(intent)
                true
            } else {
                // Fallback to general accessibility settings
                openAccessibilitySettings()
            }
        } catch (e: Exception) {
            Timber.e(e, "Failed to open TalkBack settings")
            false
        }
    }

    fun isAccessibilityServiceEnabled(serviceClass: Class<out AccessibilityService>): Boolean {
        val expectedComponentName = "${context.packageName}/${serviceClass.name}"

        val enabledServices = Settings.Secure.getString(
            context.contentResolver,
            Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES
        ) ?: return false

        return enabledServices.split(":").any { it.equals(expectedComponentName, ignoreCase = true) }
    }

    fun getAccessibilityRecommendations(): List<AccessibilityRecommendation> {
        val recommendations = mutableListOf<AccessibilityRecommendation>()

        // Check TalkBack
        if (!isTalkBackEnabled()) {
            recommendations.add(
                AccessibilityRecommendation(
                    type = AccessibilityRecommendationType.TALKBACK,
                    title = "TalkBack 활성화",
                    description = "화면 내용을 읽어주는 TalkBack 기능을 활성화하여 시각 장애가 있는 사용자들이 앱을 더 쉽게 사용할 수 있습니다.",
                    priority = RecommendationPriority.HIGH,
                    action = {
                        openTalkBackSettings()
                    }
                )
            )
        }

        // Check text-to-speech
        if (!_textToSpeechReady.value) {
            recommendations.add(
                AccessibilityRecommendation(
                    type = AccessibilityRecommendationType.TEXT_TO_SPEECH,
                    title = "텍스트 음성 변환",
                    description = "텍스트 음성 변환 기능이 필요합니다. 기기 설정에서 TTS를 설치하고 활성화해주세요.",
                    priority = RecommendationPriority.HIGH,
                    action = {
                        openTextToSpeechSettings()
                    }
                )
            )
        }

        // Check font size
        val fontScale = Settings.System.getFloat(
            context.contentResolver,
            Settings.System.FONT_SCALE,
            1.0f
        )

        if (fontScale < 1.2f) {
            recommendations.add(
                AccessibilityRecommendation(
                    type = AccessibilityRecommendationType.FONT_SIZE,
                    title = "글자 크기 증가",
                    description = "고령 사용자를 위해 글자 크기를 키우는 것이 좋습니다.",
                    priority = RecommendationPriority.MEDIUM,
                    action = {
                        openDisplaySettings()
                    }
                )
            )
        }

        return recommendations
    }

    private fun isTalkBackEnabled(): Boolean {
        return accessibilityManager.isEnabled &&
            accessibilityManager.getEnabledAccessibilityList(null)
                .any { it.resolveInfo.serviceInfo.packageName == "com.google.android.marvin.talkback" }
    }

    private fun openTextToSpeechSettings(): Boolean {
        return try {
            val intent = Intent().apply {
                action = "com.android.settings.TTS_SETTINGS"
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            context.startActivity(intent)
            true
        } catch (e: Exception) {
            Timber.e(e, "Failed to open TTS settings")
            false
        }
    }

    private fun openDisplaySettings(): Boolean {
        return try {
            val intent = Intent(Settings.ACTION_DISPLAY_SETTINGS)
            intent.flags = Intent.FLAG_ACTIVITY_NEW_TASK
            context.startActivity(intent)
            true
        } catch (e: Exception) {
            Timber.e(e, "Failed to open display settings")
            false
        }
    }

    fun cleanup() {
        textToSpeech?.shutdown()
        textToSpeech = null
        speakQueue.clear()
    }
}

sealed class AccessibilityState {
    object Unknown : AccessibilityState()
    object TalkBackEnabled : AccessibilityState()
    object TalkBackDisabled : AccessibilityState()
}

data class AccessibilityRecommendation(
    val type: AccessibilityRecommendationType,
    val title: String,
    val description: String,
    val priority: RecommendationPriority,
    val action: () -> Boolean
)

enum class AccessibilityRecommendationType {
    TALKBACK, TEXT_TO_SPEECH, FONT_SIZE, HIGH_CONTRAST, VOLUME
}

enum class RecommendationPriority {
    LOW, MEDIUM, HIGH, CRITICAL
}