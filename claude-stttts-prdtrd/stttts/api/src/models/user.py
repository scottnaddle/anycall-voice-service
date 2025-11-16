"""
User model for Anycall Voice Processing System

Handles user data, authentication, and preferences with senior-friendly
accessibility features and emergency contact management.
"""

import os
import uuid
from datetime import datetime, timezone
from typing import Dict, Optional, List, Any
from pydantic import BaseModel, Field, validator
import bcrypt
import re
from src.services.firebase_service import firebase_service
from src.middleware.encryption import encrypt_sensitive_data, decrypt_sensitive_data


class User(BaseModel):
    """User model with authentication, preferences, and accessibility settings"""

    # Basic user information
    user_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    email: str
    username: str = Field(..., min_length=2, max_length=50)
    full_name: Optional[str] = Field(None, max_length=100)
    phone_number: Optional[str] = None

    # Authentication
    password_hash: str
    is_active: bool = True
    is_verified: bool = False
    last_login: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    # Senior-specific accessibility preferences
    age_group: Optional[str] = Field(None, pattern="^(young|adult|senior)$")
    preferred_language: str = Field(default="ko", pattern="^(ko|en)$")
    voice_settings: Dict[str, Any] = Field(default_factory=dict)
    accessibility_settings: Dict[str, Any] = Field(default_factory=dict)

    # Emergency contacts
    emergency_contacts: List[Dict[str, Any]] = Field(default_factory=list)

    # Usage statistics
    total_conversations: int = 0
    total_minutes_spent: float = 0.0
    last_conversation_date: Optional[datetime] = None

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }
        use_enum_values = True

    @validator('username')
    def validate_username(cls, v):
        """Validate username format"""
        if not re.match(r'^[a-zA-Z0-9가-힣_]+$', v):
            raise ValueError('Username can only contain letters, numbers, underscores, and Korean characters')
        return v

    @validator('phone_number')
    def validate_phone_number(cls, v):
        """Validate Korean phone number format"""
        if v and not re.match(r'^01[016-9]-?\d{3,4}-?\d{4}$', v):
            raise ValueError('Invalid Korean phone number format')
        return v

    @validator('voice_settings')
    def validate_voice_settings(cls, v):
        """Validate voice settings structure"""
        defaults = {
            "speech_rate": 1.0,
            "volume": 0.8,
            "pitch": 1.0,
            "preferred_voice_id": None,
            "emotion_tone": "warm"
        }

        # Merge with defaults
        merged = {**defaults, **v}

        # Validate ranges
        if not 0.5 <= merged["speech_rate"] <= 2.0:
            raise ValueError("speech_rate must be between 0.5 and 2.0")
        if not 0.0 <= merged["volume"] <= 1.0:
            raise ValueError("volume must be between 0.0 and 1.0")
        if not 0.5 <= merged["pitch"] <= 2.0:
            raise ValueError("pitch must be between 0.5 and 2.0")

        return merged

    @validator('accessibility_settings')
    def validate_accessibility_settings(cls, v):
        """Validate accessibility settings for senior users"""
        defaults = {
            "font_size": "large",  # small, medium, large, extra_large
            "high_contrast": True,
            "voice_prompts": True,
            "auto_speak": True,
            "simplified_ui": True,
            "button_size": "large",  # small, medium, large
            "touch_sensitivity": "normal",  # low, normal, high
            "caption_display": True
        }

        # Merge with defaults
        merged = {**defaults, **v}

        # Validate enum values
        valid_font_sizes = ["small", "medium", "large", "extra_large"]
        valid_button_sizes = ["small", "medium", "large"]
        valid_sensitivity = ["low", "normal", "high"]

        if merged["font_size"] not in valid_font_sizes:
            raise ValueError(f"font_size must be one of {valid_font_sizes}")
        if merged["button_size"] not in valid_button_sizes:
            raise ValueError(f"button_size must be one of {valid_button_sizes}")
        if merged["touch_sensitivity"] not in valid_sensitivity:
            raise ValueError(f"touch_sensitivity must be one of {valid_sensitivity}")

        return merged

    @validator('emergency_contacts')
    def validate_emergency_contacts(cls, v):
        """Validate emergency contact information"""
        for contact in v:
            required_fields = ["name", "relationship", "phone_number"]
            for field in required_fields:
                if field not in contact or not contact[field]:
                    raise ValueError(f"Emergency contact missing required field: {field}")

            # Validate phone number format
            if not re.match(r'^01[016-9]-?\d{3,4}-?\d{4}$', contact["phone_number"]):
                raise ValueError(f"Invalid phone number for emergency contact: {contact['phone_number']}")

        return v

    @staticmethod
    def hash_password(password: str) -> str:
        """Hash password using bcrypt"""
        salt = bcrypt.gensalt()
        return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')

    def verify_password(self, password: str) -> bool:
        """Verify password against hash"""
        return bcrypt.checkpw(password.encode('utf-8'), self.password_hash.encode('utf-8'))

    def update_last_login(self):
        """Update last login timestamp"""
        self.last_login = datetime.now(timezone.utc)
        self.updated_at = datetime.now(timezone.utc)

    def update_conversation_stats(self, minutes_spent: float):
        """Update conversation usage statistics"""
        self.total_conversations += 1
        self.total_minutes_spent += minutes_spent
        self.last_conversation_date = datetime.now(timezone.utc)
        self.updated_at = datetime.now(timezone.utc)

    def add_emergency_contact(self, name: str, relationship: str, phone_number: str, is_primary: bool = False):
        """Add emergency contact with validation"""
        contact = {
            "contact_id": str(uuid.uuid4()),
            "name": encrypt_sensitive_data(name),
            "relationship": relationship,
            "phone_number": encrypt_sensitive_data(phone_number),
            "is_primary": is_primary,
            "created_at": datetime.now(timezone.utc).isoformat()
        }

        # If setting as primary, unset other primaries
        if is_primary:
            for existing_contact in self.emergency_contacts:
                existing_contact["is_primary"] = False

        self.emergency_contacts.append(contact)
        self.updated_at = datetime.now(timezone.utc)

    def remove_emergency_contact(self, contact_id: str):
        """Remove emergency contact by ID"""
        self.emergency_contacts = [
            contact for contact in self.emergency_contacts
            if contact.get("contact_id") != contact_id
        ]
        self.updated_at = datetime.now(timezone.utc)

    def get_primary_emergency_contact(self) -> Optional[Dict[str, Any]]:
        """Get primary emergency contact"""
        for contact in self.emergency_contacts:
            if contact.get("is_primary"):
                # Decrypt sensitive data for return
                decrypted_contact = contact.copy()
                decrypted_contact["name"] = decrypt_sensitive_data(contact["name"])
                decrypted_contact["phone_number"] = decrypt_sensitive_data(contact["phone_number"])
                return decrypted_contact
        return None

    def get_all_emergency_contacts(self) -> List[Dict[str, Any]]:
        """Get all emergency contacts with decrypted data"""
        decrypted_contacts = []
        for contact in self.emergency_contacts:
            decrypted_contact = contact.copy()
            decrypted_contact["name"] = decrypt_sensitive_data(contact["name"])
            decrypted_contact["phone_number"] = decrypt_sensitive_data(contact["phone_number"])
            decrypted_contacts.append(decrypted_contact)
        return decrypted_contacts

    def update_voice_settings(self, **kwargs):
        """Update voice settings with validation"""
        current_settings = self.voice_settings.copy()
        current_settings.update(kwargs)

        # Validate through the validator
        self.voice_settings = User.validate_voice_settings(current_settings)
        self.updated_at = datetime.now(timezone.utc)

    def update_accessibility_settings(self, **kwargs):
        """Update accessibility settings with validation"""
        current_settings = self.accessibility_settings.copy()
        current_settings.update(kwargs)

        # Validate through the validator
        self.accessibility_settings = User.validate_accessibility_settings(current_settings)
        self.updated_at = datetime.now(timezone.utc)

    def to_firebase_dict(self) -> Dict[str, Any]:
        """Convert to Firebase-compatible dictionary"""
        return {
            "user_id": self.user_id,
            "email": self.email,
            "username": self.username,
            "full_name": self.full_name,
            "phone_number": encrypt_sensitive_data(self.phone_number) if self.phone_number else None,
            "password_hash": self.password_hash,
            "is_active": self.is_active,
            "is_verified": self.is_verified,
            "last_login": self.last_login.isoformat() if self.last_login else None,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "age_group": self.age_group,
            "preferred_language": self.preferred_language,
            "voice_settings": self.voice_settings,
            "accessibility_settings": self.accessibility_settings,
            "emergency_contacts": self.emergency_contacts,
            "total_conversations": self.total_conversations,
            "total_minutes_spent": self.total_minutes_spent,
            "last_conversation_date": self.last_conversation_date.isoformat() if self.last_conversation_date else None
        }

    @classmethod
    def from_firebase_dict(cls, data: Dict[str, Any]) -> 'User':
        """Create User instance from Firebase dictionary"""
        # Decrypt sensitive fields
        decrypted_data = data.copy()
        if data.get("phone_number"):
            decrypted_data["phone_number"] = decrypt_sensitive_data(data["phone_number"])

        # Convert ISO strings to datetime objects
        for field in ["last_login", "created_at", "updated_at", "last_conversation_date"]:
            if data.get(field):
                decrypted_data[field] = datetime.fromisoformat(data[field].replace('Z', '+00:00'))

        return cls(**decrypted_data)

    async def save_to_firebase(self) -> bool:
        """Save user to Firebase"""
        try:
            await firebase_service.create_user(self.to_firebase_dict())
            return True
        except Exception as e:
            print(f"Error saving user to Firebase: {e}")
            return False

    @classmethod
    async def get_by_email(cls, email: str) -> Optional['User']:
        """Get user by email from Firebase"""
        try:
            user_data = await firebase_service.get_user_by_email(email)
            if user_data:
                return cls.from_firebase_dict(user_data)
            return None
        except Exception as e:
            print(f"Error getting user by email: {e}")
            return None

    @classmethod
    async def get_by_id(cls, user_id: str) -> Optional['User']:
        """Get user by ID from Firebase"""
        try:
            user_data = await firebase_service.get_user(user_id)
            if user_data:
                return cls.from_firebase_dict(user_data)
            return None
        except Exception as e:
            print(f"Error getting user by ID: {e}")
            return None

    async def update_in_firebase(self) -> bool:
        """Update user in Firebase"""
        try:
            self.updated_at = datetime.now(timezone.utc)
            await firebase_service.update_user(self.user_id, self.to_firebase_dict())
            return True
        except Exception as e:
            print(f"Error updating user in Firebase: {e}")
            return False

    async def delete_from_firebase(self) -> bool:
        """Delete user from Firebase"""
        try:
            await firebase_service.delete_user(self.user_id)
            return True
        except Exception as e:
            print(f"Error deleting user from Firebase: {e}")
            return False


