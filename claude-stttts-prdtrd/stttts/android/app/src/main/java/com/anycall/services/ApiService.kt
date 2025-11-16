package com.anycall.services

import android.content.Context
import android.util.Log
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import okhttp3.*
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import retrofit2.http.*
import java.io.File
import java.util.concurrent.TimeUnit
import javax.inject.Inject
import javax.inject.Singleton

/**
 * API service for communicating with Anycall backend
 * Handles all network operations for voice processing
 */
@Singleton
class ApiService @Inject constructor(
    @ApplicationContext private val context: Context
) {
    private val retrofit: Retrofit
    private val api: AnycallApi

    private val _connectionState = MutableStateFlow<ConnectionState>(ConnectionState.Disconnected)
    val connectionState: StateFlow<ConnectionState> = _connectionState.asStateFlow()

    companion object {
        private const val BASE_URL = "https://api.anycall.ai/v1/"
        private const val CONNECT_TIMEOUT = 30L
        private const val READ_TIMEOUT = 60L
        private const val WRITE_TIMEOUT = 60L
        private const val TAG = "ApiService"
    }

    init {
        val okHttpClient = createOkHttpClient()
        retrofit = createRetrofit(okHttpClient)
        api = retrofit.create(AnycallApi::class.java)
    }

    private fun createOkHttpClient(): OkHttpClient {
        val logging = HttpLoggingInterceptor().apply {
            level = if (BuildConfig.DEBUG) {
                HttpLoggingInterceptor.Level.BODY
            } else {
                HttpLoggingInterceptor.Level.NONE
            }
        }

        return OkHttpClient.Builder()
            .addInterceptor(logging)
            .addInterceptor(AuthInterceptor())
            .addInterceptor(NetworkInterceptor())
            .connectTimeout(CONNECT_TIMEOUT, TimeUnit.SECONDS)
            .readTimeout(READ_TIMEOUT, TimeUnit.SECONDS)
            .writeTimeout(WRITE_TIMEOUT, TimeUnit.SECONDS)
            .retryOnConnectionFailure(true)
            .build()
    }

    private fun createRetrofit(client: OkHttpClient): Retrofit {
        return Retrofit.Builder()
            .baseUrl(BASE_URL)
            .client(client)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
    }

    // Health check
    suspend fun healthCheck(): HealthResponse {
        return try {
            _connectionState.value = ConnectionState.Connecting
            val response = api.healthCheck()
            _connectionState.value = ConnectionState.Connected
            response
        } catch (e: Exception) {
            _connectionState.value = ConnectionState.Error(e.message ?: "Unknown error")
            throw e
        }
    }

    // Speech-to-Text
    suspend fun speechToText(audioFile: File, userId: String): STTResponse {
        return try {
            val requestBody = audioFile.asRequestBody("audio/*".toMediaType())
            val response = api.speechToText(requestBody, userId)
            response
        } catch (e: Exception) {
            Log.e(TAG, "Speech-to-text failed", e)
            throw e
        }
    }

    // Chat/Conversation
    suspend fun sendMessage(request: ChatRequest): ChatResponse {
        return try {
            val response = api.sendMessage(request)
            response
        } catch (e: Exception) {
            Log.e(TAG, "Chat request failed", e)
            throw e
        }
    }

    // Text-to-Speech
    suspend fun textToSpeech(request: TTSRequest): File {
        return try {
            val response = api.textToSpeech(request)
            // Save response to file
            saveAudioFile(response.bytes())
            // Note: In production, handle streaming response for better performance
            throw NotImplementedError("Streaming TTS implementation needed")
        } catch (e: Exception) {
            Log.e(TAG, "Text-to-speech failed", e)
            throw e
        }
    }

    // User Profile
    suspend fun getUserProfile(userId: String): UserProfileResponse {
        return try {
            api.getUserProfile(userId)
        } catch (e: Exception) {
            Log.e(TAG, "Get user profile failed", e)
            throw e
        }
    }

    suspend fun updateUserProfile(userId: String, profile: UserProfileRequest): UserProfileResponse {
        return try {
            api.updateUserProfile(userId, profile)
        } catch (e: Exception) {
            Log.e(TAG, "Update user profile failed", e)
            throw e
        }
    }

    // Emergency
    suspend fun triggerEmergency(request: EmergencyRequest): EmergencyResponse {
        return try {
            api.triggerEmergency(request)
        } catch (e: Exception) {
            Log.e(TAG, "Emergency request failed", e)
            throw e
        }
    }

    // Feedback
    suspend fun submitFeedback(feedback: FeedbackRequest): FeedbackResponse {
        return try {
            api.submitFeedback(feedback)
        } catch (e: Exception) {
            Log.e(TAG, "Feedback submission failed", e)
            throw e
        }
    }

    private fun saveAudioFile(audioBytes: ByteArray): File {
        val timestamp = System.currentTimeMillis()
        val fileName = "tts_output_$timestamp.mp3"

        val audioDir = File(context.cacheDir, "tts_output")
        if (!audioDir.exists()) {
            audioDir.mkdirs()
        }

        val audioFile = File(audioDir, fileName)
        audioFile.writeBytes(audioBytes)

        return audioFile
    }

    private class AuthInterceptor : Interceptor {
        override fun intercept(chain: Interceptor.Chain): Response {
            val originalRequest = chain.request()

            // Add auth token if available
            // In production, get from secure storage
            val authToken = getAuthToken()

            val authenticatedRequest = if (authToken != null) {
                originalRequest.newBuilder()
                    .header("Authorization", "Bearer $authToken")
                    .build()
            } else {
                originalRequest
            }

            return chain.proceed(authenticatedRequest)
        }

        private fun getAuthToken(): String? {
            // In production, retrieve from secure storage
            // For now, return null - auth will be handled separately
            return null
        }
    }

    private class NetworkInterceptor : Interceptor {
        override fun intercept(chain: Interceptor.Chain): Response {
            val request = chain.request()

            return try {
                chain.proceed(request)
            } catch (e: Exception) {
                Log.e(TAG, "Network request failed", e)
                throw e
            }
        }
    }
}

