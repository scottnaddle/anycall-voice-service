package com.anycall.network

import android.content.Context
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import okhttp3.*
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.util.concurrent.TimeUnit

/**
 * API Service for Anycall Backend Communication
 * Handles all HTTP requests to the voice processing backend
 */
class ApiService(private val context: Context) {

    private val client = OkHttpClient.Builder()
        .connectTimeout(30, TimeUnit.SECONDS)
        .readTimeout(60, TimeUnit.SECONDS)
        .writeTimeout(60, TimeUnit.SECONDS)
        .build()

    private val baseUrl = "http://10.0.2.2:8000" // Android emulator localhost

    /**
     * Send audio for speech-to-text transcription
     */
    suspend fun transcribeAudio(
        audioData: ByteArray,
        sessionId: String? = null
    ): Flow<Result<TranscriptionResponse>> = flow {
        try {
            val request = Request.Builder()
                .url("$baseUrl/api/v1/stt/transcribe")
                .post(createAudioMultipartRequest(audioData, sessionId))
                .build()

            client.newCall(request).execute().use { response ->
                if (response.isSuccessful) {
                    val responseBody = response.body?.string()
                    if (responseBody != null) {
                        val jsonResponse = JSONObject(responseBody)
                        val transcriptionResponse = TranscriptionResponse(
                            success = jsonResponse.getBoolean("success"),
                            transcription = jsonResponse.optString("transcription", ""),
                            confidence = jsonResponse.optDouble("confidence", 0.0),
                            processingTimeMs = jsonResponse.optDouble("processing_time_ms", 0.0),
                            audioDurationMs = jsonResponse.optDouble("audio_duration_ms", 0.0)
                        )
                        emit(Result.success(transcriptionResponse))
                    } else {
                        emit(Result.failure(Exception("Empty response")))
                    }
                } else {
                    emit(Result.failure(IOException("HTTP ${response.code}: ${response.message}")))
                }
            }
        } catch (e: Exception) {
            emit(Result.failure(e))
        }
    }

    /**
     * Send chat message and get AI response
     */
    suspend fun sendChatMessage(
        message: String,
        sessionId: String,
        userId: String,
        voiceProfileId: String? = null,
        emotionalTone: String = "warm"
    ): Flow<Result<ChatResponse>> = flow {
        try {
            val jsonObject = JSONObject().apply {
                put("message", message)
                put("session_id", sessionId)
                put("user_id", userId)
                put("voice_profile_id", voiceProfileId)
                put("emotional_tone", emotionalTone)
                put("language", "ko")
                put("speak_slowly", true)
                put("use_simple_language", true)
                put("repeat_important_info", true)
            }

            val requestBody = jsonObject.toString().toRequestBody("application/json".toMediaType())

            val request = Request.Builder()
                .url("$baseUrl/api/v1/chat/message")
                .post(requestBody)
                .build()

            client.newCall(request).execute().use { response ->
                if (response.isSuccessful) {
                    val responseBody = response.body?.string()
                    if (responseBody != null) {
                        val jsonResponse = JSONObject(responseBody)
                        val chatResponse = ChatResponse(
                            success = jsonResponse.getBoolean("success"),
                            response = jsonResponse.optString("response", ""),
                            sessionId = jsonResponse.optString("session_id", sessionId),
                            emotionalTone = jsonResponse.optString("emotional_tone", emotionalTone),
                            confidenceScore = jsonResponse.optDouble("confidence_score", 0.0),
                            isEmergency = jsonResponse.getBoolean("is_emergency"),
                            emergencyActions = parseStringList(jsonResponse.optJSONArray("emergency_actions")),
                            processingTimeMs = jsonResponse.optDouble("processing_time_ms", 0.0),
                            suggestions = parseStringList(jsonResponse.optJSONArray("suggestions"))
                        )
                        emit(Result.success(chatResponse))
                    } else {
                        emit(Result.failure(Exception("Empty response")))
                    }
                } else {
                    emit(Result.failure(IOException("HTTP ${response.code}: ${response.message}")))
                }
            }
        } catch (e: Exception) {
            emit(Result.failure(e))
        }
    }

