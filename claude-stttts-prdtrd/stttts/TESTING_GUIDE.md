# Anycall Voice Processing System - Testing Guide

이 가이드는 Anycall 음성 처리 시스템의 백엔드와 안드로이드 앱을 연동하여 테스트하는 방법을 설명합니다.

## 🚀 빠른 시작

### 1. 백엔드 서버 시작

```bash
# 프로젝트 루트 디렉토리에서 실행
./run_backend.sh
```

서버가 성공적으로 시작되면 다음 URL에서 접근할 수 있습니다:
- **API 서버**: http://localhost:8000
- **API 문서**: http://localhost:8000/docs
- **상태 확인**: http://localhost:8000/api/v1/health

### 2. 안드로이드 앱 실행

1. Android Studio에서 프로젝트 열기
2. 안드로이드 에뮬레이터 또는 실제 기기 연결
3. 앱 빌드 및 실행

## 🔧 설정 확인

### 백엔드 환경 변수

`.env` 파일에서 다음 설정을 확인하세요:

```bash
# Mock 서비스 활성화 (테스트용)
USE_MOCK_SERVICES=true
MOCK_STT_RESPONSES=true
MOCK_LLM_RESPONSES=true
MOCK_TTS_RESPONSES=true

# 개발 모드
DEBUG=true
DEVELOPMENT_MODE=true
API_HOST=0.0.0.0
API_PORT=8000

# 안드로이드 테스트 설정
ALLOW_ANDROID_EMULATOR=true
CORS_ORIGINS=http://localhost:3000,http://localhost:8080,http://10.0.2.2:8000
```

### 안드로이드 네트워크 설정

`ApiService.kt`에서 백엔드 URL을 확인하세요:

```kotlin
private val baseUrl = "http://10.0.2.2:8000" // Android emulator localhost
```

## 🧪 테스트 시나리오

### 1. 기본 음성 대화 테스트

1. **앱 시작**: 음성 대화 화면으로 이동
2. **마이크 버튼**: 눌러서 음성 녹음 시작
3. **음성 입력**: "안녕하세요" 또는 다른 한국어 문구 말하기
4. **처리 확인**: 백엔드에서 음성 인식 및 AI 응답 생성
5. **결과 확인**: 인식된 텍스트와 AI 응답 확인
6. **음성 재생**: 생성된 음성 재생 버튼 누르기

### 2. API 엔드포인트 테스트

#### Speech-to-Text (STT)
```bash
# 테스트용 오디오 파일 업로드
curl -X POST "http://localhost:8000/api/v1/stt/transcribe" \
  -H "Content-Type: multipart/form-data" \
  -F "file=@test_audio.wav" \
  -F 'request={
    "audio_format": "wav",
    "language_code": "ko-KR",
    "enable_automatic_punctuation": true
  }'
```

#### Chat (LLM)
```bash
# AI 응답 생성 테스트
curl -X POST "http://localhost:8000/api/v1/chat/message" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "안녕하세요 오늘 기분은 어떠세요?",
    "user_id": "test_user",
    "emotional_tone": "warm",
    "language": "ko"
  }'
```

#### Text-to-Speech (TTS)
```bash
# 음성 합성 테스트
curl -X POST "http://localhost:8000/api/v1/tts/synthesize" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "안녕하세요! 만나서 반갑습니다.",
    "user_id": "test_user",
    "emotional_tone": "warm",
    "language": "ko"
  }'
```

### 3. 건강 상태 확인

```bash
# 전체 시스템 상태 확인
curl "http://localhost:8000/api/v1/health"

# 개별 서비스 상태 확인
curl "http://localhost:8000/api/v1/stt/health"
curl "http://localhost:8000/api/v1/chat/health"
curl "http://localhost:8000/api/v1/tts/health"
```

## 🐛 문제 해결

### 백엔드 연결 문제

1. **방화벽 확인**: 8000번 포트가 열려 있는지 확인
2. **CORS 설정**: 안드로이드 에뮬레이터 IP가 허용 목록에 있는지 확인
3. **Mock 모드**: API 키 없이 테스트하려면 Mock 모드가 활성화되어 있는지 확인

### 안드로이드 권한 문제

1. **마이크 권한**: `RECORD_AUDIO` 권한이 허용되어 있는지 확인
2. **네트워크 권한**: `INTERNET` 권한이 있는지 확인
3. **에뮬레이터 설정**: 안드로이드 에뮬레이터의 네트워크 연결 확인

### 음성 처리 문제

1. **Mock 서비스**: 개발 중에는 Mock 서비스가 정상적으로 작동하는지 확인
2. **로그 확인**: 백엔드 로그에서 오류 메시지 확인
3. **API 응답**: 각 API 엔드포인트가 올바른 응답을 반환하는지 확인

## 📊 테스트 결과 예상

### 성공적인 테스트의 경우:

1. **백엔드 상태**: 모든 서비스가 "healthy" 상태
2. **음성 인식**: 한국어 텍스트가 정확하게 인식됨
3. **AI 응답**: 자연스러운 한국어 응답 생성
4. **음성 합성**: 생성된 텍스트를 자연스러운 음성으로 변환
5. **대화 흐름**: 전체 음성-음성 대화가 원활하게 진행

### Mock 모드 동작:

- **STT**: "안녕하세요 오늘 기분은 어떠세요" 와 같은 미리 정의된 응답
- **LLM**: 상황에 맞는 적절한 한국어 응답
- **TTS**: 2초 길이의 샘플 오디오 데이터 생성

## 📝 로그 확인

### 백엔드 로그:
```bash
# 서버 실행 중 로그 확인
tail -f api/logs/anycall.log

# 특정 서비스 로그 확인
grep "STT\|LLM\|TTS" api/logs/anycall.log
```

### 안드로이드 로그:
```bash
# Logcat에서 앱 로그 확인
adb logcat -s Anycall
```

## 🔄 개발 흐름

1. **Mock 모드로 개발**: API 키 없이 기능 개발
2. **실제 API 연동**: 실제 API 키로 테스트
3. **성능 최적화**: <200ms 응답 시간 목표 달성
4. **사용자 테스트**: 실제 사용자(시니어) 피드백 수집

## 📞 지원

테스트 중 문제가 발생하면 다음을 확인하세요:

1. [이슈 트래커](https://github.com/your-repo/issues)에서 비슷한 문제 검색
2. 개발자에게 로그와 재현 단계 제공
3. Mock 모드에서의 동작과 실제 API 모드에서의 동작 비교

---

**중요**: 이 테스트 가이드는 개발 환경용입니다. 프로덕션 환경에서는 실제 API 키와 보안 설정이 필요합니다.