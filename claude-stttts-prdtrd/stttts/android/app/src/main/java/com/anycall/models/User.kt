package com.anycall.models

import java.util.Date

/**
 * User model for Anycall Voice Service
 * Represents senior user accounts and their preferences
 */
data class User(
    val userId: String,
    val phoneNumber: String,
    val email: String? = null,
    val name: String,
    val dateOfBirth: Date? = null,
    val languagePreference: String = "ko-KR",
    val accessibilitySettings: AccessibilitySettings,
    val createdAt: Date,
    val lastActive: Date,
    val status: UserStatus = UserStatus.ACTIVE
)

/**
 * Accessibility settings for senior users
 * Configured for various accessibility needs
 */
data class AccessibilitySettings(
    val textSize: TextSize = TextSize.LARGE,
    val highContrast: Boolean = true,
    val voiceCommandsOnly: Boolean = false,
    val speechRate: Float = 1.0f,
    val volumeLevel: Float = 0.8f,
    val talkBackEnabled: Boolean = false,
    val hapticFeedback: Boolean = true,
    val simplifiedInterface: Boolean = true,
    val largeTouchTargets: Boolean = true,
    val autoScrollEnabled: Boolean = false
)

/**
 * Voice profile for AI voice customization
 */
data class VoiceProfile(
    val profileId: String,
    val userId: String,
    val voiceType: VoiceType,
    val voiceName: String,
    val voiceId: String, // External voice model ID (ElevenLabs)
    val speechRate: Float = 1.0f,
    val pitch: Float = 1.0f,
    val volume: Float = 1.0f,
    val emotionalTone: EmotionalTone = EmotionalTone.WARM,
    val isActive: Boolean = false,
    val customSettings: Map<String, Any> = emptyMap()
)

/**
 * Conversation session between user and AI
 */
data class ConversationSession(
    val sessionId: String,
    val userId: String,
    val voiceProfileId: String,
    val startedAt: Date,
    val endedAt: Date? = null,
    val durationSeconds: Int = 0,
    val topicSummary: String? = null,
    val emotionalState: EmotionalState = EmotionalState.NEUTRAL,
    val interactionCount: Int = 0,
    val qualityScore: Float? = null,
    val emergencyTriggered: Boolean = false,
    val transcriptSummary: String? = null,
    val contextData: Map<String, Any> = emptyMap()
)

/**
 * Emergency event for distress detection and response
 */
data class EmergencyEvent(
    val eventId: String,
    val sessionId: String,
    val userId: String,
    val detectedAt: Date,
    val triggerType: EmergencyTriggerType,
    val severityLevel: EmergencySeverityLevel,
    val actionTaken: EmergencyAction,
    val resolutionStatus: EmergencyResolutionStatus,
    val responseTimeSeconds: Int? = null,
    val notes: String? = null
)

/**
 * User feedback for quality improvement
 */
data class UserFeedback(
    val feedbackId: String,
    val sessionId: String,
    val userId: String,
    val rating: Int, // 1-5 overall rating
    val voiceQualityRating: Int, // 1-5
    val responseQualityRating: Int, // 1-5
    val easeOfUseRating: Int, // 1-5
    val comments: String,
    val category: FeedbackCategory,
    val createdAt: Date
)

// Enum definitions
enum class UserStatus {
    ACTIVE, SUSPENDED, DELETED
}

enum class TextSize {
    SMALL, MEDIUM, LARGE, EXTRA_LARGE
}

enum class VoiceType {
    FAMILY, CELEBRITY, STANDARD
}

enum class EmotionalTone {
    WARM, GENTLE, CHEERFUL, CALM
}

enum class EmotionalState {
    POSITIVE, NEUTRAL, CONCERNED, DISTRESSED
}

enum class EmergencyTriggerType {
    VOICE_DISTRESS, KEYWORD, MANUAL_REQUEST
}

enum class EmergencySeverityLevel {
    LOW, MEDIUM, HIGH, CRITICAL
}

enum class EmergencyAction {
    CALL_120, FAMILY_NOTIFICATION, EMERGENCY_SERVICES
}

enum class EmergencyResolutionStatus {
    RESOLVED, ESCALATED, MONITORING
}

enum class FeedbackCategory {
    PRAISE, COMPLAINT, SUGGESTION, BUG_REPORT
}