    /**
     * Synthesize speech from text
     */
    suspend fun synthesizeSpeech(
        text: String,
        voiceProfileId: String? = null,
        userId: String,
        sessionId: String? = null,
        emotionalTone: String = "warm"
    ): Flow<Result<SynthesisResponse>> = flow {
        try {
            val jsonObject = JSONObject().apply {
                put("text", text)
                put("voice_profile_id", voiceProfileId)
                put("user_id", userId)
                put("session_id", sessionId)
                put("emotional_tone", emotionalTone)
                put("language", "ko")
                put("speech_rate", 1.0)
                put("add_pauses", true)
                put("emphasize_key_words", true)
                put("speaking_style", "conversational")
            }

            val requestBody = jsonObject.toString().toRequestBody("application/json".toMediaType())

            val request = Request.Builder()
                .url("$baseUrl/api/v1/tts/synthesize")
                .post(requestBody)
                .build()

            client.newCall(request).execute().use { response ->
                if (response.isSuccessful) {
                    val responseBody = response.body?.string()
                    if (responseBody != null) {
                        val jsonResponse = JSONObject(responseBody)
                        val synthesisResponse = SynthesisResponse(
                            success = jsonResponse.getBoolean("success"),
                            audioUrl = jsonResponse.optString("audio_url"),
                            voiceProfileId = jsonResponse.optString("voice_profile_id"),
                            emotionalTone = jsonResponse.optString("emotional_tone", emotionalTone),
                            processingTimeMs = jsonResponse.optDouble("processing_time_ms", 0.0),
                            audioDurationMs = jsonResponse.optDouble("audio_duration_ms", 0.0),
                            fileSizeBytes = jsonResponse.optInt("file_size_bytes", 0)
                        )
                        emit(Result.success(synthesisResponse))
                    } else {
                        emit(Result.failure(Exception("Empty response")))
                    }
                } else {
                    emit(Result.failure(IOException("HTTP ${response.code}: ${response.message}")))
                }
            }
        } catch (e: Exception) {
            emit(Result.failure(e))
        }
    }

    /**
     * Download synthesized audio file
     */
    suspend fun downloadAudio(audioUrl: String): Flow<Result<ByteArray>> = flow {
        try {
            val request = Request.Builder()
                .url("$baseUrl$audioUrl")
                .get()
                .build()

            client.newCall(request).execute().use { response ->
                if (response.isSuccessful) {
                    val audioData = response.body?.bytes()
                    if (audioData != null) {
                        emit(Result.success(audioData))
                    } else {
                        emit(Result.failure(Exception("Empty audio data")))
                    }
                } else {
                    emit(Result.failure(IOException("HTTP ${response.code}: ${response.message}")))
                }
            }
        } catch (e: Exception) {
            emit(Result.failure(e))
        }
    }

    /**
     * Get user's voice profiles
     */
    suspend fun getVoiceProfiles(): Flow<Result<List<VoiceProfile>>> = flow {
        try {
            val request = Request.Builder()
                .url("$baseUrl/api/v1/tts/profiles")
                .get()
                .build()

            client.newCall(request).execute().use { response ->
                if (response.isSuccessful) {
                    val responseBody = response.body?.string()
                    if (responseBody != null) {
                        val jsonResponse = JSONObject(responseBody)
                        val profilesArray = jsonResponse.getJSONArray("voice_profiles")
                        val profiles = mutableListOf<VoiceProfile>()

                        for (i in 0 until profilesArray.length()) {
                            val profileObj = profilesArray.getJSONObject(i)
                            profiles.add(
                                VoiceProfile(
                                    profileId = profileObj.getString("profile_id"),
                                    name = profileObj.getString("name"),
                                    description = profileObj.optString("description", ""),
                                    provider = profileObj.getString("provider"),
                                    gender = profileObj.getString("gender"),
                                    age = profileObj.getString("age"),
                                    language = profileObj.getString("language"),
                                    emotionalTones = parseStringList(profileObj.getJSONArray("emotional_tones")),
                                    isDefault = profileObj.getBoolean("is_default"),
                                    isActive = profileObj.getBoolean("is_active"),
                                    usageCount = profileObj.optInt("usage_count", 0),
                                    userRating = profileObj.optInt("user_rating", 0)
                                )
                            )
                        }

                        emit(Result.success(profiles))
                    } else {
                        emit(Result.failure(Exception("Empty response")))
                    }
                } else {
                    emit(Result.failure(IOException("HTTP ${response.code}: ${response.message}")))
                }
            }
        } catch (e: Exception) {
            emit(Result.failure(e))
        }
    }

