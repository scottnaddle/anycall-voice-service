"""
Audio Streaming and Voice Activity Detection Service for Anycall Voice Processing System

Handles real-time audio streaming, voice activity detection, and audio processing
optimized for senior users with various hearing and speaking patterns.
"""

import os
import uuid
import asyncio
import logging
import numpy as np
import io
import wave
from datetime import datetime, timezone
from typing import Dict, Optional, List, Any, Union, Callable, AsyncGenerator
from dataclasses import dataclass, field
from enum import Enum
import struct
import collections

from src.utils.logging import get_logger

logger = get_logger(__name__)


class AudioFormat(str, Enum):
    """Supported audio formats"""
    PCM_16 = "pcm_16"
    PCM_FLOAT = "pcm_float"
    MULAW = "mulaw"
    ALAW = "alaw"


class VADState(str, Enum):
    """Voice Activity Detection states"""
    SILENCE = "silence"
    SPEECH = "speech"
    UNKNOWN = "unknown"


@dataclass
class AudioChunk:
    """Individual audio chunk with metadata"""
    chunk_id: str
    data: bytes
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    sample_rate: int = 16000
    channels: int = 1
    bytes_per_sample: int = 2
    duration_ms: float = 0.0
    is_speech: bool = False
    energy_level: float = 0.0
    zero_crossing_rate: float = 0.0
    spectral_centroid: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        """Calculate duration and basic features"""
        if self.duration_ms == 0.0:
            samples_count = len(self.data) // (self.channels * self.bytes_per_sample)
            self.duration_ms = (samples_count / self.sample_rate) * 1000

    def to_numpy(self) -> np.ndarray:
        """Convert audio data to numpy array"""
        if self.bytes_per_sample == 2:
            dtype = np.int16
        elif self.bytes_per_sample == 4:
            dtype = np.int32
        else:
            dtype = np.int8

        # Reshape based on channels
        samples = np.frombuffer(self.data, dtype=dtype)
        if self.channels > 1:
            samples = samples.reshape(-1, self.channels)

        return samples

    def calculate_energy(self) -> float:
        """Calculate energy level of audio chunk"""
        samples = self.to_numpy()
        if samples.size == 0:
            return 0.0

        # RMS energy
        if len(samples.shape) > 1:
            # Multi-channel - convert to mono
            samples = np.mean(samples, axis=1)

        energy = np.sqrt(np.mean(samples.astype(float) ** 2))
        self.energy_level = float(energy)
        return self.energy_level

    def calculate_zero_crossing_rate(self) -> float:
        """Calculate zero crossing rate"""
        samples = self.to_numpy()
        if samples.size == 0:
            return 0.0

        if len(samples.shape) > 1:
            samples = np.mean(samples, axis=1)

        zero_crossings = np.sum(np.abs(np.diff(np.sign(samples)))) / len(samples)
        self.zero_crossing_rate = float(zero_crossings)
        return self.zero_crossing_rate

    def calculate_spectral_centroid(self) -> float:
        """Calculate spectral centroid"""
        samples = self.to_numpy()
        if samples.size == 0:
            return 0.0

        if len(samples.shape) > 1:
            samples = np.mean(samples, axis=1)

        # Apply window
        window = np.hanning(len(samples))
        windowed = samples * window

        # FFT
        fft = np.fft.fft(windowed)
        magnitude = np.abs(fft[:len(fft)//2])
        freqs = np.fft.fftfreq(len(windowed), 1/self.sample_rate)[:len(fft)//2]

        if np.sum(magnitude) == 0:
            return 0.0

        centroid = np.sum(freqs * magnitude) / np.sum(magnitude)
        self.spectral_centroid = float(centroid)
        return self.spectral_centroid


@dataclass
class VADResult:
    """Voice Activity Detection result"""
    state: VADState
    confidence: float
    energy_threshold: float
    speech_probability: float
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class StreamingSession:
    """Audio streaming session information"""
    session_id: str
    user_id: str
    sample_rate: int = 16000
    channels: int = 1
    chunk_duration_ms: int = 100  # 100ms chunks
    buffer_size: int = 10  # Number of chunks to buffer
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_activity: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    is_active: bool = True
    total_chunks: int = 0
    total_duration_ms: float = 0.0
    vad_enabled: bool = True
    auto_vad_threshold: bool = True
    energy_threshold: float = 0.01
    min_speech_duration_ms: int = 300
    max_silence_duration_ms: int = 2000
    metadata: Dict[str, Any] = field(default_factory=dict)


class VoiceActivityDetector:
    """Voice Activity Detection for real-time audio processing"""

    def __init__(self, sample_rate: int = 16000):
        self.sample_rate = sample_rate
        self.energy_threshold = 0.01
        self.zcr_threshold = 0.1
        self.spectral_threshold = 1000.0
        self.min_speech_frames = 3
        self.min_silence_frames = 10

        # State tracking
        self.current_state = VADState.SILENCE
        self.speech_frame_count = 0
        self.silence_frame_count = 0
        self.energy_history = collections.deque(maxlen=100)
        self.zcr_history = collections.deque(maxlen=100)

    def process_chunk(self, chunk: AudioChunk) -> VADResult:
        """Process audio chunk and detect voice activity"""
        # Calculate features
        energy = chunk.calculate_energy()
        zcr = chunk.calculate_zero_crossing_rate()
        spectral_centroid = chunk.calculate_spectral_centroid()

        # Update history
        self.energy_history.append(energy)
        self.zcr_history.append(zcr)

        # Adaptive threshold adjustment
        if len(self.energy_history) >= 50:
            median_energy = np.median(list(self.energy_history))
            self.energy_threshold = max(0.001, median_energy * 0.3)

        # Simple VAD logic
        is_speech = self._is_speech_frame(energy, zcr, spectral_centroid)

        # State machine
        if is_speech:
            self.speech_frame_count += 1
            self.silence_frame_count = 0

            if (self.current_state == VADState.SILENCE and
                self.speech_frame_count >= self.min_speech_frames):
                self.current_state = VADState.SPEECH

        else:
            self.silence_frame_count += 1

            if (self.current_state == VADState.SPEECH and
                self.silence_frame_count >= self.min_silence_frames):
                self.current_state = VADState.SILENCE
                self.speech_frame_count = 0

        # Calculate confidence
        confidence = self._calculate_confidence(energy, zcr, spectral_centroid)

        return VADResult(
            state=self.current_state,
            confidence=confidence,
            energy_threshold=self.energy_threshold,
            speech_probability=1.0 if self.current_state == VADState.SPEECH else 0.0,
            timestamp=chunk.timestamp
        )

    def _is_speech_frame(self, energy: float, zcr: float, spectral_centroid: float) -> bool:
        """Determine if frame contains speech"""
        # Energy threshold
        if energy < self.energy_threshold:
            return False

        # Zero crossing rate (speech typically has moderate ZCR)
        if zcr > self.zcr_threshold * 3:  # Too high - likely noise
            return False

        # Spectral centroid (speech has higher frequency content)
        if spectral_centroid < self.spectral_threshold * 0.3:  # Too low - likely low-frequency noise
            return False

        return True

    def _calculate_confidence(self, energy: float, zcr: float, spectral_centroid: float) -> float:
        """Calculate confidence in VAD decision"""
        if self.current_state == VADState.SPEECH:
            # Confidence based on how much energy exceeds threshold
            energy_ratio = energy / max(self.energy_threshold, 0.001)
            return min(1.0, energy_ratio / 10.0)
        else:
            # Confidence based on how far below threshold
            if energy < self.energy_threshold:
                return min(1.0, self.energy_threshold / max(energy, 0.001) / 10.0)
            else:
                return 0.5  # Uncertain

    def reset(self):
        """Reset VAD state"""
        self.current_state = VADState.SILENCE
        self.speech_frame_count = 0
        self.silence_frame_count = 0
        self.energy_history.clear()
        self.zcr_history.clear()


class AudioStreamingService:
    """Service for managing audio streaming and processing"""

    def __init__(self):
        self.active_sessions: Dict[str, StreamingSession] = {}
        self.audio_buffers: Dict[str, collections.deque] = {}
        self.vad_detectors: Dict[str, VoiceActivityDetector] = {}
        self.chunk_callbacks: Dict[str, List[Callable]] = {}
        self.max_session_duration_minutes = 60
        self.cleanup_interval_seconds = 300  # 5 minutes

    async def create_streaming_session(
        self,
        user_id: str,
        sample_rate: int = 16000,
        channels: int = 1,
        chunk_duration_ms: int = 100,
        vad_enabled: bool = True,
        **kwargs
    ) -> StreamingSession:
        """Create new audio streaming session"""
        session_id = str(uuid.uuid4())

        session = StreamingSession(
            session_id=session_id,
            user_id=user_id,
            sample_rate=sample_rate,
            channels=channels,
            chunk_duration_ms=chunk_duration_ms,
            vad_enabled=vad_enabled,
            **kwargs
        )

        # Initialize buffer and VAD
        self.active_sessions[session_id] = session
        self.audio_buffers[session_id] = collections.deque(maxlen=session.buffer_size)

        if vad_enabled:
            self.vad_detectors[session_id] = VoiceActivityDetector(sample_rate)

        logger.info(f"Created audio streaming session {session_id} for user {user_id}")
        return session

    async def process_audio_chunk(
        self,
        session_id: str,
        audio_data: bytes,
        format: str = "pcm_16"
    ) -> Optional[AudioChunk]:
        """Process incoming audio chunk"""
        try:
            if session_id not in self.active_sessions:
                logger.error(f"Session {session_id} not found")
                return None

            session = self.active_sessions[session_id]

            # Convert audio data if needed
            processed_data = self._convert_audio_format(audio_data, format, session)

            # Create audio chunk
            chunk = AudioChunk(
                chunk_id=str(uuid.uuid4()),
                data=processed_data,
                sample_rate=session.sample_rate,
                channels=session.channels,
                bytes_per_sample=2,  # 16-bit PCM
                duration_ms=session.chunk_duration_ms
            )

            # Calculate audio features
            chunk.calculate_energy()
            chunk.calculate_zero_crossing_rate()
            chunk.calculate_spectral_centroid()

            # Perform VAD if enabled
            if session.vad_enabled and session_id in self.vad_detectors:
                vad_result = self.vad_detectors[session_id].process_chunk(chunk)
                chunk.is_speech = (vad_result.state == VADState.SPEECH)
                chunk.metadata["vad_result"] = vad_result

            # Update session statistics
            session.total_chunks += 1
            session.total_duration_ms += chunk.duration_ms
            session.last_activity = datetime.now(timezone.utc)

            # Add to buffer
            self.audio_buffers[session_id].append(chunk)

            # Trigger callbacks
            await self._trigger_chunk_callbacks(session_id, chunk)

            return chunk

        except Exception as e:
            logger.error(f"Error processing audio chunk for session {session_id}: {e}")
            return None

    async def get_audio_stream(
        self,
        session_id: str,
        include_speech_only: bool = False
    ) -> AsyncGenerator[AudioChunk, None]:
        """Get streaming audio chunks"""
        if session_id not in self.active_sessions:
            return

        session = self.active_sessions[session_id]
        buffer = self.audio_buffers[session_id]

        while session.is_active:
            if buffer:
                chunk = buffer.popleft()

                if not include_speech_only or chunk.is_speech:
                    yield chunk
            else:
                # Wait for new chunks
                await asyncio.sleep(0.01)

    async def get_speech_segments(
        self,
        session_id: str,
        min_segment_duration_ms: int = 500
    ) -> AsyncGenerator[List[AudioChunk], None]:
        """Get continuous speech segments"""
        if session_id not in self.active_sessions:
            return

        current_segment = []
        last_speech_time = None

        async for chunk in self.get_audio_stream(session_id, include_speech_only=True):
            if chunk.is_speech:
                current_segment.append(chunk)
                last_speech_time = chunk.timestamp
            else:
                # End of speech segment
                if current_segment and last_speech_time:
                    segment_duration = sum(c.duration_ms for c in current_segment)

                    if segment_duration >= min_segment_duration_ms:
                        yield current_segment

                    current_segment = []
                    last_speech_time = None

        # Yield any remaining segment
        if current_segment and len(current_segment) > 0:
            segment_duration = sum(c.duration_ms for c in current_segment)
            if segment_duration >= min_segment_duration_ms:
                yield current_segment

    def _convert_audio_format(
        self,
        audio_data: bytes,
        input_format: str,
        session: StreamingSession
    ) -> bytes:
        """Convert audio data to session format"""
        if input_format == "pcm_16":
            return audio_data
        elif input_format == "mulaw":
            # Convert mu-law to 16-bit PCM
            return self._mulaw_to_pcm16(audio_data)
        elif input_format == "alaw":
            # Convert A-law to 16-bit PCM
            return self._alaw_to_pcm16(audio_data)
        else:
            logger.warning(f"Unsupported audio format: {input_format}")
            return audio_data

    def _mulaw_to_pcm16(self, mulaw_data: bytes) -> bytes:
        """Convert mu-law encoded audio to 16-bit PCM"""
        # Simple mu-law to linear conversion
        result = bytearray()
        for byte in mulaw_data:
            # Invert mu-law byte
            byte = ~byte & 0xFF

            # Extract bias and exponent
            exponent = (byte & 0x70) >> 4
            mantissa = byte & 0x0F

            # Calculate linear value
            linear = ((mantissa << 3) + 0x84) << exponent
            linear -= 0x84

            # Apply sign
            if byte & 0x80:
                linear = -linear

            # Convert to 16-bit
            linear = max(-32768, min(32767, linear))
            result.extend(struct.pack('<h', linear))

        return bytes(result)

    def _alaw_to_pcm16(self, alaw_data: bytes) -> bytes:
        """Convert A-law encoded audio to 16-bit PCM"""
        # Simple A-law to linear conversion
        result = bytearray()
        for byte in alaw_data:
            # Extract sign
            sign = (byte & 0x80) >> 7

            # Invert magnitude
            byte = byte ^ 0x55

            # Extract exponent and mantissa
            exponent = (byte & 0x70) >> 4
            mantissa = byte & 0x0F

            # Calculate linear value
            linear = mantissa << 4
            if exponent > 0:
                linear = (linear + 0x10) << (exponent - 1)

            # Apply sign
            if sign:
                linear = -linear

            # Convert to 16-bit
            linear = max(-32768, min(32767, linear))
            result.extend(struct.pack('<h', linear))

        return bytes(result)

    async def _trigger_chunk_callbacks(self, session_id: str, chunk: AudioChunk):
        """Trigger registered callbacks for audio chunk"""
        if session_id in self.chunk_callbacks:
            for callback in self.chunk_callbacks[session_id]:
                try:
                    await callback(chunk)
                except Exception as e:
                    logger.error(f"Error in chunk callback: {e}")

    def register_chunk_callback(
        self,
        session_id: str,
        callback: Callable[[AudioChunk], Any]
    ):
        """Register callback for audio chunks"""
        if session_id not in self.chunk_callbacks:
            self.chunk_callbacks[session_id] = []
        self.chunk_callbacks[session_id].append(callback)

    def unregister_chunk_callback(
        self,
        session_id: str,
        callback: Callable[[AudioChunk], Any]
    ):
        """Unregister chunk callback"""
        if session_id in self.chunk_callbacks:
            try:
                self.chunk_callbacks[session_id].remove(callback)
            except ValueError:
                pass

    async def close_session(self, session_id: str) -> bool:
        """Close audio streaming session"""
        try:
            if session_id in self.active_sessions:
                session = self.active_sessions[session_id]
                session.is_active = False

                # Clean up resources
                if session_id in self.audio_buffers:
                    del self.audio_buffers[session_id]
                if session_id in self.vad_detectors:
                    del self.vad_detectors[session_id]
                if session_id in self.chunk_callbacks:
                    del self.chunk_callbacks[session_id]

                del self.active_sessions[session_id]

                logger.info(f"Closed audio streaming session {session_id}")
                return True

            return False

        except Exception as e:
            logger.error(f"Error closing session {session_id}: {e}")
            return False

    async def get_session_stats(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get session statistics"""
        if session_id not in self.active_sessions:
            return None

        session = self.active_sessions[session_id]

        stats = {
            "session_id": session_id,
            "user_id": session.user_id,
            "created_at": session.created_at.isoformat(),
            "last_activity": session.last_activity.isoformat(),
            "total_chunks": session.total_chunks,
            "total_duration_ms": session.total_duration_ms,
            "is_active": session.is_active,
            "sample_rate": session.sample_rate,
            "channels": session.channels
        }

        # Add VAD statistics if available
        if session_id in self.vad_detectors:
            vad = self.vad_detectors[session_id]
            stats["vad"] = {
                "current_state": vad.current_state.value,
                "energy_threshold": vad.energy_threshold,
                "speech_frames": vad.speech_frame_count,
                "silence_frames": vad.silence_frame_count
            }

        # Add buffer statistics
        if session_id in self.audio_buffers:
            buffer = self.audio_buffers[session_id]
            stats["buffer"] = {
                "size": len(buffer),
                "max_size": buffer.maxlen
            }

        return stats

    async def cleanup_inactive_sessions(self):
        """Clean up inactive sessions"""
        current_time = datetime.now(timezone.utc)
        inactive_sessions = []

        for session_id, session in self.active_sessions.items():
            # Check session age
            session_age = (current_time - session.created_at).total_seconds()
            inactive_time = (current_time - session.last_activity).total_seconds()

            # Remove sessions older than max duration or inactive for more than 10 minutes
            if (session_age > self.max_session_duration_minutes * 60 or
                inactive_time > 600):
                inactive_sessions.append(session_id)

        # Clean up inactive sessions
        for session_id in inactive_sessions:
            await self.close_session(session_id)
            logger.info(f"Cleaned up inactive session {session_id}")

    async def start_cleanup_task(self):
        """Start periodic cleanup task"""
        while True:
            try:
                await self.cleanup_inactive_sessions()
                await asyncio.sleep(self.cleanup_interval_seconds)
            except Exception as e:
                logger.error(f"Error in cleanup task: {e}")
                await asyncio.sleep(60)  # Wait 1 minute before retry


# Global streaming service instance
streaming_service = AudioStreamingService()