class UserProfile(BaseModel):
    """Extended user profile for senior-specific features"""

    user_id: str
    birth_date: Optional[datetime] = None
    gender: Optional[str] = Field(None, pattern="^(male|female|other)$")
    location: Optional[str] = None
    health_conditions: List[str] = Field(default_factory=list)
    medications: List[Dict[str, Any]] = Field(default_factory=list)
    preferences: Dict[str, Any] = Field(default_factory=dict)
    family_connections: List[Dict[str, Any]] = Field(default_factory=list)

    # Senior care specific
    care_level: Optional[str] = Field(None, pattern="^(independent|assisted|full_care)$")
    medical_alerts: List[Dict[str, Any]] = Field(default_factory=list)
    daily_routine: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }

    def add_medication(self, name: str, dosage: str, frequency: str, time_of_day: List[str]):
        """Add medication reminder"""
        medication = {
            "medication_id": str(uuid.uuid4()),
            "name": encrypt_sensitive_data(name),
            "dosage": encrypt_sensitive_data(dosage),
            "frequency": frequency,
            "time_of_day": time_of_day,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "active": True
        }
        self.medications.append(medication)

    def add_medical_alert(self, condition: str, severity: str, notes: str):
        """Add medical alert"""
        alert = {
            "alert_id": str(uuid.uuid4()),
            "condition": encrypt_sensitive_data(condition),
            "severity": severity,  # low, medium, high, critical
            "notes": encrypt_sensitive_data(notes),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "active": True
        }
        self.medical_alerts.append(alert)

    def get_active_medications(self) -> List[Dict[str, Any]]:
        """Get list of active medications"""
        return [med for med in self.medications if med.get("active", True)]

    def get_critical_alerts(self) -> List[Dict[str, Any]]:
        """Get critical medical alerts"""
        return [alert for alert in self.medical_alerts
                if alert.get("severity") in ["high", "critical"] and alert.get("active", True)]