    /**
     * Check backend health
     */
    suspend fun checkHealth(): Flow<Result<HealthResponse>> = flow {
        try {
            val request = Request.Builder()
                .url("$baseUrl/api/v1/health")
                .get()
                .build()

            client.newCall(request).execute().use { response ->
                if (response.isSuccessful) {
                    val responseBody = response.body?.string()
                    if (responseBody != null) {
                        val jsonResponse = JSONObject(responseBody)
                        val healthResponse = HealthResponse(
                            status = jsonResponse.getString("status"),
                            timestamp = jsonResponse.getString("timestamp"),
                            services = parseHealthServices(jsonResponse.getJSONObject("services"))
                        )
                        emit(Result.success(healthResponse))
                    } else {
                        emit(Result.failure(Exception("Empty response")))
                    }
                } else {
                    emit(Result.failure(IOException("HTTP ${response.code}: ${response.message}")))
                }
            }
        } catch (e: Exception) {
            emit(Result.failure(e))
        }
    }

    private fun createAudioMultipartRequest(audioData: ByteArray, sessionId: String?): RequestBody {
        val builder = MultipartBody.Builder().setType(MultipartBody.FORM)

        // Add audio file
        builder.addFormDataPart(
            "file",
            "audio.wav",
            audioData.toRequestBody("audio/wav".toMediaType())
        )

        // Add form fields
        builder.addFormDataPart("request", createTranscriptionRequestJson(sessionId))

        return builder.build()
    }

    private fun createTranscriptionRequestJson(sessionId: String?): String {
        return JSONObject().apply {
            put("audio_format", "wav")
            put("language_code", "ko-KR")
            put("enable_automatic_punctuation", true)
            put("enable_word_confidence", true)
            put("enable_noise_reduction", true)
            put("sample_rate_hertz", 16000)
            put("session_id", sessionId)
        }.toString()
    }

    private fun parseStringList(array: JSONArray?): List<String> {
        val list = mutableListOf<String>()
        array?.let {
            for (i in 0 until it.length()) {
                list.add(it.getString(i))
            }
        }
        return list
    }

    private fun parseHealthServices(servicesObj: JSONObject): Map<String, Any> {
        val services = mutableMapOf<String, Any>()
        servicesObj.keys().forEach { key ->
            services[key] = servicesObj.get(key)
        }
        return services
    }
}

// Data classes for API responses
data class TranscriptionResponse(
    val success: Boolean,
    val transcription: String,
    val confidence: Double,
    val processingTimeMs: Double,
    val audioDurationMs: Double
)

data class ChatResponse(
    val success: Boolean,
    val response: String,
    val sessionId: String,
    val emotionalTone: String,
    val confidenceScore: Double,
    val isEmergency: Boolean,
    val emergencyActions: List<String>,
    val processingTimeMs: Double,
    val suggestions: List<String>
)

data class SynthesisResponse(
    val success: Boolean,
    val audioUrl: String,
    val voiceProfileId: String?,
    val emotionalTone: String,
    val processingTimeMs: Double,
    val audioDurationMs: Double,
    val fileSizeBytes: Int
)

data class VoiceProfile(
    val profileId: String,
    val name: String,
    val description: String,
    val provider: String,
    val gender: String,
    val age: String,
    val language: String,
    val emotionalTones: List<String>,
    val isDefault: Boolean,
    val isActive: Boolean,
    val usageCount: Int,
    val userRating: Int
)

data class HealthResponse(
    val status: String,
    val timestamp: String,
    val services: Map<String, Any>
)