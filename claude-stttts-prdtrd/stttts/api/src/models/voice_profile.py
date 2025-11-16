"""
Voice Profile model for Anycall Voice Processing System

Manages voice characteristics, TTS settings, and personalization
for AI voice synthesis with support for various voice types and emotions.
"""

import os
import uuid
from datetime import datetime, timezone
from typing import Dict, Optional, List, Any, Union
from pydantic import BaseModel, Field, validator
from enum import Enum
from src.services.firebase_service import firebase_service
from src.middleware.encryption import encrypt_sensitive_data, decrypt_sensitive_data


class VoiceGender(str, Enum):
    """Voice gender options"""
    MALE = "male"
    FEMALE = "female"
    NEUTRAL = "neutral"


class VoiceAge(str, Enum):
    """Voice age categories"""
    CHILD = "child"
    TEENAGER = "teenager"
    YOUNG_ADULT = "young_adult"
    ADULT = "adult"
    SENIOR = "senior"


class EmotionalTone(str, Enum):
    """Available emotional tones for voice synthesis"""
    WARM = "warm"
    GENTLE = "gentle"
    CHEERFUL = "cheerful"
    CALM = "calm"
    SERIOUS = "serious"
    FRIENDLY = "friendly"
    EMPATHETIC = "empathetic"
    PROFESSIONAL = "professional"


class VoiceProvider(str, Enum):
    """TTS service providers"""
    ELEVENLABS = "elevenlabs"
    GOOGLE_TTS = "google_tts"
    AZURE_SPEECH = "azure_speech"
    AWS_POLLY = "aws_polly"


