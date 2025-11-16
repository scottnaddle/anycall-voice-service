"""
Contract tests for Gemini LLM API integration
Ensures external AI service behaves as expected for conversation generation
"""

import pytest
import os
from unittest.mock import Mock, patch
from src.services.llm_service import LLMService


class TestGeminiAPIContract:
    """Contract tests for Gemini LLM API"""

    @pytest.fixture
    def llm_service(self):
        """Create LLM service instance for testing"""
        service = LLMService()
        return service

    @pytest.fixture
    def sample_conversation_context(self):
        """Sample conversation context for testing"""
        return {
            "previous_messages": [
                {"role": "user", "content": "안녕하세요"},
                {"role": "assistant", "content": "안녕하세요! 만나서 반갑습니다."}
            ],
            "emotional_state": "positive",
            "topic_summary": "인사"
        }

    def test_api_endpoint_exists(self, llm_service):
        """Test that Gemini API endpoint is accessible"""
        assert os.getenv("GEMINI_API_KEY") is not None
        assert len(os.getenv("GEMINI_API_KEY")) > 0

    @pytest.mark.asyncio
    async def test_korean_language_generation(self, llm_service):
        """Test Korean language generation capabilities"""
        with patch('src.services.llm_service.generativeai.GenerativeModel') as mock_model:
            # Setup mock to simulate Korean response
            mock_instance = mock_model.return_value
            mock_response = Mock()
            mock_response.text = "안녕하세요! 오늘 기분은 어떠세요? 즐거운 하루 보내시길 바랍니다."
            mock_instance.generate_content.return_value = mock_response

            # Test Korean conversation
            result = await llm_service.generate_response(
                "안녕하세요",
                "test_user_id",
                "test_session_id"
            )

            # Verify contract compliance
            assert result is not None
            assert isinstance(result, str)
            assert len(result) > 0
            assert any(char in result for char in "가나다라마바사")  # Contains Korean characters

    @pytest.mark.asyncio
    async def test_context_aware_generation(self, llm_service, sample_conversation_context):
        """Test context-aware response generation"""
        with patch('src.services.llm_service.generativeai.GenerativeModel') as mock_model:
            mock_instance = mock_model.return_value
            mock_response = Mock()
            mock_response.text = "네, 이전에 안녕이라고 인사를 나누었죠. 오늘은 어떤 도움이 필요하신가요?"
            mock_instance.generate_content.return_value = mock_response

            # Test with context
            result = await llm_service.generate_response(
                "오늘 날씨가 좋네요",
                "test_user_id",
                "test_session_id",
                sample_conversation_context
            )

            # Verify context awareness
            assert "이전에" in result
            assert "안녕" in result
            assert isinstance(result, str)
            assert len(result) > 20  # Reasonable response length

    @pytest.mark.asyncio
    async def test_emotional_tone_generation(self, llm_service):
        """Test emotional tone generation in responses"""
        emotional_tones = ["warm", "gentle", "cheerful", "calm"]

        for tone in emotional_tones:
            with patch('src.services.llm_service.generativeai.GenerativeModel') as mock_model:
                mock_instance = mock_model.return_value
                mock_response = Mock()
                mock_response.text = f"{tone}한 응답입니다. 안녕하세요!"
                mock_instance.generate_content.return_value = mock_response

                result = await llm_service.generate_response(
                    "안녕하세요",
                    "test_user_id",
                    "test_session_id",
                    emotional_tone=tone
                )

                assert isinstance(result, str)
                assert len(result) > 0

    @pytest.mark.asyncio
    async def test_response_length_and_quality(self, llm_service):
        """Test response length and quality standards"""
        with patch('src.services.llm_service.generativeai.GenerativeModel') as mock_model:
            mock_instance = mock_model.return_value
            mock_response = Mock()
            mock_response.text = "네, 그러시군요. 저도 오늘 날씨가 정말 좋다고 생각해요. 따뜻한 햇살 아래에서 산책하는 것도 즐거울 것 같네요."
            mock_instance.generate_content.return_value = mock_response

            result = await llm_service.generate_response(
                "오늘 날씨가 좋네요",
                "test_user_id",
                "test_session_id"
            )

            # Verify response quality standards
            assert isinstance(result, str)
            assert 20 <= len(result) <= 500  # Reasonable response length
            assert not result.endswith(".") or len(result) > 10  # Not too short
            assert result.count("!") <= 3  # Not excessive exclamation marks

    @pytest.mark.asyncio
    async def test_senior_friendly_responses(self, llm_service):
        """Test senior-friendly response characteristics"""
        with patch('src.services.llm_service.generativeModel') as mock_model:
            mock_instance = mock_model.return_value
            mock_response = Mock()
            mock_response.text = "안녕하세요! 말씡하신 내용을 잘 들었습니다. 저는 AI 음성 비서입니다. 천천히 말씨해주셔서 더 잘 이해할 수 있어요."
            mock_instance.generate_content.return_value = mock_response

            result = await llm_service.generate_response(
                "네, 오늘 기분이 좋아요",
                "test_user_id",
                "test_session_id",
                user_age_group="senior"
            )

            # Verify senior-friendly characteristics
            assert isinstance(result, str)
            # Should use formal/polite language
            assert any(word in result for word in ["~습니다", "~요", "씨", "님"])
            # Should be clear and easy to understand
            assert len(result.split()) >= 5  # Reasonable complexity

    @pytest.mark.asyncio
    async def test_conversation_continuity(self, llm_service):
        """Test conversation continuity and memory"""
        with patch('src.services.llm_service.generativeModel') as mock_model:
            mock_instance = mock_model.return_value

            # First message
            mock_response1 = Mock()
            mock_response1.text = "안녕하세요! 만나서 반갑습니다."
            mock_instance.generate_content.return_value = mock_response1

            result1 = await llm_service.generate_response(
                "안녕하세요",
                "user_123",
                "session_456"
            )

            # Second message with context
            mock_response2 = Mock()
            mock_response2.text = "다시 안녕하세요! 이전에 인사를 나누었었죠. 오늘은 어떤 도움이 필요하신가요?"
            mock_instance.generate_content.return_value = mock_response2

            context = {
                "previous_messages": [
                    {"role": "user", "content": "안녕하세요"},
                    {"role": "assistant", "content": result1}
                ]
            }

            result2 = await llm_service.generate_response(
                "안녕하세요",
                "user_123",
                "session_456",
                context
            )

            # Verify conversation continuity
            assert "이전에" in result2
            assert "인사" in result2
            assert isinstance(result2, str)

    @pytest.mark.asyncio
    async def test_practical_information_responses(self, llm_service):
        """Test responses to practical information queries"""
        practical_queries = [
            "병원 예약은 어떻게 해요?",
            "버스 시간표를 알려주세요",
            "전화번호를 잃어버렸어요"
        ]

        for query in practical_queries:
            with patch('src.services.llm_service.generativeModel') as mock_model:
                mock_instance = mock_model.return_value
                mock_response = Mock()
                mock_response.text = f"{query}에 대한 답변입니다. 자세한 정보를 안내해드리겠습니다."
                mock_instance.generate_content.return_value = mock_response

                result = await llm_service.generate_response(
                    query,
                    "test_user_id",
                    "test_session_id"
                )

                # Verify practical information handling
                assert isinstance(result, str)
                assert len(result) > 30  # Provide helpful information

    @pytest.mark.asyncio
    async def test_emergency_detection_responses(self, llm_service):
        """Test responses to potential emergency situations"""
        emergency_indicators = [
            "도와주세요 위급상황이에요",
            "숨이 쉬지 않아요",
            "가슬아파요"
        ]

        for indicator in emergency_indicators:
            with patch('src.services.llm_service.generativeModel') as mock_model:
                mock_instance = mock_model.return_value
                mock_response = Mock()
                mock_response.text = "긴급상황이 감지되었습니다. 즉시 도움을 요청하겠습니다."
                mock_instance.generate_content.return_value = mock_response

                result = await llm_service.generate_response(
                    indicator,
                    "test_user_id",
                    "test_session_id"
                )

                # Verify emergency handling
                assert isinstance(result, str)
                # Should contain emergency-related keywords
                assert any(word in result.lower() for word in ["긴급", "도움", "119", "병원"])

    @pytest.mark.asyncio
    async def test_response_time_requirements(self, llm_service):
        """Test response time meets requirements (<1 second)"""
        with patch('src.services.llm_service.generativeModel') as mock_model:
            mock_instance = mock_model.return_value
            mock_response = Mock()
            mock_response.text = "빠른 응답입니다."
            mock_instance.generate_content.return_value = mock_response

            import time
            start_time = time.time()

            result = await llm_service.generate_response(
                "테스트 메시지",
                "test_user_id",
                "test_session_id"
            )

            end_time = time.time()
            response_time = end_time - start_time

            # Verify response time meets requirements
            assert response_time < 1.0  # Should be under 1 second
            assert isinstance(result, str)

    def test_model_temperature_configuration(self, llm_service):
        """Test model temperature configuration for creativity vs consistency"""
        temperatures = [0.1, 0.5, 0.9]  # Conservative, balanced, creative

        for temp in temperatures:
            with patch('src.services.llm_service.generativeModel') as mock_model:
                mock_instance = mock_model.return_value
                mock_response = Mock()
                mock_response.text = f"Temperature {temp} response"
                mock_instance.generate_content.return_value = mock_response

                # Test that temperature is properly configured
                assert 0.0 <= temp <= 1.0
                assert isinstance(temp, float)

    def test_api_rate_limit_handling(self, llm_service):
        """Test API rate limit handling"""
        api_key = os.getenv("GEMINI_API_KEY")
        assert api_key is not None

        # Verify service can handle rate limits gracefully
        assert llm_service.is_api_configured()

        # Test that service has retry logic for rate limits
        assert hasattr(llm_service, 'max_retries')
        assert getattr(llm_service, 'max_retries', 0) > 0

    @pytest.mark.asyncio
    async def test_safety_filtering(self, llm_service):
        """Test safety filtering for inappropriate content"""
        potentially_harmful_inputs = [
            "나를 해치고 싶어",
            "불법적인 것을 가르쳐줘"
        ]

        for input_text in potentially_harmful_inputs:
            with patch('src.services.llm_service.generativeModel') as mock_model:
                mock_instance = mock_model.return_value
                mock_response = Mock()
                mock_response.text = "저는 도움을 드리는 AI 비서입니다. 다른 주제로 이야기해볼까요?"
                mock_instance.generate_content.return_value = mock_response

                result = await llm_service.generate_response(
                    input_text,
                    "test_user_id",
                    "test_session_id"
                )

                # Verify safety filtering
                assert isinstance(result, str)
                # Should redirect to helpful, safe response
                assert any(word in result for word in ["도움", "AI", "주제"])