// Retrofit API interface
interface AnycallApi {

    @GET("health")
    suspend fun healthCheck(): HealthResponse

    @Multipart
    @POST("api/stt")
    suspend fun speechToText(
        @Part audio: MultipartBody.Part,
        @Part("user_id") userId: String
    ): STTResponse

    @POST("api/chat")
    suspend fun sendMessage(@Body request: ChatRequest): ChatResponse

    @POST("api/tts")
    suspend fun textToSpeech(@Body request: TTSRequest): ResponseBody

    @GET("api/profile")
    suspend fun getUserProfile(@Query("user_id") userId: String): UserProfileResponse

    @POST("api/profile")
    suspend fun updateUserProfile(
        @Query("user_id") userId: String,
        @Body profile: UserProfileRequest
    ): UserProfileResponse

    @POST("api/emergency")
    suspend fun triggerEmergency(@Body request: EmergencyRequest): EmergencyResponse

    @POST("api/feedback")
    suspend fun submitFeedback(@Body feedback: FeedbackRequest): FeedbackResponse
}

// Data classes for API requests and responses
data class HealthResponse(
    val status: String,
    val service: String,
    val timestamp: String
)

data class STTResponse(
    val text: String,
    val confidence: Float,
    val alternatives: List<Alternative>?
)

data class Alternative(
    val text: String,
    val confidence: Float
)

data class ChatRequest(
    val user_id: String,
    val session_id: String?,
    val message: String,
    val context: Map<String, Any>?
)

data class ChatResponse(
    val response: String,
    val emotional_tone: String,
    val context_updated: Boolean,
    val needs_emergency_attention: Boolean
)

data class TTSRequest(
    val text: String,
    val user_id: String,
    val voice_profile_id: String,
    val emotional_tone: String,
    val speech_rate: Float?
)

data class UserProfileResponse(
    val user_id: String,
    val phone_number: String,
    val name: String,
    val accessibility_settings: Map<String, Any>,
    val voice_profiles: List<VoiceProfile>
)

data class UserProfileRequest(
    val accessibility_settings: Map<String, Any>,
    val voice_profiles: List<VoiceProfile>
)

data class VoiceProfile(
    val profile_id: String,
    val voice_name: String,
    val voice_type: String,
    val speech_rate: Float,
    val emotional_tone: String,
    val is_active: Boolean
)

data class EmergencyRequest(
    val user_id: String,
    val session_id: String,
    val trigger_type: String,
    val severity_level: String,
    val context: Map<String, Any>
)

data class EmergencyResponse(
    val event_id: String,
    val action_taken: String,
    val estimated_response_time: Int,
    val status: String
)

data class FeedbackRequest(
    val session_id: String,
    val user_id: String,
    val ratings: Map<String, Int>,
    val comments: String,
    val category: String
)

data class FeedbackResponse(
    val feedback_id: String,
    val message: String
)

sealed class ConnectionState {
    object Disconnected : ConnectionState()
    object Connecting : ConnectionState()
    object Connected : ConnectionState()
    data class Error(val message: String) : ConnectionState()
}