class VoiceProfile(BaseModel):
    """Voice profile configuration for TTS synthesis"""

    # Basic profile information
    profile_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    is_active: bool = True
    is_default: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    # Voice characteristics
    provider: VoiceProvider = VoiceProvider.ELEVENLABS
    voice_id: str  # Provider-specific voice ID
    gender: VoiceGender = VoiceGender.FEMALE
    age: VoiceAge = VoiceAge.ADULT
    language: str = Field(default="ko", pattern="^[a-z]{2}-[A-Z]{2}$")  # ko-KR, en-US

    # Voice settings
    speech_rate: float = Field(default=1.0, ge=0.25, le=4.0)
    pitch: float = Field(default=1.0, ge=0.5, le=2.0)
    volume: float = Field(default=0.8, ge=0.0, le=1.0)
    emphasis: Optional[str] = Field(None, pattern="^(none|moderate|strong)$")

    # Emotional settings
    default_tone: EmotionalTone = EmotionalTone.WARM
    supported_tones: List[EmotionalTone] = Field(default_factory=lambda: [EmotionalTone.WARM])
    emotion_strength: float = Field(default=0.7, ge=0.0, le=1.0)

    # Audio quality settings
    sample_rate: int = Field(default=22050, ge=16000, le=48000)
    audio_format: str = Field(default="mp3", pattern="^(mp3|wav|ogg|flac)$")
    audio_quality: str = Field(default="standard", pattern="^(low|standard|high|premium)$")

    # Personalization
    pronunciation_rules: Dict[str, str] = Field(default_factory=dict)
    custom_intonations: Dict[str, float] = Field(default_factory=dict)
    pause_patterns: Dict[str, float] = Field(default_factory=dict)

    # Usage statistics
    usage_count: int = 0
    total_usage_minutes: float = 0.0
    last_used: Optional[datetime] = None
    user_rating: Optional[int] = Field(None, ge=1, le=5)

    # Privacy and sharing
    is_public: bool = False
    shared_with_users: List[str] = Field(default_factory=list)
    is_premium: bool = False

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }
        use_enum_values = True

    @validator('name')
    def validate_name(cls, v):
        """Validate voice profile name"""
        if not v.strip():
            raise ValueError('Voice profile name cannot be empty')
        return v.strip()

    @validator('voice_id')
    def validate_voice_id(cls, v):
        """Validate voice ID format"""
        if not v or not v.strip():
            raise ValueError('Voice ID cannot be empty')
        return v.strip()

    @validator('supported_tones')
    def validate_supported_tones(cls, v, values):
        """Validate that default tone is in supported tones"""
        default_tone = values.get('default_tone', EmotionalTone.WARM)
        if default_tone not in v:
            v.append(default_tone)
        return v

    @validator('pronunciation_rules')
    def validate_pronunciation_rules(cls, v):
        """Validate pronunciation rules format"""
        for pattern, replacement in v.items():
            if not pattern or not replacement:
                raise ValueError('Pronunciation rules cannot have empty patterns or replacements')
            if len(pattern) > 50 or len(replacement) > 50:
                raise ValueError('Pronunciation rule patterns must be 50 characters or less')
        return v

    @validator('custom_intonations')
    def validate_custom_intonations(cls, v):
        """Validate custom intonation values"""
        for word, pitch in v.items():
            if not word:
                raise ValueError('Custom intonation words cannot be empty')
            if not 0.5 <= pitch <= 2.0:
                raise ValueError(f'Custom intonation pitch for "{word}" must be between 0.5 and 2.0')
        return v

    @validator('pause_patterns')
    def validate_pause_patterns(cls, v):
        """Validate pause pattern durations"""
        for pattern, duration in v.items():
            if not pattern:
                raise ValueError('Pause pattern keys cannot be empty')
            if not 0.0 <= duration <= 5.0:
                raise ValueError(f'Pause duration for "{pattern}" must be between 0.0 and 5.0 seconds')
        return v

    def update_usage(self, minutes_used: float = 0.0):
        """Update usage statistics"""
        self.usage_count += 1
        self.total_usage_minutes += minutes_used
        self.last_used = datetime.now(timezone.utc)
        self.updated_at = datetime.now(timezone.utc)

    def set_as_default(self):
        """Set this profile as default for the user"""
        self.is_default = True
        self.updated_at = datetime.now(timezone.utc)

    def add_pronunciation_rule(self, pattern: str, replacement: str):
        """Add or update pronunciation rule"""
        self.pronunciation_rules[pattern] = replacement
        self.updated_at = datetime.now(timezone.utc)

    def remove_pronunciation_rule(self, pattern: str):
        """Remove pronunciation rule"""
        if pattern in self.pronunciation_rules:
            del self.pronunciation_rules[pattern]
            self.updated_at = datetime.now(timezone.utc)

    def add_custom_intonation(self, word: str, pitch: float):
        """Add or update custom intonation"""
        if 0.5 <= pitch <= 2.0:
            self.custom_intonations[word] = pitch
            self.updated_at = datetime.now(timezone.utc)
        else:
            raise ValueError('Pitch must be between 0.5 and 2.0')

    def remove_custom_intonation(self, word: str):
        """Remove custom intonation"""
        if word in self.custom_intonations:
            del self.custom_intonations[word]
            self.updated_at = datetime.now(timezone.utc)

    def add_pause_pattern(self, pattern: str, duration: float):
        """Add or update pause pattern"""
        if 0.0 <= duration <= 5.0:
            self.pause_patterns[pattern] = duration
            self.updated_at = datetime.now(timezone.utc)
        else:
            raise ValueError('Pause duration must be between 0.0 and 5.0 seconds')

    def remove_pause_pattern(self, pattern: str):
        """Remove pause pattern"""
        if pattern in self.pause_patterns:
            del self.pause_patterns[pattern]
            self.updated_at = datetime.now(timezone.utc)

    def supports_emotion(self, emotion: EmotionalTone) -> bool:
        """Check if voice profile supports specific emotion"""
        return emotion in self.supported_tones

    def add_supported_emotion(self, emotion: EmotionalTone):
        """Add supported emotion"""
        if emotion not in self.supported_tones:
            self.supported_tones.append(emotion)
            self.updated_at = datetime.now(timezone.utc)

    def remove_supported_emotion(self, emotion: EmotionalTone):
        """Remove supported emotion (can't remove default tone)"""
        if emotion != self.default_tone and emotion in self.supported_tones:
            self.supported_tones.remove(emotion)
            self.updated_at = datetime.now(timezone.utc)

    def share_with_user(self, user_id: str):
        """Share voice profile with another user"""
        if user_id not in self.shared_with_users:
            self.shared_with_users.append(user_id)
            self.updated_at = datetime.now(timezone.utc)

    def unshare_with_user(self, user_id: str):
        """Unshare voice profile with user"""
        if user_id in self.shared_with_users:
            self.shared_with_users.remove(user_id)
            self.updated_at = datetime.now(timezone.utc)

    def set_user_rating(self, rating: int):
        """Set user rating for this voice profile"""
        if 1 <= rating <= 5:
            self.user_rating = rating
            self.updated_at = datetime.now(timezone.utc)

    def get_provider_config(self) -> Dict[str, Any]:
        """Get provider-specific configuration"""
        base_config = {
            "voice_id": self.voice_id,
            "speech_rate": self.speech_rate,
            "pitch": self.pitch,
            "volume": self.volume,
            "sample_rate": self.sample_rate,
            "audio_format": self.audio_format
        }

        # Provider-specific configurations
        if self.provider == VoiceProvider.ELEVENLABS:
            return {
                **base_config,
                "voice_settings": {
                    "stability": 0.8,
                    "similarity_boost": 0.9,
                    "style": self.default_tone.value,
                    "use_speaker_boost": True
                },
                "pronunciation_dictionary": self.pronunciation_rules,
                "model_id": "eleven_monolingual_v1"
            }
        elif self.provider == VoiceProvider.GOOGLE_TTS:
            return {
                **base_config,
                "language_code": self.language,
                "name": self.voice_id,
                "ssml_gender": self.gender.value,
                "pitch": self.pitch,
                "speaking_rate": self.speech_rate,
                "volume_gain_db": self.volume * 10 - 10  # Convert to dB
            }
        elif self.provider == VoiceProvider.AZURE_SPEECH:
            return {
                **base_config,
                "voice_name": self.voice_id,
                "language": self.language,
                "style": self.default_tone.value,
                "role": "default",
                "prosody": {
                    "pitch": f"{int((self.pitch - 1) * 100)}%",
                    "rate": f"{int((self.speech_rate - 1) * 100)}%",
                    "volume": f"{int(self.volume * 100)}%"
                }
            }
        elif self.provider == VoiceProvider.AWS_POLLY:
            return {
                **base_config,
                "engine": "neural",
                "voice_id": self.voice_id,
                "language_code": self.language,
                "lexicon_names": [],
                "speech_mark_types": ["sentence", "word"],
                "output_format": self.audio_format.upper()
            }

        return base_config

    def to_firebase_dict(self) -> Dict[str, Any]:
        """Convert to Firebase-compatible dictionary"""
        return {
            "profile_id": self.profile_id,
            "user_id": self.user_id,
            "name": encrypt_sensitive_data(self.name),
            "description": self.description,
            "is_active": self.is_active,
            "is_default": self.is_default,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "provider": self.provider.value,
            "voice_id": self.voice_id,
            "gender": self.gender.value,
            "age": self.age.value,
            "language": self.language,
            "speech_rate": self.speech_rate,
            "pitch": self.pitch,
            "volume": self.volume,
            "emphasis": self.emphasis,
            "default_tone": self.default_tone.value,
            "supported_tones": [tone.value for tone in self.supported_tones],
            "emotion_strength": self.emotion_strength,
            "sample_rate": self.sample_rate,
            "audio_format": self.audio_format,
            "audio_quality": self.audio_quality,
            "pronunciation_rules": self.pronunciation_rules,
            "custom_intonations": self.custom_intonations,
            "pause_patterns": self.pause_patterns,
            "usage_count": self.usage_count,
            "total_usage_minutes": self.total_usage_minutes,
            "last_used": self.last_used.isoformat() if self.last_used else None,
            "user_rating": self.user_rating,
            "is_public": self.is_public,
            "shared_with_users": self.shared_with_users,
            "is_premium": self.is_premium
        }

    @classmethod
    def from_firebase_dict(cls, data: Dict[str, Any]) -> 'VoiceProfile':
        """Create VoiceProfile instance from Firebase dictionary"""
        # Decrypt sensitive fields
        decrypted_data = data.copy()
        if data.get("name"):
            decrypted_data["name"] = decrypt_sensitive_data(data["name"])

        # Convert enum values
        if "provider" in data:
            decrypted_data["provider"] = VoiceProvider(data["provider"])
        if "gender" in data:
            decrypted_data["gender"] = VoiceGender(data["gender"])
        if "age" in data:
            decrypted_data["age"] = VoiceAge(data["age"])
        if "default_tone" in data:
            decrypted_data["default_tone"] = EmotionalTone(data["default_tone"])
        if "supported_tones" in data:
            decrypted_data["supported_tones"] = [EmotionalTone(tone) for tone in data["supported_tones"]]

        # Convert ISO strings to datetime objects
        for field in ["created_at", "updated_at", "last_used"]:
            if data.get(field):
                decrypted_data[field] = datetime.fromisoformat(data[field].replace('Z', '+00:00'))

        return cls(**decrypted_data)

    async def save_to_firebase(self) -> bool:
        """Save voice profile to Firebase"""
        try:
            await firebase_service.create_voice_profile(self.to_firebase_dict())
            return True
        except Exception as e:
            print(f"Error saving voice profile to Firebase: {e}")
            return False

    @classmethod
    async def get_by_id(cls, profile_id: str) -> Optional['VoiceProfile']:
        """Get voice profile by ID from Firebase"""
        try:
            profile_data = await firebase_service.get_voice_profile(profile_id)
            if profile_data:
                return cls.from_firebase_dict(profile_data)
            return None
        except Exception as e:
            print(f"Error getting voice profile by ID: {e}")
            return None

    @classmethod
    async def get_user_profiles(cls, user_id: str) -> List['VoiceProfile']:
        """Get all voice profiles for a user"""
        try:
            profiles_data = await firebase_service.get_user_voice_profiles(user_id)
            return [cls.from_firebase_dict(data) for data in profiles_data]
        except Exception as e:
            print(f"Error getting user voice profiles: {e}")
            return []

    @classmethod
    async def get_user_default_profile(cls, user_id: str) -> Optional['VoiceProfile']:
        """Get user's default voice profile"""
        try:
            profiles_data = await firebase_service.get_user_voice_profiles(user_id)
            for profile_data in profiles_data:
                if profile_data.get("is_default"):
                    return cls.from_firebase_dict(profile_data)

            # If no default, return the first active profile
            for profile_data in profiles_data:
                if profile_data.get("is_active"):
                    return cls.from_firebase_dict(profile_data)

            return None
        except Exception as e:
            print(f"Error getting user default voice profile: {e}")
            return None

    async def update_in_firebase(self) -> bool:
        """Update voice profile in Firebase"""
        try:
            self.updated_at = datetime.now(timezone.utc)
            await firebase_service.update_voice_profile(self.profile_id, self.to_firebase_dict())
            return True
        except Exception as e:
            print(f"Error updating voice profile in Firebase: {e}")
            return False

    async def delete_from_firebase(self) -> bool:
        """Delete voice profile from Firebase"""
        try:
            await firebase_service.delete_voice_profile(self.profile_id)
            return True
        except Exception as e:
            print(f"Error deleting voice profile from Firebase: {e}")
            return False

    @classmethod
    async def get_public_profiles(cls, limit: int = 50) -> List['VoiceProfile']:
        """Get public voice profiles for discovery"""
        try:
            profiles_data = await firebase_service.get_public_voice_profiles(limit)
            return [cls.from_firebase_dict(data) for data in profiles_data]
        except Exception as e:
            print(f"Error getting public voice profiles: {e}")
            return []

    def __str__(self) -> str:
        """String representation"""
        return f"VoiceProfile(name='{self.name}', provider='{self.provider.value}', gender='{self.gender.value}')"

    def __repr__(self) -> str:
        """Detailed string representation"""
        return f"VoiceProfile(id='{self.profile_id}', name='{self.name}', user_id='{self.user_id}', provider='{self.provider.value}')"