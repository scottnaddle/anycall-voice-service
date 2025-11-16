package com.anycall.services

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.media.MediaRecorder
import android.os.Build
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import java.io.File
import java.io.FileOutputStream
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Audio recording service for voice input
 * Handles permissions, recording, and file management
 */
@Singleton
class AudioService @Inject constructor(
    @ApplicationContext private val context: Context
) {
    private var mediaRecorder: MediaRecorder? = null
    private var isRecording = false
    private var currentAudioFile: File? = null

    private val _recordingState = MutableStateFlow<RecordingState>(RecordingState.Idle)
    val recordingState: StateFlow<RecordingState> = _recordingState.asStateFlow()

    private val _permissionState = MutableStateFlow<PermissionState>(PermissionState.Unknown)
    val permissionState: StateFlow<PermissionState> = _permissionState.asStateFlow()

    companion object {
        private const val AUDIO_SAMPLE_RATE = 16000
        private const val AUDIO_CHANNELS = 1
        private const val AUDIO_ENCODING = MediaRecorder.OutputFormat.MPEG_4
        private const val AUDIO_FORMAT = MediaRecorder.AudioEncoder.AAC
        private const val MAX_RECORDING_DURATION_MS = 30_000L // 30 seconds
    }

    init {
        checkPermissions()
    }

    fun checkPermissions(): Boolean {
        val permissions = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            arrayOf(
                Manifest.permission.RECORD_AUDIO,
                Manifest.permission.BLUETOOTH_CONNECT,
                Manifest.permission.BLUETOOTH_SCAN
            )
        } else {
            arrayOf(Manifest.permission.RECORD_AUDIO)
        }

        val hasAllPermissions = permissions.all { permission ->
            ContextCompat.checkSelfPermission(context, permission) == PackageManager.PERMISSION_GRANTED
        }

        _permissionState.value = if (hasAllPermissions) {
            PermissionState.Granted
        } else {
            PermissionState.Denied
        }

        return hasAllPermissions
    }

    fun startRecording(): Boolean {
        if (isRecording) {
            return true
        }

        if (!checkPermissions()) {
            _recordingState.value = RecordingState.Error("녹음 권한이 필요합니다")
            return false
        }

        return try {
            // Create audio file
            currentAudioFile = createAudioFile()

            // Initialize media recorder
            mediaRecorder = MediaRecorder().apply {
                setAudioSource(MediaRecorder.AudioSource.MIC)
                setOutputFormat(AUDIO_ENCODING)
                setAudioEncoder(AUDIO_FORMAT)
                setAudioEncodingBitRate(128000)
                setAudioSamplingRate(AUDIO_SAMPLE_RATE)
                setAudioChannels(AUDIO_CHANNELS)
                setMaxDuration(MAX_RECORDING_DURATION_MS.toInt())
                setOutputFile(FileOutputStream(currentAudioFile).fd)
            }

            mediaRecorder?.prepare()
            mediaRecorder?.start()
            isRecording = true
            _recordingState.value = RecordingState.Recording

            true
        } catch (e: Exception) {
            _recordingState.value = RecordingState.Error("녹음 시작 실패: ${e.message}")
            false
        }
    }

    fun stopRecording(): File? {
        if (!isRecording) {
            return currentAudioFile
        }

        return try {
            mediaRecorder?.stop()
            mediaRecorder?.release()
            mediaRecorder = null
            isRecording = false

            val audioFile = currentAudioFile
            _recordingState.value = RecordingState.Completed(audioFile?.absolutePath)

            audioFile
        } catch (e: Exception) {
            _recordingState.value = RecordingState.Error("녹음 중지 실패: ${e.message}")
            null
        }
    }

    fun cancelRecording() {
        if (!isRecording) {
            return
        }

        try {
            mediaRecorder?.stop()
            mediaRecorder?.release()
            mediaRecorder = null
            isRecording = false

            // Delete the recording file
            currentAudioFile?.delete()
            currentAudioFile = null

            _recordingState.value = RecordingState.Idle
        } catch (e: Exception) {
            _recordingState.value = RecordingState.Error("녹음 취소 실패: ${e.message}")
        }
    }

    private fun createAudioFile(): File {
        val timestamp = System.currentTimeMillis()
        val fileName = "anycall_recording_$timestamp.m4a"

        val audioDir = File(context.cacheDir, "audio_recordings")
        if (!audioDir.exists()) {
            audioDir.mkdirs()
        }

        return File(audioDir, fileName)
    }

    fun getRequiredPermissions(): Array<String> {
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            arrayOf(
                Manifest.permission.RECORD_AUDIO,
                Manifest.permission.BLUETOOTH_CONNECT,
                Manifest.permission.BLUETOOTH_SCAN
            )
        } else {
            arrayOf(Manifest.permission.RECORD_AUDIO)
        }
    }

    fun cleanup() {
        if (isRecording) {
            stopRecording()
        }

        // Clean up old recordings
        cleanupOldRecordings()
    }

    private fun cleanupOldRecordings() {
        try {
            val audioDir = File(context.cacheDir, "audio_recordings")
            if (audioDir.exists()) {
                val now = System.currentTimeMillis()
                val oldFilesThreshold = now - (24 * 60 * 60 * 1000) // 24 hours

                audioDir.listFiles()?.forEach { file ->
                    if (file.lastModified() < oldFilesThreshold) {
                        file.delete()
                    }
                }
            }
        } catch (e: Exception) {
            // Log error but don't crash
        }
    }
}

sealed class RecordingState {
    object Idle : RecordingState()
    object Recording : RecordingState()
    data class Completed(val filePath: String?) : RecordingState()
    data class Error(val message: String) : RecordingState()
}

sealed class PermissionState {
    object Unknown : PermissionState()
    object Granted : PermissionState()
    object Denied : PermissionState()
}