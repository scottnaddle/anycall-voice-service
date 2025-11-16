package com.anycall.ui

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.anycall.ui.navigation.AnycallNavigation
import com.anycall.ui.theme.AnycallTheme
import com.anycall.ui.theme.LargeButtonShape
import com.anycall.ui.theme.SeniorBlue
import com.anycall.ui.theme.SeniorWhite

/**
 * Main Activity for Anycall Voice Service
 * Features large, accessible UI designed for senior users
 */
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        setContent {
            AnycallTheme {
                AnycallMainScreen()
            }
        }
    }
}

@Composable
fun AnycallMainScreen() {
    Surface(
        modifier = Modifier.fillMaxSize(),
        color = MaterialTheme.colorScheme.background
    ) {
        AnycallNavigation()
    }
}

@Composable
fun LargeStartButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    Button(
        onClick = onClick,
        modifier = modifier
            .fillMaxWidth()
            .height(80.dp)
            .shadow(
                elevation = 8.dp,
                shape = LargeButtonShape
            ),
        shape = LargeButtonShape,
        colors = ButtonDefaults.buttonColors(
            containerColor = SeniorBlue,
            contentColor = SeniorWhite
        )
    ) {
        Text(
            text = text,
            fontSize = 24.sp,
            fontWeight = FontWeight.Bold,
            textAlign = TextAlign.Center
        )
    }
}

@Preview(showBackground = true)
@Composable
fun AnycallMainScreenPreview() {
    AnycallTheme {
        AnycallMainScreen()
    }
}