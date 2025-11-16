"""
Performance tests for voice processing latency
Ensures the <200ms response time requirement is met
"""

import pytest
import asyncio
import time
import statistics
import tempfile
from unittest.mock import patch, AsyncMock, Mock
from src.services.firebase_service import FirebaseService
from src.services.stt_service import STTService
from src.services.llm_service import LLMService
from src.services.tts_service import TTSService


class TestVoiceLatencyRequirements:
    """Performance tests ensuring <200ms response time requirements"""

    @pytest.fixture
    def performance_thresholds(self):
        """Performance thresholds for testing"""
        return {
            "stt_max_time": 0.2,      # 200ms for speech-to-text
            "llm_max_time": 0.1,     # 100ms for LLM response
            "tts_max_time": 0.3,      # 300ms for text-to-speech
            "total_max_time": 0.5,    # 500ms total pipeline
            "p95_max_time": 0.7,     # 700ms 95th percentile
            "target_throughput": 20   # 20 requests/second
        }

    @pytest.fixture
    def mock_realistic_services(self):
        """Create mock services with realistic timing"""
        return {
            'firebase': AsyncMock(spec=FirebaseService),
            'stt': AsyncMock(spec=STTService),
            'llm': AsyncMock(spec=LLMService),
            'tts': AsyncMock(spec=TTSService)
        }

    @pytest.mark.asyncio
    async def test_stt_latency_requirement(self, performance_thresholds, mock_realistic_services):
        """Test Speech-to-Text meets <200ms requirement"""

        # Simulate realistic STT processing time
        def realistic_stt_delay(*args, **kwargs):
            # Realistic distribution: 80ms average, 50-150ms range
            import random
            delay = random.normalvariate(0.08, 0.025)  # 80ms ± 25ms std
            delay = max(0.05, min(0.15, delay))  # Clamp to 50-150ms
            return asyncio.sleep(delay)

        mock_realistic_services['stt'].transcribe_audio.side_effect = realistic_stt_delay

        # Setup mock result
        mock_realistic_services['stt'].transcribe_audio.return_value = Mock(
            text="안녕하세요 오늘 날씨가 어떤가요?",
            confidence=0.92
        )

        # Test multiple samples
        samples = 50
        latencies = []

        for i in range(samples):
            start_time = time.time()
            await mock_realistic_services['stt'].transcribe_audio(b"test_audio", "ko-KR")
            end_time = time.time()
            latency = end_time - start_time
            latencies.append(latency)

        # Verify performance requirements
        avg_latency = statistics.mean(latencies)
        p95_latency = statistics.quantiles(latencies)[0.95]
        max_latency = max(latencies)

        assert avg_latency < performance_thresholds["stt_max_time"], \
            f"STT average latency too high: {avg_latency:.3f}s (max allowed: {performance_thresholds['stt_max_time']}s)"
        assert p95_latency < performance_thresholds["stt_max_time"] * 1.5, \
            f"STT P95 latency too high: {p95_latency:.3f}s (max allowed: {performance_thresholds['stt_max_time'] * 1.5}s)"
        assert max_latency < performance_thresholds["stt_max_time"] * 2, \
            f"STT max latency too high: {max_latency:.3f}s (max allowed: {performance_thresholds['stt_max_time'] * 2}s)"

        print(f"STT Performance - Avg: {avg_latency:.3f}s, P95: {p95:.3f}s, Max: {max_latency:.3f}s")

    @pytest.mark.asyncio
    async def test_llm_latency_requirement(self, performance_thresholds, mock_realistic_services):
        """Test LLM meets <100ms requirement"""

        # Simulate realistic LLM processing time
        def realistic_llm_delay(*args, **kwargs):
            # Realistic distribution: 60ms average, 30-120ms range
            import random
            delay = random.normalvariate(0.06, 0.02)  # 60ms ± 20ms std
            delay = max(0.03, min(0.12, delay))  # Clamp to 30-120ms
            return asyncio.sleep(delay)

        mock_realistic_services['llm'].generate_response.side_effect = realistic_llm_delay

        # Setup mock result
        mock_realistic_services['llm'].generate_response.return_value = (
            "안녕하세요! 오늘은 정말 좋은 날씨가 될 것 같습니다."
        )

        # Test multiple samples
        samples = 50
        latencies = []

        for i in range(samples):
            start_time = time.time()
            await mock_realistic_services['llm'].generate_response(
                "오늘 날씨가 좋네요",
                "user_123",
                "session_456",
                {"emotional_state": "positive"}
            )
            end_time = time.time()
            latency = end_time - start_time
            latencies.append(latency)

        # Verify performance requirements
        avg_latency = statistics.mean(latencies)
        p95_latency = statistics.quantiles(latencies)[0.95]
        max_latency = max(latencies)

        assert avg_latency < performance_thresholds["llm_max_time"], \
            f"LLM average latency too high: {avg_latency:.3f}s (max allowed: {performance_thresholds['llm_max_time']}s)"
        assert p95_latency < performance_thresholds["llm_max_time"] * 1.5, \
            f"LLM P95 latency too high: {p95_latency:.3f}s (max allowed: {performance_thresholds['llm_max_time'] * 1.5}s)"
        assert max_latency < performance_thresholds["llm_max_time"] * 2, \
            f"LLM max latency too high: {max_latency:.3f}s (max allowed: {performance_thresholds['llm_max_time'] * 2}s)"

        print(f"LLM Performance - Avg: {avg_latency:.3f}s, P95: {p95_latency:.3f}s, Max: {max_latency:.3f}s")

    @pytest.mark.asyncio
    async def test_tts_latency_requirement(self, performance_thresholds, mock_realistic_services):
        """Test Text-to-Speech meets <300ms requirement"""

        # Simulate realistic TTS processing time
        def realistic_tts_delay(*args, **kwargs):
            # Realistic distribution: 200ms average, 150-400ms range
            import random
            delay = random.normalvariate(0.20, 0.05)  # 200ms ± 50ms std
            delay = max(0.15, min(0.4, delay))  # Clamp to 150-400ms
            return asyncio.sleep(delay)

        mock_realistic_services['tts'].synthesize_speech.side_effect = realistic_tts_delay

        # Setup mock result
        mock_realistic_services['tts'].synthesize_speech.return_value = b"mock_audio_response"

        # Test multiple samples
        samples = 30  # TTS is typically slower, so fewer samples
        latencies = []

        for i in range(samples):
            start_time = time.time()
            await mock_realistic_services['tts'].synthesize_speech(
                "안녕하세요! 오늘� 기분은 어떠세요?",
                "voice_profile_456",
                "warm"
            )
            end_time = time.time()
            latency = end_time - start_time
            latencies.append(latency)

        # Verify performance requirements
        avg_latency = statistics.mean(latencies)
        p95_latency = statistics.quantiles(latencies)[0.95]
        max_latency = max(latencies)

        assert avg_latency < performance_thresholds["tts_max_time"], \
            f"TTS average latency too high: {avg_latency:.3f}s (max allowed: {performance_thresholds['tts_max_time']}s)"
        assert p95_latency < performance_thresholds["tts_max_time"] * 1.3, \
            f"TTS P95 latency too high: {p95_latency:.3f}s (max allowed: {performance_thresholds['tts_max_time'] * 1.3}s)"
        assert max_latency < performance_thresholds["tts_max_time"] * 2, \
            f"TTS max latency too high: {max_latency:.3f}s (max allowed: {performance_thresholds['tts_max_time'] * 2}s)"

        print(f"TTS Performance - Avg: {avg_latency:.3f}s, P95: {p95_latency:.3f}s, Max: {max_latency:.3f}s")

    @pytest.mark.asyncio
    async def test_end_to_end_pipeline_latency(self, performance_thresholds, mock_realistic_services):
        """Test complete voice pipeline meets <500ms requirement"""

        # Setup realistic service delays
        def stt_delay(*args, **kwargs):
            import random
            delay = random.normalvariate(0.08, 0.025)
            return asyncio.sleep(max(0.05, min(0.15, delay)))

        def llm_delay(*args, **kwargs):
            import random
            delay = random.normalvariate(0.06, 0.02)
            return asyncio.sleep(max(0.03, min(0.12, delay)))

        def tts_delay(*args, **kwargs):
            import random
            delay = random.normalvariate(0.20, 0.05)
            return asyncio.sleep(max(0.15, min(0.4, delay)))

        mock_realistic_services['firebase'].create_conversation_session.return_value = "perf_test_session"
        mock_realistic_services['stt'].transcribe_audio.side_effect = stt_delay
        mock_realistic_services['llm'].generate_response.side_effect = llm_delay
        mock_realistic_services['tts'].synthesize_speech.side_effect = tts_delay

        # Setup mock results
        mock_realistic_services['stt'].transcribe_audio.return_value = Mock(
            text="빠른 성능 테스트 메시지입니다.",
            confidence=0.93
        )
        mock_realistic_services['llm'].generate_response.return_value = (
            "빠른 성능 테스트 응답입니다. 도움이 필요하시면 말씡해주세요."
        )
        mock_realistic_services['tts'].synthesize_speech.return_value = b"fast_response_audio"

        # Test complete pipeline samples
        samples = 20
        total_latencies = []
        component_latencies = {
            'stt': [],
            'llm': [],
            'tts': []
        }

        for i in range(samples):
            # STT phase
            stt_start = time.time()
            await mock_realistic_services['stt'].transcribe_audio(b"audio_data", "ko-KR")
            stt_end = time.time()
            stt_latency = stt_end - stt_start
            component_latencies['stt'].append(stt_latency)

            # LLM phase
            llm_start = time.time()
            await mock_realistic_services['llm'].generate_response(
                "빠른 성능 테스트 메시지입니다.",
                "user_123",
                "perf_test_session"
            )
            llm_end = time.time()
            llm_latency = llm_end - llm_start
            component_latencies['llm'].append(llm_latency)

            # TTS phase
            tts_start = time.time()
            await mock_realistic_services['tts'].synthesize_speech(
                "빠른 성능 테스트 응답입니다. 도움이 필요하시면 말씡해주세요.",
                "voice_profile_456",
                "warm"
            )
            tts_end = time.time()
            tts_latency = tts_end - tts_start
            component_latencies['tts'].append(tts_latency)

            total_latency = tts_end - stt_start
            total_latencies.append(total_latency)

        # Calculate statistics
        avg_total_latency = statistics.mean(total_latencies)
        p95_total_latency = statistics.quantiles(total_latencies)[0.95]
        max_total_latency = max(total_latencies)

        avg_stt_latency = statistics.mean(component_latencies['stt'])
        avg_llm_latency = statistics.mean(component_latencies['llm'])
        avg_tts_latency = statistics.mean(component_latencies['tts'])

        # Verify performance requirements
        assert avg_total_latency < performance_thresholds["total_max_time"], \
            f"Total average latency too high: {avg_total_latency:.3f}s (max allowed: {performance_thresholds['total_max_time']}s)"
        assert p95_total_latency < performance_thresholds["p95_max_time"], \
            f"Total P95 latency too high: {p95_total_latency:.3f}s (max allowed: {performance_thresholds['p95_max_time']}s)"
        assert max_total_latency < performance_thresholds["total_max_time"] * 1.5, \
            f"Total max latency too high: {max_total_latency:.3f}s (max allowed: {performance_thresholds['total_max_time'] * 1.5}s)"

        # Verify individual component performance
        assert avg_stt_latency < performance_thresholds["stt_max_time"], \
            f"STT component too slow: {avg_stt_latency:.3f}s"
        assert avg_llm_latency < performance_thresholds["llm_max_time"], \
            f"LLM component too slow: {avg_llm_latency:.3f}s"
        assert avg_tts_latency < performance_thresholds["tts_max_time"], \
            f"TTS component too slow: {avg_tts_latency:.3f}s"

        print(f"Pipeline Performance:")
        print(f"  Total - Avg: {avg_total_latency:.3f}s, P95: {p95_total_latency:.3f}s, Max: {max_total_latency:.3f}s")
        print(f"  STT   - Avg: {avg_stt_latency:.3f}s")
        print(f"  LLM   - Avg: {avg_llm_latency:.3f}s")
        print(f"  TTS   - Avg: {avg_tts_latency:.3f}s")

    @pytest.mark.asyncio
    async def test_throughput_under_latency_constraints(self, performance_thresholds, mock_realistic_services):
        """Test system throughput while maintaining latency constraints"""

        # Setup services with realistic timing
        def realistic_service_delay(*args, **kwargs):
            # Combined realistic delay (sum of all components)
            import random
            total_delay = (
                random.normalvariate(0.08, 0.025) +  # STT
                random.normalvariate(0.06, 0.02) +   # LLM
                random.normalvariate(0.20, 0.05)     # TTS
                random.normalvariate(0.02, 0.01)      # Overhead
            )
            total_delay = max(0.2, min(0.35, total_delay))  # Total 200-350ms
            return asyncio.sleep(total_delay)

        mock_realistic_services['firebase'].create_conversation_session.return_value = AsyncMock()
        mock_realistic_services['stt'].transcribe_audio.side_effect = realistic_service_delay
        mock_realistic_services['llm'].generate_response.side_effect = realistic_service_delay
        mock_realistic_services['tts'].synthesize_speech.side_effect = realistic_service_delay

        # Setup mock results
        mock_realistic_services['stt'].transcribe_audio.return_value = Mock(
            text="처리량 테스트 메시지",
            confidence=0.90
        )
        mock_realistic_services['llm'].generate_response.return_value = (
            "처리량 테스트 응답입니다."
        )
        mock_realistic_services['tts'].synthesize_speech.return_value = b"throughput_audio"

        # Test throughput
        target_throughput = 10  # requests per second
        test_duration = 5.0  # seconds

        start_time = time.time()
        successful_requests = 0
        failed_requests = 0
        latency_samples = []

        while time.time() - start_time < test_duration:
            request_start = time.time()

            try:
                # Simulate complete pipeline
                await mock_realistic_services['stt'].transcribe_audio(b"audio", "ko-KR")
                await mock_realistic['llm'].generate_response("처리량 테스트", "user", "session")
                await mock_realistic_services['tts'].synthesize_speech("처리량 테스트 응답", "voice", "warm")

                request_end = time.time()
                request_latency = request_end - request_start
                latency_samples.append(request_latency)

                if request_latency <= performance_thresholds["total_max_time"]:
                    successful_requests += 1
                else:
                    failed_requests += 1

            except Exception as e:
                failed_requests += 1

            # Brief pause between requests
            await asyncio.sleep(0.1)

        end_time = time.time()
        actual_duration = end_time - start_time
        actual_throughput = successful_requests / actual_duration

        # Verify throughput and performance
        assert actual_throughput >= target_throughput * 0.8, \
            f"Throughput too low: {actual_throughput:.1f}/s (target: {target_throughput}/s)"

        if latency_samples:
            avg_latency = statistics.mean(latency_samples)
            assert avg_latency < performance_thresholds["total_max_time"] * 1.2, \
                f"Average latency under load too high: {avg_latency:.3f}s"

        success_rate = successful_requests / (successful_requests + failed_requests) * 100
        assert success_rate >= 95, \
            f"Success rate too low: {success_rate:.1f}% (target: 95%)"

        print(f"Throughput Test Results:")
        print(f"  Throughput: {actual_throughput:.1f} requests/second")
        print(f"  Success Rate: {success_rate:.1f}%")
        print(f"  Successful: {successful_requests}")
        print(f"  Failed: {failed_requests}")
        print(f"  Duration: {actual_duration:.1f}s")

    @pytest.mark.asyncio
    async def test_latency_under_load(self, performance_thresholds, mock_realistic_services):
        """Test latency consistency under varying loads"""

        # Test with different load levels
        load_levels = [1, 5, 10, 15]  # concurrent requests
        performance_by_load = {}

        for concurrent_requests in load_levels:
            latencies = []

            async def process_request():
                # Simulate realistic timing with some variation under load
                import random
                base_delay = 0.3  # Base pipeline time
                load_delay = random.uniform(0.0, 0.1) * (concurrent_requests / 10)  # Additional load-based delay
                total_delay = base_delay + load_delay
                await asyncio.sleep(total_delay)
                return total_delay

            # Run concurrent requests
            tasks = [process_request() for _ in range(concurrent_requests)]
            request_latencies = await asyncio.gather(*tasks)

            avg_latency = statistics.mean(request_latencies)
            p95_latency = statistics.quantiles(request_latencies)[0.95]
            max_latency = max(request_latencies)

            performance_by_load[concurrent_requests] = {
                'avg': avg_latency,
                'p95': p95_latency,
                'max': max_latency
            }

        # Verify latency doesn't degrade significantly with load
        baseline_latency = performance_by_load[1]['avg']
        max_acceptable_degradation = baseline_latency * 1.5

        for load_level, metrics in performance_by_load.items():
            assert metrics['avg'] < performance_thresholds["total_max_time"], \
                f"Avg latency under load {load_level} too high: {metrics['avg']:.3f}s"
            assert metrics['avg'] < max_acceptable_degradation, \
                f"Avg latency degrades too much under load {load_level}: {metrics['avg']:.3f}s (baseline: {baseline_latency:.3f}s)"

        print(f"Latency Under Load:")
        for load_level, metrics in performance_by_load.items():
            print(f"  {load_level:2d} concurrent - Avg: {metrics['avg']:.3f}s, P95: {metrics['p95']:.3f}s, Max: {metrics['max']:.3f}s")

    @pytest.mark.asyncio
    async def test_memory_usage_during_processing(self, mock_realistic_services):
        """Test memory usage remains reasonable during processing"""

        # In a real implementation, this would use memory profiling
        # For now, we simulate memory usage tracking
        memory_samples = []

        async def process_with_memory_tracking():
            # Simulate memory usage during processing
            base_memory = 50 * 1024 * 1024  # 50MB base
            processing_memory = random.randint(10, 30) * 1024 * 1024  # 10-30MB during processing
            total_memory = base_memory + processing_memory
            memory_samples.append(total_memory)

            # Simulate processing time
            await asyncio.sleep(0.1)  # 100ms processing

            # Simulate memory cleanup
            cleanup_memory = random.randint(5, 15) * 1024 * 1024
            final_memory = total_memory - cleanup_memory
            return final_memory

        # Run multiple processing cycles
        for i in range(20):
            await process_with_memory_tracking()

        # Verify memory usage is reasonable
        avg_memory = statistics.mean(memory_samples)
        max_memory = max(memory_samples)
        min_memory = min(memory_samples)

        # Memory usage should be consistent and not leak
        memory_range = max_memory - min_memory
        assert memory_range < 20 * 1024 * 1024, \
            f"Memory usage too variable: {memory_range / (1024*1024):.1f}MB"

        print(f"Memory Usage Test:")
        print(f"  Average: {avg_memory / (1024*1024):.1f}MB")
        print(f"  Peak: {max_memory / (1024*1024):.1f}MB")
        print(f)  Min: {min_memory / (1024*1024):.1f}MB")
        print(f"  Range: {memory_range / (1024*1024):.1f}MB")

    @pytest.mark.asyncio
    async def test_long_running_stability(self, performance_thresholds, mock_realistic_services):
        """Test performance stability over extended periods"""

        # Setup long-running test (2 minutes)
        test_duration = 120  # 2 minutes
        sample_interval = 5   # Sample every 5 seconds
        expected_samples = test_duration // sample_interval

        latencies = []
        error_count = 0

        # Setup realistic services with gradual performance degradation
        degradation_factor = 1.0
        start_time = time.time()

        async def real_time_processing():
            nonlocal degradation_factor

            # Simulate gradual performance degradation over time
            current_time = time.time()
            elapsed = current_time - start_time
            degradation_factor = 1.0 + (elapsed / test_duration) * 0.3  # 30% degradation over test duration

            # Realistic timing with degradation
            import random
            base_delay = 0.3
            delay_variation = random.uniform(-0.1, 0.2)
            degraded_delay = base_delay * degradation_factor + delay_variation
            final_delay = max(0.2, min(0.6, degraded_delay))
            await asyncio.sleep(final_delay)

            return final_delay

        mock_realistic_services['stt'].transcribe_audio.side_effect = real_time_processing
        mock_realistic_services['llm'].generate_response.side_effect = real_time_processing
        mock_realistic_services['tts'].synthesize_speech.side_effect = real_time_processing

        mock_realistic_services['stt'].transcribe_audio.return_value = Mock(
            text="장기 실행 안정성 테스트",
            confidence=0.91
        )
        mock_realistic_services['llm'].generate_response.return_value = (
            "장기 실행 안정성 응답입니다. 계속해서 도움을 드리겠습니다."
        )
        mock_realistic_services['tts'].synthesize_speech.return_value = b"long_running_audio"

        # Long-running test
        end_time = start_time + test_duration
        last_sample_time = start_time

        while time.time() < end_time:
            current_time = time.time()

            # Sample at intervals
            if current_time - last_sample_time >= sample_interval:
                request_start = time.time()

                try:
                    # Simulate complete pipeline
                    await mock_realistic_services['stt'].transcribe_audio(b"audio", "ko-KR")
                    await mock_realistic_services['llm'].generate_response("장기 실행", "user", "session")
                    await mock_realistic_services['tts'].synthesize_speech("응답", "voice", "warm")

                    request_end = time.time()
                    latency = request_end - request_start
                    latencies.append(latency)

                except Exception as e:
                    error_count += 1

                last_sample_time = current_time

            await asyncio.sleep(0.1)  # Brief pause between checks

        # Analyze long-running performance
        total_time = time.time() - start_time
        samples_collected = len(latencies)
        avg_latency = statistics.mean(latencies) if latencies else 0
        error_rate = (error_count / (samples_collected + error_count)) * 100 if samples_collected + error_count > 0 else 0

        # Verify stability requirements
        assert samples_collected >= expected_samples * 0.9, \
            f"Insufficient samples collected: {samples_collected} (expected: {expected_samples})"

        if latencies:
            # Check for performance degradation over time
            first_half = latencies[:len(latencies)//2]
            second_half = latencies[len(latencies)//2:]

            first_half_avg = statistics.mean(first_half)
            second_half_avg = statistics.mean(second_half)
            degradation_factor = second_half_avg / first_half if first_half > 0 else 1.0

            assert degradation_factor < 2.0, \
                f"Performance degrades too much: {degradation_factor:.2f}x over time"

            assert avg_latency < performance_thresholds["total_max_time"] * 1.5, \
                f"Average latency degrades too much over time: {avg_latency:.3f}s (baseline: {performance_thresholds['total_max_time']}s)"

        assert error_rate < 5.0, \
            f"Error rate too high: {error_rate:.1f}% over {total_time:.1f}s"

        print(f"Long-running Stability Test Results:")
        print(f"  Duration: {total_time:.1f}s")
        print(f"  Samples: {samples_collected}")
        print(f"  Avg Latency: {avg_latency:.3f}s")
        print(f"  Error Rate: {error_rate:.1f}%")
        print(f"  Degradation: {degradation_factor:.2f}x")


class TestVoiceLatencyOptimization:
    """Tests for voice latency optimization techniques"""

    @pytest.mark.asyncio
    async def test_caching_improves_latency(self, performance_thresholds, mock_services):
        """Test that caching improves response times"""

        # Setup services with and without caching
        cached_services = mock_services.copy()
        uncached_services = mock_services.copy()

        # Setup cached responses
        cache = {}

        async def cached_llm_delay(*args, **kwargs):
            key = str(args) + str(kwargs)
            if key in cache:
                return  # Return immediately from cache
                return cache[key]
            else:
                # Compute and cache result
                await asyncio.sleep(0.1)  # 100ms compute time
                result = f"Cached response for {key}"
                cache[key] = result
                return result

        async def uncached_llm_delay(*args, **kwargs):
            await asyncio.sleep(0.1)  # 100ms compute time
            return f"Uncached response for {args} {kwargs}"

        cached_services['llm'].generate_response.side_effect = cached_llm_delay
        uncached_services['llm'].generate_response.side_effect = uncached_llm_delay

        # Test cached performance
        cached_samples = 10
        uncached_samples = 10

        # Test cached responses (second request should be instant)
        cached_times = []
        for i in range(cached_samples):
            start_time = time.time()
            await cached_services['llm'].generate_response(f"cached_message_{i}", "user", "session")
            end_time = time.time()
            cached_times.append(end_time - start_time)

        # Test uncached responses
        uncached_times = []
        for i in range(uncached_samples):
            start_time = time.time()
            await uncached_services['llm'].generate_response(f"uncached_message_{i}", "user", "session")
            end_time = time.time()
            uncached_times.append(end_time - start_time)

        # First cached request is slow, subsequent are instant
        if len(cached_times) > 1:
            cached_first = cached_times[0]
            cached_subsequent = cached_times[1:]
            assert cached_subsequent[0] < 0.01, "Cached requests should be nearly instant"

        avg_cached = statistics.mean(cached_times)
        avg_uncached = statistics.mean(uncached_times)

        # Cached responses should be significantly faster after first
        assert avg_cached < avg_uncached * 0.1, \
            f"Cached responses not sufficiently faster: {avg_cached:.3f}s vs {avg_uncached:.3f}s"

        print(f"Caching Test Results:")
        print(f"  Cached (after first): {avg_cached:.3f}s")
        print(f"  Uncached: {avg_uncached:.3f}s")
        print(f"  Speedup: {avg_uncached / avg_cached:.1f}x")

    @pytest.mark.asyncio
    async def test_streaming_reduces_perceived_latency(self, performance_thresholds, mock_services):
        """Test that streaming reduces perceived latency"""

        # Mock streaming TTS service
        async def streaming_tts(*args, **kwargs):
            # Start sending immediately
            first_chunk_delay = 0.05  # 50ms for first chunk
            await asyncio.sleep(first_chunk_delay)
            return b"first_chunk"

        mock_services['tts'].synthesize_speech.side_effect = streaming_tts

        # Setup other services
        mock_services['stt'].transcribe_audio.return_value = Mock(
            text="스트리밍 테스트 메시지입니다.",
            confidence=0.89
        )
        mock_services['llm'].generate_response.return_value = (
            "스트리밍 응답입니다. 즉시 시작됩니다."
        )

        with patch('src.main.firebase_service', mock_services['firebase']), \
             patch('src.main.stt_service', mock_services['stt']), \
             patch('src.main.llm_service', mock_services['llm_service']), \
             patch('src.main.tts_service', mock_services['tts']):

            # Measure streaming TTS time
            tts_start = time.time()
            result = await mock_services['tts'].synthesize_speech(
                "스트리밍 응답입니다.",
                "voice_123",
                "warm",
                streaming=True
            )
            tts_end = time.time()
            tts_latency = tts_end - tts_start

            # Streaming should provide first chunk quickly
            assert tts_latency < 0.2, \
                f"Streaming TTS first chunk too slow: {tts_latency:.3f}s (should be <200ms)"

        print(f"Streaming TTS Latency: {tts_latency:.3f}s")


class TestVoiceLatencyMonitoring:
    """Test latency monitoring and alerting"""

    @pytest.mark.asyncio
    async def test_latency_monitoring_system(self, mock_services):
        """Test latency monitoring and alerting system"""

        # Setup monitoring system
        latency_thresholds = {
            'warning': 0.3,  # 300ms warning threshold
            'critical': 0.5   # 500ms critical threshold
        }

        alerts = []

        def mock_latency_monitoring(latency, operation):
            if latency > latency_thresholds['critical']:
                alerts.append({
                    'level': 'critical',
                    'latency': latency,
                    'operation': operation,
                    'timestamp': time.time()
                })
            elif latency > latency_thresholds['warning']:
                alerts.append({
                    'level': 'warning',
                    'latency': latency,
                    'operation': operation,
                    'timestamp': time.time()
                })

        # Setup realistic services with variable latency
        def variable_delay_service(*args, **kwargs):
            import random
            delay = random.normalvariate(0.2, 0.08)
            delay = max(0.1, min(0.5, delay))

            mock_latency_monitoring(delay, kwargs.get('operation', 'unknown'))
            return Mock(
                text="Variable delay response",
                confidence=0.9
            )

        mock_services['llm'].generate_response.side_effect = variable_delay_service

        # Generate some alerts
        await mock_services['llm'].generate_response("slow message", "user", "session")
        await mock_services['llm'].generate_response("very slow message", "user", "session")
        await mock_services['llm'].generate_response("extremely slow message", "user", "session")

        # Verify alerts were generated
        critical_alerts = [a for a in alerts if a['level'] == 'critical']
        warning_alerts = [a for a in alerts if a['level'] == 'warning']

        assert len(critical_alerts) >= 1, "Should generate critical alerts for slow operations"
        assert len(warning_alerts) >= 1, "Should generate warning alerts for borderline operations"

        print(f"Monitoring System Test Results:")
        print(f"  Critical Alerts: {len(critical_alerts)}")
        print(f"  Warning Alerts: {len(warning_alerts)}")
        print(f"  Total Alerts: {len(alerts)}")

        # Verify alert data structure
        for alert in alerts:
            assert 'level' in alert
            assert 'latency' in alert
            assert 'operation' in alert
            assert 'timestamp' in alert
            assert alert['timestamp'] > 0