package com.anycall.ui.main

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.navigation.NavController
import com.anycall.ui.theme.AnycallTheme
import com.anycall.ui.theme.LargeButtonShape
import com.anycall.ui.theme.SeniorBlue
import com.anycall.ui.theme.SeniorGray
import com.anycall.ui.theme.SeniorWhite

/**
 * Main screen with large, accessible buttons for senior users
 * Primary interface for starting voice conversations
 */
@Composable
fun MainScreen(navController: NavController) {
    var selectedVoice by remember { mutableStateOf("아들 목소리") }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(24.dp)
            .background(Color.White),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(32.dp)
    ) {
        // App title
        Text(
            text = "안이콜",
            fontSize = 48.sp,
            fontWeight = FontWeight.Bold,
            color = SeniorBlue,
            textAlign = TextAlign.Center
        )

        Text(
            text = "AI 음성 통화 서비스",
            fontSize = 20.sp,
            color = SeniorGray,
            textAlign = TextAlign.Center
        )

        Spacer(modifier = Modifier.height(16.dp))

        // Voice selection
        VoiceSelectionSection(
            selectedVoice = selectedVoice,
            onVoiceSelected = { selectedVoice = it }
        )

        // Main action button - Large and accessible
        MainActionButton(
            text = "통화 시작",
            icon = Icons.Default.Call,
            onClick = {
                navController.navigate("conversation")
            }
        )

        // Secondary actions
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            SecondaryActionButton(
                text = "설정",
                icon = Icons.Default.Settings,
                onClick = { navController.navigate("settings") },
                modifier = Modifier.weight(1f)
            )
            SecondaryActionButton(
                text = "긴급연락",
                icon = Icons.Default.Emergency,
                onClick = { navController.navigate("emergency") },
                modifier = Modifier.weight(1f)
            )
        }
    }
}

@Composable
fun VoiceSelectionSection(
    selectedVoice: String,
    onVoiceSelected: (String) -> Unit
) {
    Column(
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        Text(
            text = "목소리 선택",
            fontSize = 24.sp,
            fontWeight = FontWeight.Bold,
            color = SeniorBlue
        )

        val voices = listOf("아들 목소리", "딸 목소리", "이문세 목소리", "기본 목소리")

        Row(
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            voices.forEach { voice ->
                FilterChip(
                    onClick = { onVoiceSelected(voice) },
                    label = {
                        Text(
                            text = voice,
                            fontSize = 16.sp
                        )
                    },
                    selected = selectedVoice == voice,
                    modifier = Modifier.height(48.dp)
                )
            }
        }
    }
}

@Composable
fun MainActionButton(
    text: String,
    icon: ImageVector,
    onClick: () -> Unit
) {
    Button(
        onClick = onClick,
        modifier = Modifier
            .fillMaxWidth()
            .height(120.dp)
            .shadow(
                elevation = 12.dp,
                shape = LargeButtonShape
            ),
        shape = LargeButtonShape,
        colors = ButtonDefaults.buttonColors(
            containerColor = SeniorBlue,
            contentColor = SeniorWhite
        )
    ) {
        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center
        ) {
            Icon(
                imageVector = icon,
                contentDescription = null,
                modifier = Modifier.size(32.dp)
            )
            Spacer(modifier = Modifier.height(8.dp))
            Text(
                text = text,
                fontSize = 32.sp,
                fontWeight = FontWeight.Bold,
                textAlign = TextAlign.Center
            )
        }
    }
}

@Composable
fun SecondaryActionButton(
    text: String,
    icon: ImageVector,
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    Button(
        onClick = onClick,
        modifier = modifier
            .height(80.dp)
            .shadow(
                elevation = 6.dp,
                shape = RoundedCornerShape(16.dp)
            ),
        shape = RoundedCornerShape(16.dp),
        colors = ButtonDefaults.buttonColors(
            containerColor = SeniorGray,
            contentColor = SeniorWhite
        )
    ) {
        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center
        ) {
            Icon(
                imageVector = icon,
                contentDescription = null,
                modifier = Modifier.size(24.dp)
            )
            Spacer(modifier = Modifier.height(4.dp))
            Text(
                text = text,
                fontSize = 16.sp,
                fontWeight = FontWeight.Bold,
                textAlign = TextAlign.Center
            )
        }
    }
}

@Preview(showBackground = true)
@Composable
fun MainScreenPreview() {
    AnycallTheme {
        // MainScreen()
    }
}