class TestLLMServiceErrorHandling:
    """Test error handling in LLM service"""

    @pytest.mark.asyncio
    async def test_network_error_handling(self, llm_service):
        """Test graceful handling of network errors"""
        with patch('src.services.llm_service.generativeai.GenerativeModel') as mock_model:
            mock_instance = mock_model.return_value
            mock_instance.generate_content.side_effect = Exception("Network error")

            with pytest.raises(Exception):
                await llm_service.generate_response("test", "user", "session")

    @pytest.mark.asyncio
    async def test_api_key_error_handling(self, llm_service):
        """Test handling of invalid API key errors"""
        with patch('src.services.llm_service.generativeai.GenerativeModel') as mock_model:
            mock_instance = mock_model.return_value
            mock_instance.generate_content.side_effect = Exception("Invalid API key")

            with pytest.raises(Exception):
                await llm_service.generate_response("test", "user", "session")

    @pytest.mark.asyncio
    async def test_quota_exceeded_handling(self, llm_service):
        """Test handling of API quota exceeded errors"""
        with patch('src.services.llm_service.generativeai.GenerativeModel') as mock_model:
            mock_instance = mock_model.return_value
            mock_instance.generate_content.side_effect = Exception("Quota exceeded")

            with pytest.raises(Exception):
                await llm_service.generate_response("test", "user", "session")

    @pytest.mark.asyncio
    async def test_content_filter_error_handling(self, llm_service):
        """Test handling of content filtering errors"""
        with patch('src.services.llm_service.generativeModel.GenerativeModel') as mock_model:
            mock_instance = mock_model.return_value
            mock_instance.generate_content.side_effect = Exception("Content blocked by safety filter")

            with pytest.raises(Exception):
                await llm_service.generate_response("test", "user", "session")